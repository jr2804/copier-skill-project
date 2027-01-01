#!/usr/bin/env python3
"""Install dev-feature tools, MCP servers, and skillsets.

The CSV in ``.config/mise/data/`` and the skillset files in
``.config/skillsets/conf.d/`` are the single source of truth: edit them (flip
``enabled`` from 0 to 1, add a row) and re-run the mise task. This script is
what ``mise add-mcp-servers opencode pi`` invokes.

Rows with ``enabled=1`` are installed/registered; rows with ``enabled=0`` are
dormant and actively removed (best-effort — removals of never-installed
items do not fail the run). Only installation failures affect the exit code.

Each skillset gets one MCP server (``skillsets-<name>``) that serves its
skills; nothing is copied into the project.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SKILLSETS = Path(__file__).resolve().parents[2] / "skillsets" / "conf.d"

# Project-level MCP config files written by ``add-mcp`` per agent. Agents not
# listed here keep the legacy behaviour of always trying ``add-mcp remove``.
AGENT_CONFIG_FILES: dict[str, tuple[str, ...]] = {
    "claude-code": (".mcp.json",),
    "codex": (".codex/config.toml",),
    "opencode": ("opencode.jsonc", "opencode.json"),
    "pi": (".pi/mcp.json",),
    "cursor": (".cursor/mcp.json",),
    "vscode": (".vscode/mcp.json",),
    "gemini-cli": (".gemini/settings.json",),
    "amp": (".amp/settings.json",),
    "kiro-cli": (".kiro/settings/mcp.json",),
    "junie": (".junie/mcp/mcp.json",),
    "kilo-code": ("kilo.json",),
}

_DOUBLE_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
_SINGLE_QUOTED = re.compile(r"'([^']*)'")
_TOML_MCP_TABLE = re.compile(r"""\[mcp_servers\.(?:["']([^"']+)["']|([A-Za-z0-9_-]+))\]""")


@dataclass(frozen=True, slots=True)
class Command:
    """Immutable CLI invocation; chain .arg()/.opt() to build, .run() to execute."""

    argv: tuple[str, ...] = ()

    def arg(self, *values: str) -> Command:
        """Append positional arguments."""
        return Command(self.argv + values)

    def opt(self, flag: str, *values: str) -> Command:
        """Append a flag together with its values (e.g. ``.opt("-n", "name")``)."""
        return Command(self.argv + (flag, *values))

    def run(self) -> bool:
        """Echo and execute the command; return True on exit code 0."""
        print(f"$ {shlex.join(self.argv)}", flush=True)
        return subprocess.run(self.argv, check=False).returncode == 0


@dataclass(frozen=True, slots=True)
class DevFeature:
    """One row of ``dev-features.csv``: an optional tool and MCP server."""

    category: str = ""
    tool: str = ""
    tool_value: str = ""
    mcp_command: str = ""
    mcp_name: str = ""
    enabled: bool = True

    @classmethod
    def from_row(cls, row: dict[str, str]) -> DevFeature:
        """Build a feature from a CSV row, ignoring blank cells."""
        strings = {field: str(row.get(field) or "").strip() for field in cls.__dataclass_fields__ if field != "enabled"}
        return cls(enabled=row.get("enabled", "1").strip() != "0", **strings)

    @property
    def tool_table(self) -> dict[str, object] | None:
        """Parse an inline TOML table in ``tool_value`` (mise tool options)."""
        value = self.tool_value
        if not value.startswith("{"):
            return None
        try:
            return tomllib.loads(f"v = {value}")["v"]
        except (tomllib.TOMLDecodeError, KeyError):
            return None

    @property
    def mise_spec(self) -> str | None:
        """mise use spec honoring ``tool_value``.

        Empty or ``latest`` -> ``tool@latest``; an inline TOML table -> bare
        ``tool`` (its ``version``/``extras``/``uvx_args`` become
        ``--tool-option`` flags); anything else -> ``tool@<value>``.
        """
        if not self.tool:
            return None
        value = self.tool_value
        if value.startswith("{"):
            return self.tool if self.tool_table is not None else f"{self.tool}@latest"
        return f"{self.tool}@{value or 'latest'}"

    def mise_use_command(self, mise_env: str | None = None) -> Command | None:
        """Build ``mise use``; inline-table values expand to ``--tool-option``."""
        spec = self.mise_spec
        if spec is None:
            return None
        cmd = Command(("mise", "use"))
        for key, value in (self.tool_table or {}).items():
            cmd = cmd.opt("--tool-option", f"{key}={_inline_value(value)}")
        cmd = cmd.arg(spec)
        if mise_env:
            cmd = cmd.opt("--env", mise_env)
        return cmd


def _inline_value(value: object) -> str:
    """Serialize a TOML value for ``mise use --tool-option``."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    if isinstance(value, list):
        return f"[{', '.join(_inline_value(item) for item in value)}]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {_inline_value(item)}" for key, item in value.items()) + "}"
    return json.dumps(str(value))


