"""Custom Jinja2 extensions for copier-uv-plus template."""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

from jinja2.ext import Extension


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


class CurrentYearExtension(Extension):
    """Extension that adds current_year and system global variables."""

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


# ── Skills ────────────────────────────────────────────────────────────────
# The `skills` answer is a YAML list of mappings rendered by copier's `yield`
# tag into one directory per skill. Validation lives here (not in a Jinja
# one-liner) so it is unit-testable and reusable.

SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKILL_NAME_MAX_LENGTH = 64
SKILL_DESCRIPTION_MAX_LENGTH = 1024
REQUIRED_SKILL_KEYS = ("name", "title", "description")
OPTIONAL_SKILL_KEYS = ("license", "allowed_tools")


def validate_skills_answer(skills: object) -> str:
    """Validate the `skills` answer. Return ``""`` when valid, else the errors.

    Copier treats a non-empty validator result as a fatal error message, so this
    must return an empty string for every valid answer.
    """
    if not isinstance(skills, list) or not skills:
        return "Provide at least one skill: a YAML list of mappings with name, title and description."

    errors: list[str] = []
    seen: set[str] = set()
    for position, item in enumerate(skills, start=1):
        label = f"skill #{position}"
        if not isinstance(item, dict):
            errors.append(f"{label} must be a mapping with name, title and description.")
            continue

        missing = [key for key in REQUIRED_SKILL_KEYS if not str(item.get(key) or "").strip()]
        if missing:
            errors.append(f"{label} is missing required key(s): {', '.join(missing)}.")
            continue

        name = str(item["name"]).strip()
        label = f"skill '{name}'"
        if name != item["name"]:
            errors.append(f"{label}: the name must not have leading/trailing spaces.")
        if len(name) > SKILL_NAME_MAX_LENGTH:
            errors.append(f"{label}: the name must be at most {SKILL_NAME_MAX_LENGTH} characters.")
        if not SKILL_NAME_PATTERN.match(name):
            errors.append(f"{label}: the name must be kebab-case (lowercase letters, digits, single hyphens).")
        if name in seen:
            errors.append(f"{label}: duplicate skill name.")
        seen.add(name)

        description = str(item["description"]).strip()
        if len(description) > SKILL_DESCRIPTION_MAX_LENGTH:
            errors.append(
                f"{label}: the description must be at most {SKILL_DESCRIPTION_MAX_LENGTH} characters "
                f"(it is {len(description)})."
            )
        if not re.search(r"\buse\b|\bwhen\b", description, re.IGNORECASE):
            errors.append(
                f"{label}: the description should say WHEN to use the skill, not only what it does "
                "(e.g. 'Use when the user asks to ...')."
            )

        allowed_tools = item.get("allowed_tools")
        if allowed_tools is not None and not (
            isinstance(allowed_tools, list) and all(isinstance(tool, str) for tool in allowed_tools)
        ):
            errors.append(f"{label}: allowed_tools must be a list of strings.")

        unknown = sorted(set(item) - set(REQUIRED_SKILL_KEYS) - set(OPTIONAL_SKILL_KEYS))
        if unknown:
            errors.append(
                f"{label}: unknown key(s) {', '.join(unknown)} "
                f"(allowed: {', '.join(REQUIRED_SKILL_KEYS + OPTIONAL_SKILL_KEYS)})."
            )

    return "\n".join(errors)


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


class SkillExtension(Extension):
    """Extension that adds skill answer validation and repo helpers."""

    def __init__(self, environment):
        super().__init__(environment)
        environment.filters["validate_skills_answer"] = validate_skills_answer
        environment.filters["repo_slug"] = repo_slug
