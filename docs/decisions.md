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

**Mitigation:** `mise run upstream-diff` clones a fresh `copier-uv-plus`
checkout and writes `.tmp/upstream-diff/report.txt`: files that exist only
upstream, files that exist only here, and vendored files whose content has
diverged. Review the report before every upstream sync; do not merge blindly.

## 2. Skills are hand-authored, never questionnaire data

**Decision:** there is **no `skills` question**. Published skills are plain
directories under `skills/<name>/` written after the render. The template
ships one complete example, `skills/example/` (frontmatter, a PEP 723 script,
lean tests), and the authoring docs say: copy it, rename it, rewrite it.

**Why (v2 correction):** the skills a repository *publishes* are its product,
not its configuration. A `skills` YAML answer rendered them with Jinja, which
made adding a skill a template operation and made hand-edits look like drift.
The **dev-skill machinery** (`include_mcp_tasks`, `feature_groups`, the CSV
catalogues behind `mise run add-skills`) remains questionnaire data — that is
about which skills are installed *for developing your skill*, which is exactly
what copier answers are for.

**Consequence:** `copier update` never touches `skills/` content. The
validator and `tests/test_authored_skills.py` run on whatever is on disk, so a
hand-added skill is a first-class citizen immediately.

**Migration cost:** for projects rendered by a pre-redesign revision, copier
deletes the once-yield-rendered `skills/<name>/` directories on update (files
removed from a template are removed from the project, even when locally
modified). The deletions stay unstaged, so `git restore skills/` after the
update recovers every authored skill; verified end-to-end against a `ddaa5d4`
render (71 tests, 100% coverage, validator clean).

## 3. Minimal frontmatter, no version anywhere

**Decision:** a skill's frontmatter carries `name` and `description` (the two
required keys) and optionally `license`, `allowed-tools`, `compatibility`,
`metadata`. There is **no per-skill version** — not in frontmatter, not in
`metadata.version` — and the generated `plugin.json` (if enabled) carries no
`version` or `keywords`.

**Why:** releases are git tags; `npx skills add owner/repo@v1.2.3` pins them,
and a second version field is guaranteed to drift. The specification's other
four keys are legal but optional; the validator warns only about *unknown*
keys, so power users can still use them.

**Consequence:** keep it minimalistic in the docs; the example skill shows
`name` + `description` only.

## 4. No Claude-specific plugin, no marketplace

**Decision:** no `.claude-plugin/` directory is generated, no marketplace
manifest exists in the template. The only optional manifest is the
vendor-neutral `plugin.json` (Agent Plugins 1.0.0 spec), behind
`include_portable_plugin` (default off).

**Why (user decision):** aggregator/marketplace tooling repackages and
re-distributes skills regardless of manifests; Claude-specific manifests add
maintenance surface without adding reach for this template's audience. The git
repository **is** the distribution channel (`npx skills add owner/repo`).

**Open:** if the portable `plugin.json` proves equally useless in practice,
drop it too.

## 5. Scripts are portable, the package is repository tooling

**Decision:** skill scripts are PEP 723 single files run with `uv run`, may not
import the generated package, and the package's runtime dependencies stay
empty. Validation and bundling live in the package/`scripts/` at repository
level.

**Why:** a skill directory is copied out of the repository when installed
(`npx skills add`, plain `cp`). A script importing `<package>` breaks at that
moment. PEP 723 keeps each script self-contained and still gives it pinned
dependencies.

**Decision (no fallback):** there is **no `requirements.txt` fallback** —
`uv` (usually via `mise`) is mandatory and the generated README says so
prominently. Adding a second dependency mechanism doubles the surface for
zero benefit given the toolchain this template already requires.

## 6. Lean tests live inside the skill directory

**Decision (user decision):** each skill carries its own `tests/` directory
with a **minimal** suite (structure checks, `--help` contract via `runpy`) —
lean, no subprocesses, no fixtures. The repository pytest config collects
`testpaths = ["tests", "skills"]`, and the bundler excludes `tests/` from
archives alongside `evals/`.

**Why:** colocated tests keep a copied-out skill self-describing and let the
repository suite fail on a broken skill without per-skill wiring in
`tests/`. Repository-level checks (frontmatter keys, links, all-skills
validation) live in `tests/test_authored_skills.py` and
`tests/test_skills.py`, which stay skill-agnostic.

**Cost:** the 100% coverage gate applies to the whole suite including
in-skill tests; the example is written to keep that trivial. Skills with
heavier test needs can put integration tests in the repository `tests/` tree.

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

## 8. Docs and dev environment are optional but default on

**Decision:** `enable_docs` and the mise task fragments default on,
`enable_cli` defaults off, `include_mcp_tasks` defaults **on** (dev-skill
machinery is this template's reason to exist), `include_portable_plugin`
defaults off.

**Why:** a skill repository is judged by its README, its install command and
its `SKILL.md`; everything else is optional weight. The CLI is convenience
(`validate-skills`, `bundle-skills`), and the scripts already provide the same
functionality without it.

**Open:** none — these are cheap to flip per project and `copier update` keeps
them consistent.

## Open questions

These are the decisions that still deserve a discussion (and, where a judgment
call is involved, a calibrated model's opinion rather than a regex):

1. **Description quality** — is a yes/no judgment ("does this description say
   when to use the skill?") worth a model call in validation, or is the
   current substring warning enough?
2. **Skill worth keeping** — should the template ship an optional
   "skill-triage" flow that judges whether a skill is a good candidate at all
   (reusable, non-trivial, not better as a plain README section)?
3. **`skills.sh.json` groupings** — the grouping file is optional in that
   ecosystem; generate it when `skills/` grows beyond a handful?
4. **Per-skill licenses** — some repositories ship `LICENSE.txt` per skill.
   The template currently uses the repository license plus an optional
   frontmatter field.
5. **Portable plugin.json** — see §4. Keep the opt-in manifest or drop it?
6. **`spec/` subdirectory for the whole project** — not implemented; the
   project lives at the repository root, as the surveyed repositories do.
