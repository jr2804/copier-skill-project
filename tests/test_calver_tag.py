"""Tests for automated CalVer tagging (`scripts/next-calver-tag` and CI workflow)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml
from copier._vcs import get_latest_tag

TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = TEMPLATE_ROOT / "scripts" / "next-calver-tag"
CI_WORKFLOW = TEMPLATE_ROOT / ".github" / "workflows" / "ci.yml"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-qm", "initial")
    return repo


def _next_tag(repo: Path, year: str, month: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CALVER_YEAR": year, "CALVER_MONTH": month}
    return subprocess.run(
        [str(SCRIPT)],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_first_tag_starts_at_zero(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    result = _next_tag(repo, "2026", "12")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "2026.12.0"


def test_increments_and_sorts_numerically(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    for tag in ("2026.12.0", "2026.12.1", "2026.12.9", "2026.12.10"):
        _git(repo, "tag", "-a", tag, "-m", f"Release {tag}")

    result = _next_tag(repo, "2026", "12")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "2026.12.11"


def test_month_rollover_resets_to_zero(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    _git(repo, "tag", "-a", "2026.12.4", "-m", "Release 2026.12.4")

    result = _next_tag(repo, "2027", "01")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "2027.01.0"


def test_ignores_non_calver_tags_and_handles_leading_zero_patch(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    for tag in ("v1.0.0", "2026.12.0-rc1", "2026.12.note", "2026.12.08"):
        _git(repo, "tag", tag)

    result = _next_tag(repo, "2026", "12")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "2026.12.9"


@pytest.mark.parametrize(("year", "month"), [("26", "12"), ("2026", "00"), ("2026", "13")])
def test_rejects_invalid_date_override(tmp_path: Path, year: str, month: str) -> None:
    repo = _init_repo(tmp_path)
    result = _next_tag(repo, year, month)
    assert result.returncode != 0


def test_copier_resolves_calver_tags(tmp_path: Path) -> None:
    """Copier picks the highest annotated YYYY.MM.N tag via PEP 440 ordering."""
    repo = _init_repo(tmp_path)
    sequence = [
        ("2026", "12", "2026.12.0"),
        ("2026", "12", "2026.12.1"),
        ("2027", "01", "2027.01.0"),
        ("2027", "01", "2027.01.1"),
    ]
    for idx, (year, month, expected) in enumerate(sequence):
        (repo / "README.md").write_text(f"rev {idx}\n", encoding="utf-8")
        _git(repo, "commit", "-aqm", f"rev {idx}")
        computed = _next_tag(repo, year, month)
        assert computed.returncode == 0, computed.stderr
        tag = computed.stdout.strip()
        assert tag == expected
        _git(repo, "tag", "-a", tag, "-m", f"Release {tag}")
        assert get_latest_tag(str(repo)) == expected


def test_ci_workflow_tags_after_render_without_creating_release() -> None:
    """CI tags `main` after `render` succeeds and creates no GitHub Release."""
    workflow = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {"contents": "read"}

    tag_job = workflow["jobs"]["tag"]
    assert tag_job["needs"] == "render"
    assert tag_job["permissions"] == {"contents": "write"}
    assert "refs/heads/main" in tag_job["if"]

    raw_text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert "./scripts/next-calver-tag" in raw_text
    assert "git tag -a" in raw_text
    assert "action-gh-release" not in raw_text
    assert "gh release" not in raw_text
