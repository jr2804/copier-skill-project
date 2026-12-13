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
# .csv is excluded: copier copies non-`.jinja` files verbatim, and the
# upstream dev-features table contains literal `{{…}}` usage examples.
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
    "include_mcp_tasks": True,
    "feature_groups": "authoring,coding,docs",
    "include_portable_plugin": True,
    "include_skillsets": True,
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
    "include_portable_plugin": False,
    "include_skillsets": False,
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
        vcs_ref="HEAD",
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
    assert recorded["include_mcp_tasks"] is True
    assert recorded["include_portable_plugin"] is True
    assert recorded["include_skillsets"] is True


def test_example_skill_is_scaffolded(full_project: Path, minimal_project: Path) -> None:
    """The example skill ships in every render — skills are hand-authored."""
    for project in (full_project, minimal_project):
        example = project / "skills" / "example"
        assert (example / "SKILL.md").is_file()
        assert (example / "scripts" / "example.py").is_file()
        assert (example / "tests" / "test_example.py").is_file()
        assert (project / "skills" / "AGENTS.md").is_file()

    skill_md = (full_project / "skills" / "example" / "SKILL.md").read_text(encoding="utf-8")
    assert "name: example" in skill_md
    assert "Use when" in skill_md


def test_manifests(full_project: Path) -> None:
    """Portable manifest only; no Claude-specific plugin or marketplace files."""
    portable = json.loads((full_project / "plugin.json").read_text(encoding="utf-8"))
    assert portable["name"] == "demo-skills"
    assert "version" not in portable
    assert "keywords" not in portable

    assert not (full_project / ".claude-plugin").exists()


def test_dev_skill_machinery(full_project: Path, minimal_project: Path) -> None:
    """`include_mcp_tasks` ships the dev-skill CSVs and tasks, nothing else."""
    for relative in (
        ".config/mise/data/skills.csv",
        ".config/mise/data/dev-features.csv",
        ".config/mise/conf.d/skills.toml",
        ".config/mise/scripts/install_dev_features.py",
    ):
        assert (full_project / relative).is_file()
        assert not (minimal_project / relative).exists()

    skills_csv = (full_project / ".config/mise/data/skills.csv").read_text(encoding="utf-8")
    assert "authoring" in skills_csv


def test_tooling_and_tests_are_present(full_project: Path) -> None:
    """The generated project ships the validator, bundler and their tests."""
    package = full_project / "src" / "demo_skills"

    assert (package / "skills.py").is_file()
    assert (package / "bundling.py").is_file()
    assert (package / "cli" / "commands.py").is_file()
    assert (full_project / "scripts" / "validate_skills.py").is_file()
    assert (full_project / "scripts" / "bundle_skills.py").is_file()
    assert (full_project / "scripts" / "description_check.py").is_file()
    assert (full_project / "skill-check.config.json").is_file()
    tasks = (full_project / ".config" / "mise" / "conf.d" / "skills-repo.toml").read_text()
    assert "skills-description-check" in tasks
    assert "skills-check" in tasks
    mise_config = (full_project / ".config" / "mise" / "config.toml").read_text()
    assert "npm:skill-check" in mise_config
    assert (full_project / "tests" / "test_skills.py").is_file()
    assert (full_project / "tests" / "test_authored_skills.py").is_file()
    assert (full_project / "docs" / "publishing.md").is_file()


def test_skillsets_machinery(full_project: Path, minimal_project: Path) -> None:
    """`include_skillsets` ships the declaration, its validator and its tasks."""
    for relative in (
        "skillsets.toml",
        "src/demo_skills/skillsets.py",
        "scripts/validate_skillsets.py",
        "tests/test_skillsets.py",
        ".config/mise/conf.d/skillsets.toml",
    ):
        assert (full_project / relative).is_file()
        assert not (minimal_project / relative).exists()

    declared = (full_project / "skillsets.toml").read_text(encoding="utf-8")
    assert "[skillsets.all]" in declared
    assert 'sources = ["./skills"]' in declared

    quality = (full_project / ".config" / "mise" / "conf.d" / "quality.toml").read_text(encoding="utf-8")
    assert "skillsets-validate" in quality

    advertised = (full_project / "pyproject.toml").read_text(encoding="utf-8")
    assert "[tool.skillsets]" in advertised
    assert 'configs = ["skillsets.toml"]' in advertised
    assert "[tool.skillsets]" not in (minimal_project / "pyproject.toml").read_text(encoding="utf-8")


def test_disabled_features_are_absent(minimal_project: Path) -> None:
    """Switching a feature off removes its files instead of leaving stubs."""
    assert (minimal_project / "solo_skill" / "skills.py").is_file()
    assert (minimal_project / "skills" / "example" / "SKILL.md").is_file()

    assert not (minimal_project / "src").exists()
    assert not (minimal_project / "docs").exists()
    assert not (minimal_project / ".github").exists()
    assert not (minimal_project / ".claude-plugin").exists()
    assert not (minimal_project / "plugin.json").exists()
    assert not (minimal_project / "zensical.toml").exists()
    assert not (minimal_project / "tests" / "test_cli.py").exists()
    assert not (minimal_project / ".config/mise/conf.d/skills.toml").exists()
    assert not (minimal_project / ".config/mise/conf.d/mcp.toml").exists()
    assert not (minimal_project / "skillsets.toml").exists()
    assert not (minimal_project / "solo_skill" / "skillsets.py").exists()


@pytest.mark.parametrize("fixture", ["full_project", "minimal_project"])
def test_no_unrendered_jinja(fixture: str, request: pytest.FixtureRequest) -> None:
    """No `{{ }}` or `{% %}` survives rendering."""
    project = request.getfixturevalue(fixture)
    # Upstream ships a literal `{{usage.ai_agent}}` example inside mcp.toml.
    literal_brace_files = {Path(".config/mise/conf.d/mcp.toml")}

    for path, text in read_text_files(project).items():
        relative = path.relative_to(project)
        if any(part == ".github" for part in path.parts):
            # GitHub expressions (${{ ... }}) are not Jinja and must survive.
            text = text.replace("${{", "")
        if relative in literal_brace_files:
            continue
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
