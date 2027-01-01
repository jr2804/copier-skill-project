"""Custom Jinja2 extensions for copier-uv-plus template."""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import tomllib
import unicodedata
from datetime import date
from pathlib import Path

from jinja2.ext import Extension

SKILLSETS_DIR = Path(__file__).resolve().parent / "template" / ".config" / "skillsets" / "conf.d"


def git_user_name(default: str = "User") -> str:
    """Get git user name or return default."""
    try:
        result = subprocess.run(
            ["git", "config", "user.name"],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip() or default
    except Exception:
        return default


def git_user_email(default: str = "user@example.com") -> str:
    """Get git user email or return default."""
    try:
        result = subprocess.run(
            ["git", "config", "user.email"],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip() or default
    except Exception:
        return default


def slugify(value: str, separator: str = "-") -> str:
    """Slugify a string."""
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value.lower())
    return re.sub(r"[-_\s]+", separator, value).strip("-_")


def _read_csv(filename: str) -> list[dict[str, str]]:
    """Read a CSV file relative to the template root.

    Returns a list of dicts (one per row), keyed by the CSV header.
    Empty cells become empty strings.
    """
    template_root = Path(__file__).resolve().parent
    csv_path = (template_root / filename).resolve()
    with open(csv_path, encoding="utf-8", newline="") as f:
        return [{key: value or "" for key, value in row.items()} for row in csv.DictReader(f)]


def csv_quote(value: str | None) -> str:
    """Escape a value for CSV output: quote + double embedded quotes when needed.

    None (short CSV rows yield None from DictReader) renders as an empty cell.
    """
    value = "" if value is None else str(value)
    if any(ch in value for ch in ',"\n\r'):
        return '"' + value.replace('"', '""') + '"'
    return value


def _skillset_groups() -> list[str]:
    """Names of the skillsets the template declares, sorted.

    Reads the ``[skillsets.<name>]`` tables of
    ``template/.config/skillsets/conf.d/*.toml`` so the ``feature_groups``
    default cannot drift from the skillset files.
    """
    groups: set[str] = set()
    for path in sorted(SKILLSETS_DIR.glob("*.toml")):
        with path.open("rb") as f:
            groups.update(tomllib.load(f).get("skillsets", {}))
    return sorted(groups)


class GitExtension(Extension):
    """Extension that adds git user filters."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.filters["git_user_name"] = git_user_name
        environment.filters["git_user_email"] = git_user_email


class SlugifyExtension(Extension):
    """Extension that adds slugify filter."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.filters["slugify"] = slugify


class ReadCsvExtension(Extension):
    """Extension that adds read_csv global for data-driven template iteration."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.globals["read_csv"] = _read_csv
        environment.filters["csv_quote"] = csv_quote


class SkillsetsExtension(Extension):
    """Extension that adds the skillset_groups global (the template's skillset names)."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.globals["skillset_groups"] = _skillset_groups


_GITHUB_REPO_URL = re.compile(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$")


def pages_url(repo_url: str | None) -> str:
    """Map a GitHub repository URL to its GitHub Pages site URL.

    ``https://github.com/<owner>/<repo>`` becomes
    ``https://<owner>.github.io/<repo>/``. A ``<owner>.github.io`` repository
    becomes ``https://<owner>.github.io/``. Any other URL is returned unchanged.
    """
    if not repo_url:
        return ""
    original = str(repo_url)
    match = _GITHUB_REPO_URL.match(original.strip())
    if not match:
        return original
    owner, repo = match.groups()
    if repo.lower() == f"{owner.lower()}.github.io":
        return f"https://{owner}.github.io/"
    return f"https://{owner}.github.io/{repo}/"


class PagesUrlExtension(Extension):
    """Extension that adds the pages_url filter for GitHub Pages site URLs."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.filters["pages_url"] = pages_url


class CurrentYearExtension(Extension):
    """Extension that adds current_year, system, and repo helpers."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.globals["current_year"] = str(date.today().year)
        # Detect operating system for conditional template logic
        if sys.platform.startswith("win"):
            environment.globals["system"] = "windows"
        elif sys.platform.startswith("darwin"):
            environment.globals["system"] = "macos"
        else:
            environment.globals["system"] = "linux"
        environment.filters["repo_slug"] = repo_slug


def repo_slug(repo_url: str | None) -> str:
    """Reduce a repository URL to ``owner/name`` (empty string when unknown).

    Accepts https/https URLs, ``git@host:owner/name.git`` and bare ``owner/name``.
    Used for install instructions such as ``npx skills add owner/name``.
    """
    if not repo_url:
        return ""
    value = str(repo_url).strip().rstrip("/")
    if value.startswith("git@"):
        _, _, value = value.partition(":")
    else:
        value = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", value)
        parts = value.split("/", 1)
        value = parts[1] if len(parts) == 2 and ("." in parts[0]) else value
    value = value.removesuffix(".git")
    segments = [segment for segment in value.split("/") if segment]
    return "/".join(segments[-2:])
