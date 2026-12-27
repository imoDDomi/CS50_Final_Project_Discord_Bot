# SPDX-License-Identifier: MIT
"""Guardrails for public-repository workflows and accidental secret commits."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = {
    path.name: yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    for path in (ROOT / ".github" / "workflows").iterdir()
    if path.suffix in {".yml", ".yaml"}
}
SECRET_PATTERNS = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def test_workflows_need_no_external_actions_or_token_permissions():
    for name, workflow in WORKFLOWS.items():
        assert workflow["permissions"] == {}, name
        assert set(workflow["on"]) <= {"push", "workflow_dispatch", "workflow_call"}, name
        for job in workflow["jobs"].values():
            assert job.get("permissions", {}) == {}, name
            assert "secrets" not in job, name
            if "uses" in job:
                assert job["uses"] == "./.github/workflows/ci.yml", name
            for step in job.get("steps", []):
                assert "uses" not in step, name


def test_only_deploy_workflow_targets_self_hosted_runner():
    for name, workflow in WORKFLOWS.items():
        for job_id, job in workflow["jobs"].items():
            if (name, job_id) != ("deploy.yml", "deploy") and "uses" not in job:
                assert job["runs-on"] == "ubuntu-24.04", name

    workflow = WORKFLOWS["deploy.yml"]
    assert workflow["on"]["push"]["branches"] == ["main"]
    assert workflow["jobs"]["verify"]["uses"] == "./.github/workflows/ci.yml"
    deploy = workflow["jobs"]["deploy"]
    assert deploy["runs-on"] == ["self-hosted", "linux", "unraid-red"]
    assert deploy["needs"] == "verify"
    assert deploy["environment"] == "unraid"
    condition = deploy["if"]
    assert "github.ref == 'refs/heads/main'" in condition
    assert "github.repository == 'imoDDomi/CS50_Final_Project_Discord_Bot'" in condition
    assert "github.event.repository.fork == false" in condition
    assert "github.actor == github.repository_owner" in condition
    assert "github.triggering_actor == github.repository_owner" in condition
    assert "vars.UNRAID_DEPLOY_ENABLED == 'true'" in condition


def test_deploy_checks_mount_and_current_main_before_running_the_publisher():
    (step,) = WORKFLOWS["deploy.yml"]["jobs"]["deploy"]["steps"]
    script = step["run"]
    assert step["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert step["env"]["GIT_CONFIG_GLOBAL"] == "/dev/null"
    checks = [
        "mountpoint -q /red-cogs",
        "mktemp -d",
        "refs/heads/main",
        "rev-parse --verify 'FETCH_HEAD^{commit}'",
        'if [[ "$head" != "$GITHUB_SHA" ]]',
        "exit 0",
        'checkout --quiet --detach "$GITHUB_SHA"',
        'python3 -I "$src/scripts/deploy.py" /red-cogs "$GITHUB_SHA"',
    ]
    positions = [script.index(fragment) for fragment in checks]
    assert positions == sorted(positions)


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
