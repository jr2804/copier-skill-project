<img src="assets/icon.svg" width="64" height="64" alt="">

# copier-skill-project

A [Copier](https://copier.readthedocs.io/) template for repositories that publish
**agent skills** — `skills/<name>/SKILL.md` plus the scripts, tests, docs and
release tooling that make a skill worth installing.

Most skill repositories are either a bare directory of Markdown or an
unmaintained pile of scripts. This template gives a single skill (or a small
collection) a proper home: a Python project with tests and 100% coverage, a
validator that runs in CI, installable archives, and documentation.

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
cp -r skills/example skills/<your-skill-name>   # author your skill
mise run skills-validate  # check every SKILL.md
mise run skills-check     # independent linter (skill-check) second opinion
mise test                 # pytest, 100% coverage gate (includes in-skill tests)
mise run skills-bundle    # build dist/<skill>-<version>.zip
mise docs                 # build the documentation site
```

The questionnaire's dev-skill section (`include_mcp_tasks`,
`feature_groups`) is about skills installed **for developing your skill**
(`mise run add-skills`, driven by the CSV catalogues) — the skills you publish
are never questionnaire data: you author them by hand under `skills/`.

`copier` re-prompts nothing it already knows: `.copier-answers.yml` in the
generated project drives later `copier update` runs.

## What you get

```text
my-skills/
├── skills/
│   ├── AGENTS.md                  # authoring contract for agent contributors
│   └── example/
│       ├── SKILL.md               # frontmatter + instructions (the shipped unit)
│       ├── scripts/example.py     # PEP 723 script, no project imports
│       └── tests/test_example.py  # lean tests (repo-only, never shipped)
├── src/my_skills/
│   ├── skills.py                  # frontmatter, link and script validation
│   ├── bundling.py                # dist/<skill>-<version>.zip archives
│   └── cli/                       # list-skills, validate-skills, bundle-skills
├── scripts/                       # thin entry points for mise tasks and CI
├── tests/                         # pytest suite over tooling + authored skills
├── docs/                          # authoring + publishing guides (Zensical)
├── plugin.json                    # optional portable Agent Plugins 1.0.0 manifest
├── pyproject.toml  uv.lock  ruff.toml  ty.toml  .config/mise/
├── skill-check.config.json        # second-opinion linter configuration
└── README.md  CHANGELOG.md  LICENSE  AGENTS.md
```

Skills are **hand-authored**: the template ships one complete example
(`skills/example/`); you copy it, rename it, and rewrite it. No re-render is
needed to add a skill — it is a file operation, validated by
`mise run skills-validate` and collected by the repository test suite.

## Questions that matter

| Question | Default | Controls |
| --- | --- | --- |
| `layout` | `src` | `src/<package>/` or flat package layout |
| `enable_cli` | `false` | Cyclopts CLI (`list-skills`, `validate-skills`, `bundle-skills`) and its tests |
| `enable_docs` | `true` | `docs/` site, `zensical.toml`, docs CI job |
| `include_portable_plugin` | `false` | root `plugin.json` (vendor-neutral Agent Plugins 1.0.0) |
| `include_github_actions` | `false` | CI/workflow files |
| `release_versioning` | `tag` | tag-based or calendar versioning in CI |
| `include_mcp_tasks` | `true` | dev-skill/MCP machinery: `add-skills`/`add-mcp-servers` mise tasks + CSV catalogues |
| `feature_groups` | all groups | which dev-skill/dev-feature groups ship enabled in the CSVs |

There is deliberately **no `skills` question** and no Claude-specific plugin or
marketplace manifest: published skills live at `skills/<name>/SKILL.md` and are
written by hand; aggregators repackage skills anyway, so the git repository is
the distribution channel (`npx skills add owner/repo[@tag][ --skill name]`).

The remaining questions (`project_slug`, `license`, `python_version`,
`include_*_tasks`, `feature_groups`, …) are inherited from copier-uv-plus and
behave exactly as they do there.

## What the template enforces

- **Frontmatter stays within the spec**: `name` (equals the directory name),
  `description`, and the optional `license`, `compatibility`, `metadata`,
  `allowed-tools` keys. No version fields anywhere — releases are git tags, so
  `npx skills add owner/repo@v1.2.3` pins them.
- **Skills stay portable**: helper scripts carry PEP 723 inline metadata and
  never import the repository package, so a skill can be copied into another
  repository — or installed from a zip — and still work. **uv (and mise) are
  mandatory**: no `requirements.txt` fallback exists or will be added.
- **Lean tests inside the skill**: `skills/<name>/tests/` is collected by the
  repository suite but excluded from archives — structure and `--help` checks,
  nothing heavier.
- **Links and entry points are checked**: `skills-validate` resolves relative
  links, checks frontmatter, and warns about scripts without inline metadata or
  a `__main__` guard.
- **Archives exclude authoring material**: `dist/<skill>-<version>.zip` holds
  `SKILL.md` plus `scripts/`, `references/`, `assets/` — never `tests/`,
  `evals/` or caches. Installed skills stay well under the 25 MiB / 1000 file caps.
- **A second, independent linter**: [skill-check](https://github.com/thedaviddias/skill-check)
  runs in CI as `mise run skills-check` (errors fail, warnings advisory) and
  reports 0-100 quality scores per skill; `skills-check-fix` applies its safe
  automatic fixes, `skills-check-security` runs its security scan locally.
  `skill-check.config.json` pins the same limits the validator uses.

See `docs/authoring.md` and `docs/publishing.md` inside a generated project for
the full rules and the install/publish channels.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/) to run Copier
- `copier-templates-extensions` (the template registers `slugify`, git filters
  and CSV readers): `uvx --with copier-templates-extensions copier ...`
- Copier 9.5+

## Maintaining this template

```bash
uv run pytest              # render full + minimal, assert the result
mise run upstream-diff     # diff template/ against a fresh copier-uv-plus
                           # checkout -> .tmp/upstream-diff/report.txt
```

`upstream-diff` is a review aid for syncing upstream changes into the vendored
tree (`template/`), listing files that appeared upstream, files we renamed or
added, and vendored files that have diverged.

## Updating a generated project

```bash
cd my-skills
copier update --trust --defaults
```

Template changes arrive as a normal git merge; local skill edits and customized
config files conflict as usual. Changing an answer is
`copier update --trust --defaults --data enable_docs=false` — never edit
`.copier-answers.yml` by hand.

### Migrating from a pre-redesign revision

Projects rendered by an earlier revision of this template (one whose answers
file still contains a `skills:` list) must run one extra step after
`copier update`: copier deletes the directories the old revision rendered
(`skills/<name>/`, `docs/skills/`, `.claude-plugin/`) because the new template
no longer generates them — even locally-modified files, and the deletions stay
**unstaged**. Recover what you authored and keep the rest removed:

```bash
copier update --trust --defaults --vcs-ref HEAD
git restore skills/          # bring back your hand-authored skills
# optional: git restore docs/skills/ .claude-plugin/   # or accept the removal
mise run skills-validate && mise test
```

Newer projects never hit this: the current template does not render anything
under `skills/` except the plain `example`.

## Status

The template renders and its generated projects pass their own tests in two
configurations (full: CLI, docs, dev-skill machinery, portable manifest, CI;
minimal: flat layout, no CLI/docs/CI). The open design questions were decided
by a Jev (TypeSafe) review of `docs/decisions.md` — see "Decisions reviewed by
Jev" there; the one remaining judgment call (description-quality check) ships
as an opt-in task with its uncertainty recorded.

## License

MIT — see [LICENSE](LICENSE).
