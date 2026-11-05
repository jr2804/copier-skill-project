"""Render the template and assert the generated project is complete.

These tests are the template's own safety net: they catch Jinja that no longer
renders, files that are not excluded when a feature is off, and answers that
silently stop being applied.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from copier import run_copy

TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {".md", ".py", ".toml", ".yml", ".yaml", ".json", ".txt", ".cfg", ".ini"}
IGNORED_DIRECTORIES = {".git", ".venv", "__pycache__", "site", "dist"}

FULL_ANSWERS = {
    "project_title": "Demo Skills",
    "project_slug": "demo-skills",
    "package_slug": "demo_skills",
    "author": "Jane Doe",
    "author_email": "jane@example.com",
    "description": "Demo agent skills repository.",
    "repo_url": "https://github.com/janedoe/demo-skills",
    "license": "MIT",
    "python_version": "3.13",
    "layout": "src",
    "enable_cli": True,
    "enable_docs": True,
    "include_github_actions": True,
    "release_versioning": "tag",
    "auto_setup_mise": False,
    "auto_sync_uv": "skip",
    "include_format_tasks": True,
    "include_lint_tasks": True,
    "include_quality_tasks": True,
    "include_mcp_tasks": False,
    "feature_groups": "base,format,lint,quality,docs,skills",
    "include_plugin_manifest": True,
    "include_portable_plugin": True,
    "include_evals": True,
    "include_skill_scripts": True,
    "skills": [
        {
            "name": "pdf-tools",
            "title": "PDF Tools",
            "description": "Extract text and forms from PDF files. Use when the user asks to read a PDF.",
        },
        {
            "name": "git-hygiene",
            "title": "Git Hygiene",
            "description": "Keep commits reviewable. Use when committing or rebasing.",
        },
    ],
}

MINIMAL_ANSWERS = {
    "project_title": "Solo Skill",
    "project_slug": "solo-skill",
    "package_slug": "solo_skill",
    "author": "Jane Doe",
    "author_email": "jane@example.com",
    "description": "One small skill and nothing else.",
    "repo_url": "",
    "license": "MIT",
    "python_version": "3.13",
    "layout": "flat",
    "enable_cli": False,
    "enable_docs": False,
    "include_github_actions": False,
    "auto_setup_mise": False,
    "auto_sync_uv": "skip",
    "include_format_tasks": False,
    "include_lint_tasks": False,
    "include_quality_tasks": False,
    "include_mcp_tasks": False,
    "feature_groups": "base",
    "include_plugin_manifest": False,
    "include_portable_plugin": False,
    "include_evals": False,
    "include_skill_scripts": False,
    "skills": [
        {
            "name": "release-notes",
            "title": "Release Notes",
            "description": "Draft release notes from merged pull requests. Use when a release is prepared.",
        }
    ],
}


def render(destination: Path, answers: dict[str, object]) -> Path:
    """Render the template into `destination` with the given answers."""
    run_copy(
        str(TEMPLATE_ROOT),
        str(destination),
        data=answers,
        defaults=True,
        unsafe=True,
        quiet=True,
    )
    return destination


def read_text_files(root: Path) -> dict[Path, str]:
    """Return every text file below `root`, keyed by path."""
    return {
        path: path.read_text(encoding="utf-8", errors="replace")
        for path in root.rglob("*")
        if path.is_file()
        and path.suffix in TEXT_SUFFIXES
        and not IGNORED_DIRECTORIES.intersection(path.relative_to(root).parts)
    }


@pytest.fixture(scope="module")
def full_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Render the template with every optional feature enabled."""
    return render(tmp_path_factory.mktemp("full") / "demo-skills", FULL_ANSWERS)


