"""Render the template and assert the generated project is complete.

These tests are the template's own safety net: they catch Jinja that no longer
renders, files that are not excluded when a feature is off, and answers that
silently stop being applied.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from copier import run_copy

TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEMPLATE_ROOT))

from extensions import pages_url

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
    "python_version": "3.14",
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
    "feature_groups": "coding,docs",
    "include_portable_plugin": True,
    "skillsets_layout": "directory",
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
    "skillsets_layout": "none",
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


@pytest.fixture(scope="module")
def file_skillsets_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Render the full project with the root-file skillsets layout."""
    answers = {**FULL_ANSWERS, "skillsets_layout": "file"}
    return render(tmp_path_factory.mktemp("file-skillsets") / "demo-skills", answers)


def test_answers_are_recorded(full_project: Path) -> None:
    """`.copier-answers.yml` proves copier ran and enables future updates."""
    answers_file = full_project / ".copier-answers.yml"
    recorded = yaml.safe_load(answers_file.read_text(encoding="utf-8"))

    assert recorded["project_slug"] == "demo-skills"
    assert recorded["include_mcp_tasks"] is True
    assert recorded["include_portable_plugin"] is True
    assert recorded["skillsets_layout"] == "directory"
    assert recorded["python_version"] == "3.14"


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


def test_zensical_site_url_uses_github_pages(full_project: Path) -> None:
    """The documentation site URL points at GitHub Pages for GitHub repos."""
    zensical = (full_project / "zensical.toml").read_text(encoding="utf-8")
    assert 'site_url = "https://janedoe.github.io/demo-skills/"' in zensical


def test_pages_url_leaves_non_github_urls_unchanged() -> None:
    """Non-GitHub repository URLs pass through the pages_url filter untouched."""
    url = "https://codeberg.org/janedoe/demo-skills"
    assert pages_url(url) == url


