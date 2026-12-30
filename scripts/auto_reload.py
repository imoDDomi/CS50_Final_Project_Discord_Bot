# SPDX-License-Identifier: MIT
"""Run via docker exec inside Red's Linux container, never on the runner."""

import argparse
import asyncio
import os
import re
import stat
import sys
from pathlib import Path
from typing import BinaryIO

import aiohttp

REVISION = Path("/red-cogs/live/.revision")
STATE = Path("/tmp/red-cogs-reload.state")
RPC = "ws://127.0.0.1:6133/"
TIMEOUT = 40


def read_revision() -> bytes | None:
    try:
        with REVISION.open("rb") as stream:
            data = stream.read(42)
    except FileNotFoundError:
        return None  # The deployment can be between directory renames.
    if not re.fullmatch(rb"[0-9a-f]{40}\n", data):
        raise ValueError("Invalid deployment revision")
    return data[:-1]


async def reload_cogs(packages: list[str]) -> None:
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "CORE__RELOAD",
        "params": {"pkg_names": packages},
    }
    async with (
        asyncio.timeout(TIMEOUT),
        aiohttp.ClientSession() as session,
        session.ws_connect(RPC) as socket,
    ):
        await socket.send_json(request)
        reply = await socket.receive_json()
    if (
        not isinstance(reply, dict)
        or reply.get("jsonrpc") != "2.0"
        or reply.get("id") != request["id"]
        or "error" in reply
        or not isinstance(reply.get("result"), dict)
        or reply["result"].get("loaded_packages") != packages
    ):
        # RPC errors may contain private details. Keep them out of the cron log.
        raise RuntimeError("Red did not confirm every requested cog. Check the Red log.")


async def run(packages: list[str], state: BinaryIO) -> None:
    revision = read_revision()
    if revision is None:
        return
    marker = revision + b" " + " ".join(packages).encode("ascii") + b"\n"
    if state.read(128) == marker:
        return
    # Red unloads first. Even a rollback to the last good revision needs a
    # reload after a failed attempt, a timeout or an interrupted process.
    state.seek(0)
    state.truncate()
    await reload_cogs(packages)
    if read_revision() != revision:
        raise RuntimeError("Deployment changed during reload. Retry on the next run.")
    state.write(marker)
    print(f"Reloaded {', '.join(packages)} at {revision.decode()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cogs", nargs="+", choices=("expenses", "memes", "movies"))
    packages = sorted(set(parser.parse_args().cogs))

    import fcntl  # Unraid's Linux containers

    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(STATE, flags, 0o600), "r+b") as state:
        info = os.fstat(state.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise RuntimeError("Unsafe local state file")
        try:
            fcntl.flock(state, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        asyncio.run(run(packages, state))


if __name__ == "__main__":
    try:
        main()
    except (OSError, aiohttp.ClientError, RuntimeError, TypeError, ValueError) as error:
        print(f"Reload failed ({type(error).__name__}). Check Red and RPC.", file=sys.stderr)
        sys.exit(1)