@pytest.fixture(scope="module")
def minimal_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Render the template with every optional feature disabled."""
    return render(tmp_path_factory.mktemp("minimal") / "solo-skill", MINIMAL_ANSWERS)


def test_answers_are_recorded(full_project: Path) -> None:
    """`.copier-answers.yml` proves copier ran and enables future updates."""
    answers_file = full_project / ".copier-answers.yml"
    recorded = yaml.safe_load(answers_file.read_text(encoding="utf-8"))

    assert recorded["project_slug"] == "demo-skills"
    assert [skill["name"] for skill in recorded["skills"]] == ["pdf-tools", "git-hygiene"]


def test_every_skill_directory_is_generated(full_project: Path) -> None:
    """Each `skills` entry becomes a directory with the documented layout."""
    for name, suffix in (("pdf-tools", "pdf_tools"), ("git-hygiene", "git_hygiene")):
        directory = full_project / "skills" / name
        assert (directory / "SKILL.md").is_file()
        assert (directory / "scripts" / f"{suffix}.py").is_file()
        assert (directory / "evals" / "evals.json").is_file()

    frontmatter = (full_project / "skills" / "pdf-tools" / "SKILL.md").read_text(encoding="utf-8")
    assert "name: pdf-tools" in frontmatter
    assert "description: " in frontmatter


def test_manifests_list_every_skill(full_project: Path) -> None:
    """Plugin manifests stay in sync with the generated skills."""
    marketplace = json.loads(
        (full_project / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )
    plugins = {entry["name"]: entry["skills"] for entry in marketplace["plugins"]}

    assert plugins == {
        "pdf-tools": ["./skills/pdf-tools"],
        "git-hygiene": ["./skills/git-hygiene"],
    }
    assert marketplace["owner"]["email"] == "jane@example.com"

    portable = json.loads((full_project / "plugin.json").read_text(encoding="utf-8"))
    assert portable["name"] == "demo-skills"
    assert portable["keywords"] == ["pdf-tools", "git-hygiene"]
    assert "version" not in portable


def test_tooling_and_tests_are_present(full_project: Path) -> None:
    """The generated project ships the validator, bundler and their tests."""
    package = full_project / "src" / "demo_skills"

    assert (package / "skills.py").is_file()
    assert (package / "bundling.py").is_file()
    assert (package / "cli" / "commands.py").is_file()
    assert (full_project / "scripts" / "validate_skills.py").is_file()
    assert (full_project / "scripts" / "bundle_skills.py").is_file()
    assert (full_project / "tests" / "test_skills.py").is_file()
    assert (full_project / "tests" / "test_evals.py").is_file()
    assert (full_project / "docs" / "publishing.md").is_file()


def test_disabled_features_are_absent(minimal_project: Path) -> None:
    """Switching a feature off removes its files instead of leaving stubs."""
    assert (minimal_project / "solo_skill" / "skills.py").is_file()
    assert (minimal_project / "skills" / "release-notes" / "SKILL.md").is_file()

    assert not (minimal_project / "src").exists()
    assert not (minimal_project / "docs").exists()
    assert not (minimal_project / ".github").exists()
    assert not (minimal_project / ".claude-plugin").exists()
    assert not (minimal_project / "plugin.json").exists()
    assert not (minimal_project / "zensical.toml").exists()
    assert not (minimal_project / "tests" / "test_cli.py").exists()
    assert not (minimal_project / "tests" / "test_evals.py").exists()
    assert not (minimal_project / "skills" / "release-notes" / "scripts").exists()
    assert not (minimal_project / "skills" / "release-notes" / "evals").exists()


@pytest.mark.parametrize("fixture", ["full_project", "minimal_project"])
def test_no_unrendered_jinja(fixture: str, request: pytest.FixtureRequest) -> None:
    """No `{{ }}` or `{% %}` survives rendering."""
    project = request.getfixturevalue(fixture)

    for path, text in read_text_files(project).items():
        if any(part == ".github" for part in path.parts):
            # GitHub expressions (${{ ... }}) are not Jinja and must survive.
            text = text.replace("${{", "")
        assert "{%" not in text, f"unrendered block tag in {path}"
        assert "{{" not in text, f"unrendered expression in {path}"


def test_generated_project_tests_pass(full_project: Path) -> None:
    """The rendered project's own test suite passes."""
    pytest_config = (full_project / "pyproject.toml").read_text(encoding="utf-8")
    assert "fail_under = 100" in pytest_config

    result = subprocess.run(
        ["uv", "run", "--with", "pytest", "--with", "pytest-cov", "--with", "pyyaml", "pytest", "-q"],
        cwd=full_project,
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )

    assert result.returncode == 0, result.stdout + result.stderr
