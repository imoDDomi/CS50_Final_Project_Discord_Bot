# SPDX-License-Identifier: MIT

import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.deploy import deploy

FIRST, SECOND, THIRD = "1" * 40, "2" * 40, "3" * 40


@pytest.fixture
def folders(tmp_path):
    repo, mount = tmp_path / "source", tmp_path / "mount"
    mount.mkdir()
    repo.mkdir()
    for package in ("expenses", "memes", "movies"):
        cog = repo / package
        cog.mkdir()
        (cog / "__init__.py").write_text("# setup")
        (cog / "info.json").write_text("{}")
        (cog / "LICENSE.MD").write_text("MIT")
        (cog / f"{package}.py").write_text("# v1")
    for name in ("LICENSE.MD", "THIRD_PARTY_NOTICES.md"):
        (repo / name).write_text(name)
    return repo, mount


def test_stages_only_code_metadata_and_notices(folders):
    repo, mount = folders
    (repo / "expenses" / ".env").touch()
    (repo / "expenses" / "__pycache__").mkdir()
    (repo / "unrelated.py").touch()
    (mount / "other-cog").mkdir()
    deploy(repo, mount, FIRST)
    live = mount / "live"
    assert {p.name for p in live.iterdir()} == {
        "expenses",
        "memes",
        "movies",
        "LICENSE.MD",
        "THIRD_PARTY_NOTICES.md",
        ".revision",
        ".red-cogs.json",
    }
    assert (live / ".revision").read_bytes() == (FIRST + "\n").encode()
    assert {p.name for p in (live / "expenses").iterdir()} == {
        "__init__.py",
        "LICENSE.MD",
        "info.json",
        "expenses.py",
    }
    assert (mount / "other-cog").is_dir()


def test_red_loads_and_reloads_all_deployed_packages(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    deploy(repo, tmp_path, FIRST)
    # Isolate imports from the checkout and mirror Red's read-only mount.
    subprocess.run(
        [sys.executable, "-I", "-B", str(repo / "tests" / "red_smoke.py")],
        cwd=tmp_path,
        env=dict(
            os.environ,
            CLIENT_ID="",
            CLIENT_SECRET="",
            USER_AGENT="",
            REDDIT_CLIENT_ID="",
            REDDIT_CLIENT_SECRET="",
            REDDIT_USER_AGENT="",
        ),
        check=True,
        timeout=30,
    )


def test_updates_packages_and_retains_one_previous_version(folders):
    repo, mount = folders
    obsolete = repo / "expenses" / "old.py"
    obsolete.touch()
    deploy(repo, mount, FIRST)
    obsolete.unlink()
    (repo / "memes" / "memes.py").write_text("# v2")
    (repo / "movies" / "movies.py").write_text("# v2")
    deploy(repo, mount, SECOND)
    deploy(repo, mount, SECOND)
    assert not (mount / "live" / "expenses" / "old.py").exists()
    assert (mount / "previous" / "expenses" / "old.py").exists()
    assert (mount / "live" / "memes" / "memes.py").read_text() == "# v2"
    assert (mount / "previous" / "memes" / "memes.py").read_text() == "# v1"
    assert (mount / "live" / "movies" / "movies.py").read_text() == "# v2"
    deploy(repo, mount, THIRD)
    assert (mount / "previous" / ".revision").read_text().strip() == SECOND


@pytest.mark.parametrize("name", ["live", "previous"])
def test_refuses_unmanaged_or_edited_directories(folders, name):
    repo, mount = folders
    target = mount / name
    target.mkdir()
    with pytest.raises(ValueError, match="Unmanaged"):
        deploy(repo, mount, FIRST)
    target.rmdir()
    deploy(repo, mount, FIRST)
    deploy(repo, mount, SECOND)
    extra = target / "local-data"
    extra.write_text("keep")
    with pytest.raises(ValueError, match="modified"):
        deploy(repo, mount, THIRD)
    assert extra.read_text() == "keep"
    assert (mount / "live" / ".revision").read_text().strip() == SECOND


def test_incomplete_release_or_bad_revision_keeps_live(folders):
    repo, mount = folders
    deploy(repo, mount, FIRST)
    with pytest.raises(ValueError, match="SHA"):
        deploy(repo, mount, "main")
    (repo / "memes" / "info.json").unlink()
    with pytest.raises(ValueError, match="info.json"):
        deploy(repo, mount, SECOND)
    assert (mount / "live" / ".revision").read_text().strip() == FIRST


def test_failed_publication_restores_previous_code(folders, monkeypatch):
    repo, mount = folders
    deploy(repo, mount, FIRST)
    deploy(repo, mount, SECOND)
    rename = Path.rename

    def fail_once_ready(path, target):
        if path.name == "new":
            raise OSError("simulated failure")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail_once_ready)
    with pytest.raises(OSError, match="simulated"):
        deploy(repo, mount, THIRD)
    assert (mount / "live" / ".revision").read_text().strip() == SECOND
    assert (mount / "previous" / ".revision").read_text().strip() == FIRST
    assert not list(mount.glob(".deploy-*"))


def test_recovers_interrupted_swap_before_attempting_new_release(folders):
    repo, mount = folders
    deploy(repo, mount, FIRST)
    (mount / "live").rename(mount / "previous")
    (repo / "expenses" / "expenses.py").unlink()
    with pytest.raises(ValueError, match="package"):
        deploy(repo, mount, SECOND)
    assert (mount / "live" / ".revision").read_text().strip() == FIRST


def test_rejects_source_and_target_symlinks(folders):
    repo, mount = folders
    link = repo / "expenses" / "other.py"
    try:
        link.symlink_to(repo / "LICENSE.MD")
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("This Windows account cannot create symlinks")
        raise
    with pytest.raises(ValueError, match="other.py"):
        deploy(repo, mount, FIRST)
    link.unlink()
    (mount / "live").symlink_to(repo, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        deploy(repo, mount, FIRST)
