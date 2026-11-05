# AGENTS.md

This repository is a **copier template**, not an application. It renders a
skill-publishing project: `skills/<name>/SKILL.md` plus scripts, tests, docs and
a Python toolchain that validates and packages those skills.

## Layout

| Path                  | What it is                                                                 |
| --------------------- | -------------------------------------------------------------------------- |
| `copier.yml`          | Questions, `_exclude` rules, `_tasks`, messages. Every answer is documented in `README.md`. |
| `extensions.py`       | Jinja filters used by `copier.yml`, including `validate_skills_answer`.     |
| `template/`           | The rendered tree (`_subdirectory: template`). All paths below refer to it. |
| `data/*.csv`          | Dev-feature catalogue read by the `feature_groups` question default.        |
| `tests/test_render.py`| Renders the template twice (maximal and minimal answers) and asserts the result. |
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
   noted in `docs/decisions.md`.
6. **StrictUndefined is on.** Every optional answer used in a template needs a
   `|default(...)` guard.

## Commands

```bash
uv run pytest                      # render both answer sets and check the result
copier copy --trust --defaults --data-file answers.yml . /tmp/render
mise run test                      # full quality gate, if mise is available
```

The render tests clone the working tree, so run them before every commit; they
also prove `uv run pytest` passes inside the generated project.
