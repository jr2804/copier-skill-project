# Design decisions

This template scaffolds a **skill-publishing repository**: one or more agent
skills (`skills/<name>/SKILL.md`), optional portable scripts, tests, docs and a
Python toolchain that validates and packages them.

Every entry below records a decision, the reason behind it, and what is still
open.

## 1. Vendored fork instead of a template-of-templates

**Decision:** `copier-skill-project` vendors the `copier-uv-plus` tree
(`template/`, the mise/ruff/ty/zensical configuration, the DOX `.agents/` docs,
CI workflows) instead of depending on it.

**Why:** Copier has no template inheritance — a template is a directory, and a
project records exactly one `_src_path`. A recipe that runs `copier copy`
twice leaves two answers files and two update paths and breaks the "one
`copier update`" promise. Vendoring keeps one answers file, one update, one
place to fix a bug.

**Cost:** upstream fixes must be pulled manually. The fork therefore keeps
upstream files byte-identical where possible, and every change to a vendored
file is called out in this document or in a comment.

**Open:** should we add a `.config/upstream.json` + a `mise run upstream-diff`
task that diffs this repo against a fresh `copier-uv-plus` render and writes a
report? It would make sync cheap without merging history.

## 2. Skills are declared data, rendered by `yield`

**Decision:** the question `skills` is a YAML list of mappings; each entry is
rendered by copier's `{% yield skill from skills %}` tag into a directory
`skills/<name>/`. The same list drives the docs pages, the marketplace manifest
and the changelog.

**Why:** the file layout itself depends on the answer (one directory per
skill), which is exactly what `yield` exists for. A separate question per
skill cannot express a variable-length list.

**Consequence:** `copier update` re-renders skill directories from the answers
file, so a skill added by hand is not known to the template. Adding skills
therefore means editing `skills:` (via `copier update --data`), which is
intentional: it keeps docs, manifests and archives in sync.

**Open:** accept a directory scan as an alternative source of truth? It would
make hand-authored skills first-class but would break the "answers describe the
project" invariant that `copier update` relies on. Recommendation: keep the
list authoritative, and let the validator tell the user when a directory on
disk is missing from the answers.

## 3. Only portable frontmatter is generated

**Decision:** generated `SKILL.md` frontmatter contains `name`, `description`
and optionally `license` and `allowed-tools`. `compatibility` and `metadata`
are documented but not generated.

