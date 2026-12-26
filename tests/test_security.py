# SPDX-License-Identifier: MIT
"""Guardrails for public-repository workflows and accidental secret commits."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
SHA_PIN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
SECRET_PATTERNS = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def test_workflows_pin_actions_and_avoid_unsafe_triggers():
    assert WORKFLOWS
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        assert "pull_request_target" not in text, path.name
        assert "permissions:\n  contents: read" in text, path.name
        uses = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", text, flags=re.MULTILINE)
        for ref in uses:
            if ref.startswith("./.github/workflows/"):
                continue
            assert SHA_PIN.fullmatch(ref), f"Unpinned action {ref!r} in {path.name}"
        checkouts = re.findall(r"uses:\s*actions/checkout@[0-9a-f]{40}", text)
        assert text.count("persist-credentials: false") >= len(checkouts), path.name


def test_only_deploy_workflow_targets_self_hosted_runner():
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        if path.name != "deploy.yml":
            assert "self-hosted" not in text, path.name
            assert "unraid-red" not in text, path.name
            continue
        assert "pull_request" not in text
        assert "environment: unraid" in text
        assert "github.ref == 'refs/heads/main'" in text
        assert "github.repository == 'imoDDomi/CS50_Final_Project_Discord_Bot'" in text
        assert "github.event.repository.fork == false" in text
        assert "github.triggering_actor == github.repository_owner" in text
        assert "vars.UNRAID_DEPLOY_ENABLED == 'true'" in text


def test_no_known_secret_tokens_in_repository_files():
    skip_dirs = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pyc"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in SECRET_PATTERNS:
            assert not pattern.search(text), f"Possible secret in {path.relative_to(ROOT)}"
