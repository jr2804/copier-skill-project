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
(Also fixed 2026-11-06: the per-file `--- <path>` headers previously went to
stdout instead of the report, so the "diverged" count was always 0.)

**Last check 2026-11-06:** upstream HEAD `e3e7879` (2026-11-05) predates this
fork's scaffold, so there was nothing to adopt — 0 files only-upstream, 18
files only-ours (all deliberate skill-layer additions), 18 diverged vendored
files (all deliberate redesign changes: skill-oriented README/AGENTS/CLI,
coverage tables, `to_nice_yaml` answers file, committed lockfile).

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

**Jev review:** keep the portable manifest opt-in (p = 0.69 vs 0.31 for
dropping it); `default_on` got no probability mass.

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

**Addition (Jev-decided):** the semantic question — *does this description
actually say when to use the skill?* — ships as an opt-in companion task,
`mise run skills-description-check` (TypeSafe Jev, one batched Noul per
skill, pass ≥ 0.7 / fail ≤ 0.3 / review between). It never runs in CI and a
failed API call is an error, not a "no".

**Second opinion, not a fork of the rules:** the template also installs
[`skill-check`](https://github.com/thedaviddias/skill-check) via mise
(`"npm:skill-check" = "latest"`), configured by `skill-check.config.json`
(roots `skills`; limits mirroring the spec: 64-char name, 1024-char
description, 500 body lines). Tasks: `skills-check` (runs in CI; errors fail,
warnings stay advisory), `skills-check-fix` (its `--fix` for mechanical
findings) and `skills-check-security` (its `agent-scan` pass, local only).

*Why keep two linters:* the in-repo validator stays the gate because the
repository owns its rules and they run offline in milliseconds, while
skill-check is independently maintained and covers ground the validator
deliberately leaves out — frontmatter field order, duplicate name/description
detection, token estimates, 0-100 quality scores, SARIF/HTML output. It costs
about 3.6 s and no Python. Where the two disagree, the disagreement marks a
rule worth deciding on rather than an accident.

*Not adopted:* its `--security-scan` in CI (network installs and an opaque
third-party dependency graph in every build) and its `new`/`split-body`
scaffolding (skills stay hand-authored, per decision 2).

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

## 9. Skills may be grouped in category directories

**Decision:** discovery walks `skills/` up to three levels deep
(`MAX_SKILL_DEPTH`), a directory containing `SKILL.md` is one skill and
shadows everything below it, and skill names must be unique across the whole
repository. Per-skill archives are named from the path under `skills/` joined
with dashes (`skills/writing/essay` -> `writing-essay-<version>.zip`); the
combined archive keeps the category path.

**Why:** a repository with twenty skills is unreadable as a flat list, and a
category directory is exactly what a skillset can name as one source. The depth
limit and the shadowing rule are copied from `skillsets-mcp`'s source scanner
(`catalog.py`: one skill if the path holds `SKILL.md`, otherwise a container
scanned `MAX_DEPTH = 3`, shallowest wins) so that what this repository
publishes is what a consumer's server can actually see. Uniqueness is the
server's rule too: duplicate skill names across a skillset closure are an
error, never a shadow.

**Consequences:**

- The validator reports what a consumer would silently miss: a skill nested
  inside another skill (shadowed), a skill below the depth limit, a directory
  that holds no skill at all (warning), and a duplicated name.
- `pyproject.toml` uses `--import-mode=importlib`, because two skills may
  both ship `tests/test_cli.py` and pytest's default prepend mode refuses
  duplicate module basenames (verified: collection error without it).
- `skill-check.config.json` turns `frontmatter.name_matches_directory` off.
  skill-check derives a skill's directory from the first path segment below a
  configured root, so for `skills/writing/essay/SKILL.md` it compares
  `name: essay` against `writing` and fails — with or without the category
  added to `roots` (verified against `skill-check@latest`). The in-repo
  validator enforces the leaf-directory rule instead, and every other
  skill-check rule stays on.
- Two skills whose paths join to the same archive stem (`skills/writing/essay`
  and `skills/writing-essay`) are refused by the bundler rather than silently
  overwriting each other.

**Open:** none. Flat repositories are unaffected: a top-level skill keeps its
own name in every archive.

## 10. Skillsets are an opt-in declaration, never generated content

**Decision:** a new answer `include_skillsets` (default **off**) ships a root
`skillsets.toml` plus an offline validator (`{{package_slug}}.skillsets`,
`scripts/validate_skillsets.py`, tasks `skillsets-validate` /
`skillsets-validate-strict` / `skillsets-check`). `skillsets.toml` is listed
in `_skip_if_exists`: it is rendered once and is the author's file afterwards.

**Why:** `skillsets-mcp` (jr2804/skillsets-mcp) serves named sets of skill
sources over MCP, so a host reads skills where they live instead of copying
them. A repository advertises its skillsets the way `install` probes for them:
`pyproject.toml` `[tool.skillsets] configs` -> `skillsets/*.toml` ->
`skillsets.toml` -> `.config/skillsets/*.toml`. The root file is the only one
of those that is also read by the tool's own project-level discovery and needs
no `../skills` rebasing — a relative source resolves against the directory of
the file that declares it, so `skillsets/all.toml` would have to say
`../skills` (the gap the upstream maintainer pointed out when closing issue
#1).

**Why the root file, measured against upstream `main` (51712ee):** upstream
states no recommendation; its README lists all four spellings and its canonical
example (jr2804/sdo-skills) uses a `skillsets/` directory. `install` probes in
a fixed order — `pyproject.toml` `[tool.skillsets] configs`, `skillsets/*.toml`,
`skillsets.toml`, `.config/skillsets.toml`, `.config/skillsets/` — and reads
every match of the first pattern that hits. Plain discovery (no `--config`) is
a different list: root `skillsets.toml`, `.config/skillsets.toml`,
`.config/skillsets/`. So:

| Layout | `install` | plain `catalog`/`serve` |
| --- | --- | --- |
| root `skillsets.toml` | found | found |
| `skillsets/` directory | found | **not found** (needs `--config skillsets`) |
| both | reads only the directory | reads only the root file |

A repository carrying both spellings therefore serves two different views. The
root file is the only spelling both paths read, and it needs no `../skills`
rebasing, which is why the template ships it. The template also writes
`[tool.skillsets] configs = ["skillsets.toml"]` into `pyproject.toml`: the
explicit advertisement wins the probe, so a `skillsets/` directory added later
cannot silently take over, and `skillsets-validate` checks the list offline
(missing file, path outside the repository, wrong type).

**Why off by default:** a skillset is a distribution decision, not a property
of every skill repository; the file is small and hand-authored, and the
machinery (module, script, tests, tasks) is dead weight without it. This keeps
decision 2 intact: no answer ever names a published skill or a skillset.

**What the offline validator checks** (no network, so it can be the CI gate):
the `[skillsets.<name>]` schema and its four keys, source tables
(`path`/`ref`/`optional`), relative paths resolved against the declaring
file and contained in the repository (what `install` refuses), no `ref` on a
local path, `include` targets that exist without duplicates or cycles, and a
warning when a local source holds no `SKILL.md`. Remote sources are accepted
as written; `skillsets-mcp sync` resolves them.

**Not adopted:** generating a skillset per category (categories are
hand-authored, so the template cannot know them), and a `skillsets/`
directory (kept as the documented alternative for repositories that prefer one
file per skillset — it needs `../skills`).

## Decisions reviewed by Jev (TypeSafe), 2026-11-05

The six open questions were sent as one batched request (the full document as
state, one Choice per question, a companion Noul per question asking whether
it is clearly settled, plus a 5-level Score on the document's overall
soundness; model `jev-latest`). Verdicts, applied as recorded:

| Question | Answer | p | What we did |
| --- | --- | --- | --- |
| Description-quality check | `model_optin` | 0.62 (vs 0.38 `structural_only`) | shipped `skills-description-check` (§7); conf 0.43 + companion Noul 0.32 → weakly held, keep the substring warning too |
| Skill-triage flow | `document_only` | 0.81 | stays an idea in this file; no code |
| `skills.sh.json` groupings | `optin_question` | 0.47 (non-build options sum 0.53) | **unsettled** — no scaffolding; publishing docs describe the hand-authored file |
| Per-skill licenses | `document_pattern` | 0.53 (`repo_license_only` 0.43; scaffolding 0.04) | no per-skill file; guidance in publishing docs |
| Portable `plugin.json` | `keep_optin` | 0.69 | unchanged (§4) |
| `spec/` subdirectory | `keep_root` | 0.99 | decided, no change |

Document soundness scored 2.88 with level 3 ("mostly sound, minor
refinements") at 0.76 — consistent with applying the refinements above
rather than restructuring.

### Interpretation notes

- Every companion Noul landed low (0.19–0.33): the wording asked whether an
  option is *clearly right* given only the document, which open questions
  rarely satisfy. The choice distributions, not those Nouls, carried the
  decisions; the two weakest verdicts (description check, groupings) are
  recorded with their uncertainty and implemented in their lowest-commitment
  variant on purpose.
- Nothing was overridden; where the top option's margin was thin, the
  decision taken is the one that is easiest to reverse.

### Kept as documented ideas (no code)

- **Skill-triage flow** — judge whether a skill is a good candidate at all
  (reusable, non-trivial, not better as a README section). Documented; revisit
  if a repository accumulates marginal skills.
- **`skills.sh.json` groupings** — hand-authored when a listing needs it.
- **Per-skill `LICENSE.txt`** — only when a skill's license differs from the
  repository's.
- **`spec/` subdirectory** — rejected; the project lives at the repository
  root (0.99).