def test_calendar_release_versioning_wording(tmp_path: Path, full_project: Path) -> None:
    """Calendar mode rewrites version wording and bundles skills for release."""
    project = render(
        tmp_path / "demo-skills",
        {**FULL_ANSWERS, "release_versioning": "calendar"},
    )

    changelog = (project / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Calendar Versioning" in changelog
    assert "2027.01.0" in changelog
    assert "@2027.01.0" in (project / "README.md").read_text(encoding="utf-8")

    release = (project / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "Compute next calendar version" in release
    assert "scripts/bundle_skills.py" in release
    assert "SHA256SUMS" in release

    tag_changelog = (full_project / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Semantic Versioning" in tag_changelog
    assert "@v1.2.3" in (full_project / "README.md").read_text(encoding="utf-8")


def test_uv_dynamic_versioning_pattern_matches_release_scheme(
    tmp_path: Path,
    full_project: Path,
) -> None:
    """Calendar tags get a matching dunamai pattern; tag mode keeps the default."""
    project = render(
        tmp_path / "demo-skills",
        {**FULL_ANSWERS, "release_versioning": "calendar"},
    )
    pattern = r"pattern = '^(?P<base>\d+(\.\d+)*)'"
    assert pattern in (project / "pyproject.toml").read_text(encoding="utf-8")
    assert "pattern =" not in (full_project / "pyproject.toml").read_text(encoding="utf-8")


def test_manifests(full_project: Path) -> None:
    """Portable manifest only; no Claude-specific plugin or marketplace files."""
    portable = json.loads((full_project / "plugin.json").read_text(encoding="utf-8"))
    assert portable["name"] == "demo-skills"
    assert "version" not in portable
    assert "keywords" not in portable

    assert not (full_project / ".claude-plugin").exists()


def test_dev_skill_machinery(full_project: Path, minimal_project: Path) -> None:
    """`include_mcp_tasks` ships the dev-feature CSV, installer and selected skillsets."""
    for relative in (
        ".config/mise/data/dev-features.csv",
        ".config/mise/conf.d/mcp.toml",
        ".config/mise/scripts/install_dev_features.py",
        ".config/skillsets/conf.d/coding.toml",
        ".config/skillsets/conf.d/docs.toml",
    ):
        assert (full_project / relative).is_file()
        assert not (minimal_project / relative).exists()

    for relative in (
        ".config/mise/data/skills.csv",
        ".config/mise/conf.d/skills.toml",
        ".config/skillsets/conf.d/documentation.toml",
        ".config/skillsets/conf.d/figures.toml",
        ".config/skillsets/conf.d/rust.toml",
        "skills-lock.json",
    ):
        assert not (full_project / relative).exists()

    dev_features = (full_project / ".config/mise/data/dev-features.csv").read_text(encoding="utf-8")
    assert dev_features.startswith("enabled,category,tool,tool_value,mcp_command,mcp_name\n")
    rows = dev_features.splitlines()[1:]
    enabled_rows = [line for line in rows if line.startswith("1,")]
    assert enabled_rows == ["1,dev,pypi:skillsets-mcp,latest,,"]
    assert all(line.startswith("0,") for line in rows if line not in enabled_rows)
    assert any(line.startswith("0,codebase,") for line in rows)
    assert any(line.startswith("0,docs,") for line in rows)

    mcp = (full_project / ".config/mise/conf.d/mcp.toml").read_text(encoding="utf-8")
    assert "add-mcp-servers" in mcp
    assert "add-skills" not in mcp
    assert 'arg "<ai_agent>" var=#true' in mcp
    assert "usage.ai_agent | join(sep=' ')" in mcp

    installer = (full_project / ".config/mise/scripts/install_dev_features.py").read_text(encoding="utf-8")
    assert "uvx" in installer
    assert "skillsets-mcp" in installer
    assert "add-skills" not in installer
    assert "skills.csv" not in installer
    assert 'nargs="+"' in installer
    assert "for agent in args.ai_agents" in installer

    coding = (full_project / ".config/skillsets/conf.d/coding.toml").read_text(encoding="utf-8")
    assert "[skillsets.coding]" in coding
    assert '{ path = "gh:jr2804/python-skills", kind = "skillsets", select = ["python"] }' in coding
    assert "gh:jr2804/pyreorder" not in coding
    assert "gh:alinaqi/claude-bootstrap" not in coding
    assert "gh:shadcn/improve" not in coding

    docs = (full_project / ".config/skillsets/conf.d/docs.toml").read_text(encoding="utf-8")
    assert "[skillsets.docs]" in docs
    assert '{ path = "gh:jr2804/documentation-skills", kind = "skillsets", select = ["documentation"] }' in docs
    assert "gh:nicobailon/visual-explainer" not in docs
    assert "gh:oil-oil/beautify-github-readme" not in docs
    assert "cb:jr2804/copier-uv-plus/skills/project-docs" not in docs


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

    ci = (full_project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "mise typecheck" in ci
    docs_workflow = (full_project / ".github" / "workflows" / "docs.yml").read_text(encoding="utf-8")
    for path in ("'src/**'", "'scripts/**'", "'pyproject.toml'", "'uv.lock'", "'LICENSE'"):
        assert path in docs_workflow, path
    for relative in ("README.md", ".agents/ONBOARDING.md", ".agents/POLICIES.md"):
        text = (full_project / relative).read_text(encoding="utf-8")
        assert "ruff + ty + codespell" not in text, relative
        assert "mise typecheck" in text, relative


def test_skillsets_machinery(
    full_project: Path,
    file_skillsets_project: Path,
    minimal_project: Path,
) -> None:
    """`skillsets_layout` ships one declaration layout and the upstream validator."""
    for project in (full_project, file_skillsets_project):
        tasks = (project / ".config" / "mise" / "conf.d" / "skillsets.toml").read_text(encoding="utf-8")
        assert "uv run skillsets-mcp validate" in tasks
        assert "uv run skillsets-mcp check" in tasks
        assert "uv run skillsets-mcp sync" in tasks
        assert "uv run skillsets-mcp sync && uv run skillsets-mcp check" in tasks
        assert "skillsets-verify" in tasks
        assert "--strict" not in tasks
        assert "--config" not in tasks
        assert "validate_skillsets.py" not in tasks

        pyproject = (project / "pyproject.toml").read_text(encoding="utf-8")
        assert "skillsets-mcp>=2026.12.18" in pyproject
        assert "[tool.skillsets]" not in pyproject

        quality = (project / ".config" / "mise" / "conf.d" / "quality.toml").read_text(encoding="utf-8")
        assert '"skillsets-validate"' in quality

        ci = (project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        assert "mise run skillsets-validate" in ci
        assert "skillsets-validate-strict" not in ci

        # The custom validator is gone: upstream skillsets-mcp is the only gate.
        assert not (project / "src" / "demo_skills" / "skillsets.py").exists()
        assert not (project / "scripts" / "validate_skillsets.py").exists()
        assert not (project / "tests" / "test_skillsets.py").exists()

        # Distribution models and the canonical-skill convention are documented.
        skills_agents = (project / "skills" / "AGENTS.md").read_text(encoding="utf-8")
        assert "canonical" in skills_agents.lower()
        assert "skillsets-verify" in skills_agents
        assert "canonical" in (project / "docs" / "authoring.md").read_text(encoding="utf-8").lower()
        publishing = (project / "docs" / "publishing.md").read_text(encoding="utf-8")
        assert "canonical" in publishing.lower()
        assert "skillsets-verify" in publishing
        assert "skillsets-verify" in (project / "README.md").read_text(encoding="utf-8")

    # Directory layout: one file per skillset under skillsets/.
    directory_declared = (full_project / "skillsets" / "demo-skills.toml").read_text(encoding="utf-8")
    assert "[skillsets.all]" in directory_declared
    assert 'sources = ["../skills"]' in directory_declared
    assert not (full_project / "skillsets.toml").exists()

    # File layout: a single root skillsets.toml.
    file_declared = (file_skillsets_project / "skillsets.toml").read_text(encoding="utf-8")
    assert "[skillsets.all]" in file_declared
    assert 'sources = ["./skills"]' in file_declared
    assert not (file_skillsets_project / "skillsets").exists()

    # Disabled: no declaration, no tasks, no dev dependency.
    assert not (minimal_project / "skillsets.toml").exists()
    assert not (minimal_project / "skillsets").exists()
    assert not (minimal_project / ".config" / "mise" / "conf.d" / "skillsets.toml").exists()
    assert "skillsets-mcp" not in (minimal_project / "pyproject.toml").read_text(encoding="utf-8")
    minimal_quality = minimal_project / ".config" / "mise" / "conf.d" / "quality.toml"
    if minimal_quality.is_file():
        assert "skillsets" not in minimal_quality.read_text(encoding="utf-8")


def test_skills_are_documented_as_agent_agnostic(full_project: Path) -> None:
    """The agent-agnostic contract is explicit in generated docs, not implied."""
    for relative in (
        "README.md",
        "AGENTS.md",
        "skills/AGENTS.md",
        "docs/authoring.md",
        "docs/publishing.md",
    ):
        text = (full_project / relative).read_text(encoding="utf-8").lower()
        assert "agent-agnostic" in text, relative
        assert "claude code" in text and "codex" in text and "openclaw" in text, relative


def test_legacy_include_skillsets_answer_maps_to_file(tmp_path: Path) -> None:
    """An answers file from before `skillsets_layout` keeps its declaration."""
    legacy = {key: value for key, value in FULL_ANSWERS.items() if key != "skillsets_layout"}
    legacy["include_skillsets"] = True
    project = render(tmp_path / "demo-skills", legacy)

    recorded = yaml.safe_load((project / ".copier-answers.yml").read_text(encoding="utf-8"))
    assert recorded["skillsets_layout"] == "file"
    assert (project / "skillsets.toml").is_file()
    assert not (project / "skillsets").exists()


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
    assert not (minimal_project / ".config/skillsets").exists()
    assert not (minimal_project / "skillsets.toml").exists()
    assert not (minimal_project / "skillsets").exists()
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