**Why:** `name`, `description`, `license`, `compatibility`, `metadata` and
`allowed-tools` are the six fields in the published specification; anything
else (Claude Code's `argument-hint`, `when_to_use`, `model`, `hooks`) makes
other clients reject the file outright. Generating the portable subset keeps
one skill usable in every client.

**Open:** should `metadata.version` be generated per skill? It is the only
portable place for a per-skill version, but two versions (repository tag and
per-skill `metadata.version`) drift. Current recommendation: no per-skill
version unless a skill is published independently.

## 4. No `version` in the plugin manifests

**Decision:** `.claude-plugin/plugin.json`, `marketplace.json` and the portable
`plugin.json` carry no `version`; releases are git tags, and the Python
package derives its version from git.

**Why:** a version field that must be bumped by hand in three manifests is
guaranteed to drift, and the surveyed repositories either omit it or treat git
as the source of truth.

**Open:** if a marketplace requires `version`, generating it from
`setuptools-scm`/`uv-dynamic-versioning` at release time (not authoring time)
is the least-bad option.

## 5. Scripts are portable, the package is repository tooling

**Decision:** skill scripts are PEP 723 single files run with `uv run`, may not
import the generated package, and the package's runtime dependencies stay
empty. Validation and bundling live in the package/`scripts/` at repository
level.

**Why:** a skill directory is copied out of the repository when installed
(`npx skills add`, `--plugin-url`, plain `cp`). A script importing
`<package>` breaks at that moment. PEP 723 keeps each script self-contained and
still gives it pinned dependencies.

**Open:** offer a `requirements.txt` fallback for hosts without `uv`? It adds a
second dependency mechanism to document and test; recommendation: no, unless
users ask.

## 6. Tests live outside `skills/`

**Decision:** `tests/test_skills.py`, `test_bundling.py`, `test_cli.py`,
`test_evals.py` cover the tooling and the generated skills; nothing test-shaped
ships inside `skills/<name>/` except `evals/` when enabled — and `evals/` is
excluded from the archives.

**Why:** installers copy the whole skill directory, and a stray `test-*.md` is
a documented trigger for validation failures. Evals are development material,
so they belong in the repository but not in a distributed archive.

**Open:** run evals? Today `evals/evals.json` is a schema-checked fixture, not
an executed test, because execution needs a model call per case. A `mise run
skills-eval -- --expensive` task, disabled by default, is the natural next
step.

## 7. Validation is structural, at the repository level

**Decision:** `scripts/validate_skills.py` (thin wrapper over
`<package>.skills`) checks: frontmatter keys and types, `name` pattern and
`name == directory`, description length and "when to use" wording, body length,
local links and anchors, script entry points and PEP 723 metadata. `--strict`
turns warnings into errors; CI runs the strict variant plus bundling.

**Why:** these are the checks every surveyed repository converged on, and all
of them fail fast without network or model access. Formatting rules that the
spec leaves open (description phrasing, headings) stay warnings so the
validator never blocks a legitimate skill.

**Open:** semantic checks (does the description actually trigger?) cannot be
answered by regexes. That is the natural place for a calibrated model call
— see [Open questions](#open-questions).

## 8. One plugin per skill, one plugin manifest per repository

**Decision:** `.claude-plugin/marketplace.json` lists one plugin entry per
skill (`strict: false`, explicit `skills: ["./skills/<name>"]`) so users can
install a single skill; `.claude-plugin/plugin.json` names the repository.

**Why:** Claude Code's marketplace requires a name match between the entry and
the plugin, and `strict: false` plus an explicit `skills` list is the
documented way to expose a subset. Per-skill entries make a multi-skill
repository installable piecemeal without publishing several repositories.

**Open:** install names collide when two skills share a name across
marketplaces; documented, not solved.

## 9. Docs and dev environment are optional but default on

**Decision:** `enable_docs` and the mise task fragments default on,
`enable_cli` defaults off, `include_plugin_manifest` and
`include_skill_scripts` default on, `include_evals` and
`include_portable_plugin` default off.

**Why:** a skill repository is judged by its README, its install command and
its `SKILL.md`; everything else is optional weight. The CLI is convenience
(`validate-skills`, `bundle-skills`), and the scripts already provide the same
functionality without it.

**Open:** none — these are cheap to flip per project and `copier update` keeps
them consistent.

## Open questions

These are the decisions that still deserve a discussion (and, where a judgment
call is involved, a calibrated model's opinion rather than a regex):

1. **Skill list vs. directory scan** — see §2. Should the validator offer a
   `--sync-answers` mode that writes hand-added directories back into
   `skills:`?
2. **Executed evals** — see §6. Worth an opt-in task with a budget guard?
3. **Description quality** — is a yes/no judgment ("does this description say
   when to use the skill?") worth a model call in validation, or is the
   current substring warning enough?
4. **Skill worth keeping** — should the template ship an optional
   "skill-triage" flow that judges whether a skill is a good candidate at all
   (reusable, non-trivial, not better as a plain README section)?
5. **`skills.sh.json` groupings** — the grouping file is optional in that
   ecosystem; generate it when `skills` grows beyond a handful?
6. **Per-skill licenses** — some repositories ship `LICENSE.txt` per skill.
   The template currently uses the repository license plus an optional
   frontmatter field.
7. **Upstream sync** — see §1. Generate a diff report, or rely on periodic
   manual merges?
8. **`spec/` subdirectory for the whole project** — not implemented; the
   project lives at the repository root, as the surveyed repositories do.