def _manifest_rows(name: str) -> Iterator[dict[str, str]]:
    """Yield all manifest rows (a missing ``enabled`` column means enabled)."""
    path = DATA / name
    if not path.exists():
        return
    with path.open(newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            yield {key: value or "" for key, value in raw.items()}


def _features() -> list[DevFeature]:
    """All dev-feature rows, enabled and dormant."""
    return [DevFeature.from_row(row) for row in _manifest_rows("dev-features.csv")]


def load_features() -> list[DevFeature]:
    """Enabled dev-features (tools / MCP servers)."""
    return [feature for feature in _features() if feature.enabled]


def skillsets() -> list[str]:
    """Names of the skillsets declared in ``.config/skillsets/conf.d/``, sorted."""
    names: set[str] = set()
    for path in sorted(SKILLSETS.glob("*.toml")):
        with path.open("rb") as f:
            names.update(tomllib.load(f).get("skillsets", {}))
    return sorted(names)


def present_mcp_names(agent: str) -> set[str] | None:
    """MCP server names found in the agent's project config files.

    Only reads the config files (they are shared with other servers/agents;
    nothing is rewritten or deleted). Returns ``None`` for agents without a
    known config location so callers keep the legacy remove behaviour.
    """
    relative_paths = AGENT_CONFIG_FILES.get(agent)
    if relative_paths is None:
        return None
    names: set[str] = set()
    for relative in relative_paths:
        path = Path(relative)
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        names.update(_DOUBLE_QUOTED.findall(text))
        names.update(_SINGLE_QUOTED.findall(text))
        if path.suffix == ".toml":
            for groups in _TOML_MCP_TABLE.findall(text):
                names.update(group for group in groups if group)
            try:
                servers = tomllib.loads(text).get("mcp_servers")
            except tomllib.TOMLDecodeError:
                servers = None
            if isinstance(servers, dict):
                names.update(str(name) for name in servers)
    return names


def installed_mise_tools() -> set[str]:
    """Tool specs installed in mise (one ``mise ls --installed`` scan)."""
    try:
        result = subprocess.run(("mise", "ls", "--installed"), check=False, capture_output=True, text=True)
    except OSError:
        return set()
    if result.returncode != 0:
        return set()
    tools: set[str] = set()
    for line in result.stdout.splitlines():
        parts = line.split()
        if parts:
            tools.add(parts[0])
    return tools


def add_mcp_command(*args: str) -> Command:
    """Build an ``add-mcp`` command, preferring a locally installed binary."""
    executable = ("add-mcp",) if shutil.which("add-mcp") else ("bun", "x", "add-mcp")
    return Command(executable).arg(*args)


def add_mcp_servers(agent: str, mise_env: str | None = None) -> int:
    """Install enabled tools/MCP servers; best-effort remove dormant ones."""
    failures = 0
    present_mcp = present_mcp_names(agent)
    installed_tools = installed_mise_tools()
    for feature in _features():
        if not feature.enabled:
            if feature.tool and feature.tool in installed_tools:
                # ``mise uninstall`` — never ``mise remove``/``unuse``: unuse's prune
                # step screens every tracked config on the system (1000+ files,
                # 10-15 min on config-heavy machines) before deciding what to
                # delete. Uninstall only removes installed versions — no scan.
                Command(("mise", "uninstall", "--all", feature.tool)).run()
            if feature.mcp_name and (present_mcp is None or feature.mcp_name in present_mcp):
                add_mcp_command("remove", feature.mcp_name).opt("-a", agent).opt("-y").run()
            continue
        if cmd := feature.mise_use_command(mise_env):
            failures += not cmd.run()
        if feature.mcp_command and feature.mcp_name:
            failures += not add_mcp_command(feature.mcp_command).opt("-y").opt("-a", agent).opt("-n", feature.mcp_name).run()
    return failures


def add_skillsets(agent: str) -> int:
    """Register one MCP server (``skillsets-<name>``) per declared skillset."""
    failures = 0
    for name in skillsets():
        # ``--config`` names the project's skillset directory outright: plain
        # discovery would depend on where the assistant starts the server.
        serve = Command(("uvx", "skillsets-mcp", "serve", "--config", ".config/skillsets", "--skillset", name))
        failures += not add_mcp_command(shlex.join(serve.argv)).opt("-y").opt("-a", agent).opt("-n", f"skillsets-{name}").run()
    return failures


def main(argv: list[str] | None = None) -> int:
    """Dispatch a subcommand; return a nonzero exit code if anything failed."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    mcp = sub.add_parser("add-mcp-servers", help="install dev-feature tools and register MCP servers and skillsets")
    mcp.add_argument("ai_agents", nargs="+", metavar="ai_agent", help="target assistant(s): claude-code, codex, opencode, pi, ...")
    args = parser.parse_args(argv)

    failures = 0
    if args.command == "add-mcp-servers":
        for agent in args.ai_agents:
            failures += add_mcp_servers(agent, mise_env="local") + add_skillsets(agent)
    if failures:
        print(f"{failures} command(s) failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
