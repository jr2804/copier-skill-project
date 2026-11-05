<img src="assets/icon.svg" width="64" height="64" alt="">

# copier-skill-project

A [Copier](https://copier.readthedocs.io/) template for repositories that publish
**agent skills** — `skills/<name>/SKILL.md` plus the scripts, tests, docs and
release tooling that make a skill worth installing.

Most skill repositories are either a bare directory of Markdown or an
unmaintained pile of scripts. This template gives a single skill (or a small
collection) a proper home: a Python project with tests and 100% coverage, a
validator that runs in CI, installable archives, plugin manifests, and
documentation.

It inherits the full development environment of
[copier-uv-plus](https://codeberg.org/jr2804/copier-uv-plus)
(mise + uv + ruff + ty + rumdl + zensical + optional GitHub Actions), and adds
the skill layer on top.

## Quick start

```bash
uvx --with copier-templates-extensions copier copy --trust \
  https://codeberg.org/jr2804/copier-skill-project.git my-skills
```

Answer the questions, then:

```bash
cd my-skills
mise dev                  # install Python dependencies
mise run skills-validate  # check every SKILL.md
mise test                 # pytest, 100% coverage gate
mise run skills-bundle    # build dist/<skill>-<version>.zip
mise docs                 # build the documentation site
```

`copier` re-prompts nothing it already knows: `.copier-answers.yml` in the
generated project drives later `copier update` runs.

## What you get

```text
my-skills/
├── skills/
│   ├── AGENTS.md                  # authoring contract for agent contributors
│   └── pdf-tools/
│       ├── SKILL.md               # frontmatter + instructions (the shipped unit)
│       ├── scripts/pdf_tools.py   # PEP 723 script, no project imports
│       └── evals/evals.json       # trigger cases (repo-only, never shipped)
├── src/my_skills/
│   ├── skills.py                  # frontmatter, link and script validation
│   ├── bundling.py                # dist/<skill>-<version>.zip archives
│   └── cli/                       # list-skills, validate-skills, bundle-skills
├── scripts/                       # thin entry points for mise tasks and CI
├── tests/                         # pytest suite over the tooling above
├── docs/                          # authoring + publishing guides (Zensical)
├── .claude-plugin/                # plugin.json + marketplace.json
├── plugin.json                    # portable Agent Plugins 1.0.0 manifest
├── pyproject.toml  uv.lock  ruff.toml  ty.toml  .config/mise/
└── README.md  CHANGELOG.md  LICENSE  AGENTS.md
```

Each skill is generated from your answers to the `skills` question: directory
`skills/<name>/`, frontmatter `name`/`description`, a TODO-structured body, an
optional helper script and, when enabled, eval cases. Add a skill later by
copying a directory and re-running `copier update`, or by editing the `skills`
answer.

## Questions that matter

| Question | Default | Controls |
| --- | --- | --- |
| `skills` | one example skill | one directory per entry; `name`, `title`, `description`, optional `license`, `allowed_tools` |
| `layout` | `src` | `src/<package>/` or flat package layout |
| `enable_cli` | `false` | Cyclopts CLI (`list-skills`, `validate-skills`, `bundle-skills`) and its tests |
| `enable_docs` | `true` | `docs/` site, `zensical.toml`, docs CI job |
| `include_plugin_manifest` | `true` | `.claude-plugin/{plugin,marketplace}.json` |
| `include_portable_plugin` | `false` | root `plugin.json` (Agent Plugins 1.0.0) |
| `include_evals` | `false` | `skills/*/evals/evals.json` and `tests/test_evals.py` |
| `include_skill_scripts` | `true` | `skills/*/scripts/` starter script |
| `include_github_actions` | `false` | CI/workflow files |
| `release_versioning` | `tag` | tag-based or calendar versioning in CI |

The remaining questions (`project_slug`, `license`, `python_version`,
`include_*_tasks`, `feature_groups`, …) are inherited from copier-uv-plus and
behave exactly as they do there.

## What the template enforces

- **Frontmatter stays within the spec**: `name` (equals the directory name),
  `description`, and the optional `license`, `compatibility`, `metadata`,
  `allowed-tools` keys. No top-level `version` — releases are git tags, so
  `npx skills add owner/repo@v1.2.3` pins them.
- **Skills stay portable**: helper scripts carry PEP 723 inline metadata and
  never import the repository package, so a skill can be copied into another
  repository — or installed from a zip — and still work.
- **Links and entry points are checked**: `skills-validate` resolves relative
  links, checks frontmatter, and warns about scripts without inline metadata or
  a `__main__` guard.
- **Archives exclude authoring material**: `dist/<skill>-<version>.zip` holds
  `SKILL.md` plus `scripts/`, `references/`, `assets/` — never `evals/` or
  caches. Installed skills stay well under the 25 MiB / 1000 file caps.
- **Manifests have no `version`**: installs follow commits until you deliberately
  start tagging, and then exactly one manifest carries the version.

See `docs/authoring.md` and `docs/publishing.md` inside a generated project for
the full rules and the install/publish channels.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/) to run Copier
- `copier-templates-extensions` (the template registers `slugify`, git filters
  and a skill validator): `uvx --with copier-templates-extensions copier ...`
- Copier 9.5+ (the template uses the `{% yield %}` tag for repeated skills)

## Updating a generated project

```bash
cd my-skills
copier update --trust --defaults
```

Template changes arrive as a normal git merge; local skill edits and customized
config files conflict as usual. Changing an answer is
`copier update --trust --defaults --data enable_docs=false` — never edit
`.copier-answers.yml` by hand.

## Status

The template renders and its generated projects pass their own tests in two
configurations (full: CLI, docs, evals, manifests, CI; minimal: single skill,
flat layout, no CLI/docs/evals/CI). Discussion items — single-skill layouts that
put `SKILL.md` at the repository root, a `skills.sh.json` groupings file, and a
`--help` contract test for skill scripts — are tracked in `docs/decisions.md`.

## License

MIT — see [LICENSE](LICENSE).
