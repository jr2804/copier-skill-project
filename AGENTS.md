# AGENTS.md

This repository is a **copier template**, not an application. It renders a
skill-publishing project: `skills/<name>/SKILL.md` plus scripts, tests, docs and
a Python toolchain that validates and packages those skills.

## Layout

| Path                  | What it is                                                                 |
| --------------------- | -------------------------------------------------------------------------- |
| `copier.yml`          | Questions, `_exclude` rules, `_tasks`, messages. Every answer is documented in `README.md`. |
| `extensions.py`       | Jinja filters used by `copier.yml` (slugify, git, `repo_slug`, CSV).        |
| `template/`           | The rendered tree (`_subdirectory: template`). All paths below refer to it. |
| `template/skills/`    | Plain (non-Jinja) example skill; the model for hand-authored skills.        |
| `data/*.csv`          | Dev-feature catalogue (explicit `enabled` defaults) read by the `feature_groups` default. |
| `tests/test_render.py`| Renders the template twice (maximal and minimal answers) and asserts the result. |
| `scripts/upstream-diff`| Diffs `template/` against a fresh copier-uv-plus checkout.                 |
| `scripts/next-calver-tag`| Computes the next `YYYY.MM.N` (0-indexed monthly) tag used by CI.        |
| `docs/decisions.md`   | Design decisions and open questions. Read before changing behaviour.        |

## Rules

1. **Never hand-write generated output.** Every file in a generated project
   comes from `template/` through copier. Do not patch a rendered project as a
   way to "fix" the template.
2. **A new template file needs an exclusion rule.** If a file only makes sense
   when an answer is on, add the `_exclude` entry in `copier.yml` and assert
   its absence in `tests/test_render.py::test_disabled_features_are_absent`.
3. **Keep the answers file complete.** `template/.copier-answers.yml.jinja`
   dumps `_copier_answers`; never replace it with a hand-maintained key list —
   a forgotten key silently breaks `copier update`.
4. **Do not use `trim_blocks`/`lstrip_blocks`.** The vendored tree relies on
   default whitespace handling; enabling them merges table rows and list items.
5. **Vendored files stay close to upstream `copier-uv-plus`.** Changes to
   mise tasks, ruff/ty configs, CI or `.agents/` docs should be minimal and
   noted in `docs/decisions.md`. Run `mise run upstream-diff` before syncing.
6. **StrictUndefined is on.** Every optional answer used in a template needs a
   `|default(...)` guard.
7. **Published skills are never questionnaire data.** `skills/<name>/`
   directories in `template/` (except the `example`) must not contain Jinja —
   skills are hand-authored after the render; only the dev-skill machinery
   (`include_mcp_tasks`, `feature_groups`) is templated.
8. **Upstream fixtures contain literal braces.** Upstream `data/*.csv` and
   `conf.d/mcp.toml` legitimately contain `{{...}}`; keep them on the
   allowlist in `tests/test_render.py::test_no_unrendered_jinja`.
9. **Published skills are agent-agnostic.** Never name, target or require a
   specific agent or harness (Claude Code, Codex, OpenClaw, Cursor, …) in a
   skill's directory name, `name`, `description`, instructions or metadata;
   keep that requirement in `template/skills/AGENTS.md.jinja` and the
   generated README/authoring docs.

## Commands

```bash
uv run pytest                      # render both answer sets and check the result
MISE_AUTO_INSTALL=0 mise x uv@latest -- uv run pytest   # when uv is not on PATH
copier copy --trust --defaults --vcs-ref HEAD --data-file answers.yml . /tmp/render
mise run upstream-diff             # vendored-vs-upstream divergence report
mise run test                      # full quality gate, if mise is available
```

The render tests clone the working tree, so run them before every commit; they
also prove `uv run pytest` passes inside the generated project.
