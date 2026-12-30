# SPDX-License-Identifier: MIT
"""Publish the local Red packages to a dedicated, mounted directory."""

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

COGS = ("expenses", "memes", "movies")
NOTICES = ("LICENSE.MD", "THIRD_PARTY_NOTICES.md")
MANIFEST = ".red-cogs.json"


def _inventory(root: Path) -> dict[str, str | None]:
    """Include directories so even an empty, unrelated directory stops rotation."""
    entries = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"Unexpected file type in release: {path}")
        if path != root / MANIFEST:
            digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            entries[path.relative_to(root).as_posix()] = digest
    return entries


def _check_release(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing a symlink at {path}")
    if path.exists():
        manifest = path / MANIFEST
        if not manifest.is_file() or manifest.is_symlink():
            raise ValueError(f"Unmanaged release directory: {path}")
        if json.loads(manifest.read_text(encoding="utf-8")) != _inventory(path):
            raise ValueError(f"Locally modified release: {path}")


def _stage(source: Path, stage: Path, revision: str) -> None:
    stage.mkdir()
    files = [source / name for name in NOTICES]
    for name in COGS:
        package = source / name
        required = (package / "__init__.py", package / f"{name}.py")
        if package.is_symlink() or not all(p.is_file() for p in required):
            raise ValueError(f"Missing or invalid package: {package}")
        (stage / name).mkdir()
        files.extend((package / "info.json", package / "LICENSE.MD"))
        files.extend(p for p in package.glob("*.py") if p.stem.isidentifier())

    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or invalid deployment file: {path}")
        shutil.copyfile(path, stage / path.relative_to(source))

    (stage / ".revision").write_text(revision + "\n", encoding="ascii", newline="\n")
    (stage / MANIFEST).write_text(json.dumps(_inventory(stage), sort_keys=True), encoding="utf-8")
    # Red can run under a different UID and mounts the resulting code read-only.
    for path in (stage, *stage.rglob("*")):
        path.chmod(0o755 if path.is_dir() else 0o644)


def deploy(source: Path, mount: Path, revision: str) -> None:
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected the full Git commit SHA")
    if not mount.is_dir() or mount.is_symlink() or not mount.resolve().name:
        raise ValueError(f"Expected a dedicated deployment directory: {mount}")
    live, previous = mount / "live", mount / "previous"
    _check_release(live)
    _check_release(previous)
    if previous.exists() and not live.exists():
        previous.rename(live)  # Recover after interruption between renames.

    with TemporaryDirectory(dir=mount, prefix=".deploy-") as tmp:
        stage = Path(tmp) / "new"
        _stage(source, stage, revision)
        if live.exists() and (stage / MANIFEST).read_bytes() == (live / MANIFEST).read_bytes():
            print(f"Already deployed {revision}")
            return
        retired = Path(tmp) / "retired"
        if previous.exists():
            previous.rename(retired)
        try:
            if live.exists():
                live.rename(previous)
            stage.rename(live)
        except OSError:
            if not live.exists() and previous.exists():
                previous.rename(live)
            if retired.exists():
                retired.rename(previous)
            raise
    print(f"Published {revision} to {live}")


if __name__ == "__main__":
    deploy(Path(__file__).resolve().parents[1], Path(sys.argv[1]), sys.argv[2])
