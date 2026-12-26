# SPDX-License-Identifier: MIT
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, call

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from redbot.core._rpc import RedRpc
from redbot.core.core_commands import Core

from scripts import auto_reload

SHA = b"a" * 40 + b"\n"


@pytest.fixture
def paths(tmp_path, monkeypatch):
    revision = tmp_path / ".revision"
    state = tmp_path / "state"
    monkeypatch.setattr(auto_reload, "REVISION", revision)
    monkeypatch.setattr(auto_reload, "STATE", state)
    return revision, state


async def invoke(state, *packages):
    state.touch(exist_ok=True)
    with state.open("r+b") as stream:
        await auto_reload.run(list(packages), stream)


async def test_real_red_rpc_reloads_once_per_revision_and_selection(paths, monkeypatch):
    # Exercise Red's actual registration, argument mapping, Core._reload and
    # response serializer. No Discord login, package imports or real bot.
    rpc = RedRpc()
    core = Core(SimpleNamespace(register_rpc_handler=lambda f: rpc.add_methods(("", f))))
    core._unload = AsyncMock()
    core._load = AsyncMock(side_effect=lambda names: {"loaded_packages": names})
    app = web.Application()
    app.router.add_route("*", "/", rpc.handle_request)
    revision, state = paths
    revision.write_bytes(SHA)
    async with TestServer(app) as server:
        monkeypatch.setattr(auto_reload, "RPC", f"ws://127.0.0.1:{server.port}/")
        await invoke(state, "expenses")
        await invoke(state, "expenses")
        await invoke(state, "expenses", "memes")
        revision.write_bytes(b"b" * 40 + b"\n")
        await invoke(state, "expenses", "memes")
    expected = [call(["expenses"]), call(["expenses", "memes"]), call(["expenses", "memes"])]
    assert core._unload.await_args_list == core._load.await_args_list == expected


async def test_missing_and_invalid_revisions_never_trigger_rpc(paths, monkeypatch):
    revision, state = paths
    reload = AsyncMock()
    monkeypatch.setattr(auto_reload, "reload_cogs", reload)
    await invoke(state, "expenses")
    for bad in (b"", SHA[:-1], SHA.upper(), SHA + b"x"):
        revision.write_bytes(bad)
        with pytest.raises(ValueError):
            await invoke(state, "expenses")
    reload.assert_not_awaited()


async def test_partial_failure_does_not_skip_rollback(paths, monkeypatch):
    rpc = RedRpc()

    async def partial(pkg_names):
        return {"loaded_packages": pkg_names[:1], "failed_packages": pkg_names[1:]}

    rpc.add_methods(("", partial, "CORE__RELOAD"))
    app = web.Application()
    app.router.add_route("*", "/", rpc.handle_request)
    revision, state = paths
    state.write_bytes(SHA[:-1] + b" expenses memes\n")
    revision.write_bytes(b"b" * 40 + b"\n")
    async with TestServer(app) as server:
        monkeypatch.setattr(auto_reload, "RPC", f"ws://127.0.0.1:{server.port}/")
        with pytest.raises(RuntimeError, match="confirm"):
            await invoke(state, "expenses", "memes")
    assert not state.read_bytes()
    revision.write_bytes(SHA)
    reload = AsyncMock()
    monkeypatch.setattr(auto_reload, "reload_cogs", reload)
    await invoke(state, "expenses", "memes")
    reload.assert_awaited_once()


async def test_revision_changed_during_reload_is_retried(paths, monkeypatch):
    revision, state = paths
    revision.write_bytes(SHA)
    monkeypatch.setattr(
        auto_reload, "reload_cogs", AsyncMock(side_effect=lambda _: revision.unlink())
    )
    with pytest.raises(RuntimeError, match="changed"):
        await invoke(state, "expenses")
    assert not state.read_bytes()


async def test_rpc_deadline_keeps_revision_unconfirmed(paths, monkeypatch):
    revision, state = paths
    revision.write_bytes(SHA)
    monkeypatch.setattr(auto_reload, "TIMEOUT", 0)
    async with TestServer(web.Application()) as server:
        monkeypatch.setattr(auto_reload, "RPC", f"ws://127.0.0.1:{server.port}/")
        with pytest.raises(TimeoutError):
            await invoke(state, "expenses")
    assert not state.read_bytes()


def test_unlisted_cog_rejected(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["-", "expenses", "admin"])
    with pytest.raises(SystemExit) as exc:
        auto_reload.main()
    assert exc.value.code == 2


def test_linux_lock_and_private_state(paths, monkeypatch):
    fcntl = pytest.importorskip("fcntl")
    revision, state = paths
    revision.write_bytes(SHA)
    reload = AsyncMock()
    monkeypatch.setattr(auto_reload, "reload_cogs", reload)
    monkeypatch.setattr(sys, "argv", ["-", "expenses", "expenses"])
    state.touch(mode=0o600)
    with state.open("rb") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        auto_reload.main()
        reload.assert_not_awaited()
    auto_reload.main()
    auto_reload.main()
    reload.assert_awaited_once_with(["expenses"])
    state.chmod(0o644)
    with pytest.raises(RuntimeError, match="Unsafe"):
        auto_reload.main()
