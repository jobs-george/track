# Agent tracking systems: survey and recommendations (2026-12-01)

The aim is to replace the ad-hoc, per-project tracking systems (ledgers, campaigns, boards, handoffs) with one reusable template. This note records the evidence: a survey of the projects in the author's projects folder, a web and literature review, and an opinion on what to build.

---

## 1. What already exists in the author's projects

### Two lineages

| Lineage | Projects | Dates | Shape |
|---|---|---|---|
| **Ledger** (C++) | a licensing demo, two product repositories (a licensing update and an installer); ADR-only in two importer repos; a C++/Qt/web monorepo (ROADMAP + ADRs) | Mar–Nov 2026 | One feature-scoped folder (`docs/licensing/`, `docs/installer/`) of UPPERCASE single files: `LEDGER.md` (status block that gets rewritten + append-only work log), `CAMPAIGN.md`/`STATE.md`, `DECISIONS-OPEN.md`, `ROADMAP.md`, `BUGFIXES.md`, `TRAPS.md` |
| **`docs/tracking/`** (R) | Project A (origin, 2026-10-08) → Project B → Project C → Project D | Oct–Nov 2026 | One file per item, with templates (below). Copied project to project; the templates are byte-identical apart from line endings |

None of the projects has a hook, slash command, skill or CI check that touches the tracking docs. Everything is prose plus agent discipline. Agents wrote one-off Python scripts to splice BOARD.md (12 such scripts in one project's `.scratch/`).

### The mature core (`docs/tracking/`)

```
docs/tracking/
  README.md     the system: IDs, statuses, agent protocol, rules
  BOARD.md      single entry point: active campaigns, open issues, next actions, latest handoff
  campaigns/    CAMP-NN-<slug>.md   goal, exit criteria, out of scope, phase table (Pn ↔ branch/PR ↔ issues), risks, log
  issues/       NNNN-<slug>.md      ISSUE-NNNN; type/status/severity/campaign/opened/closed; problem/evidence/repro/fix/log
  decisions/    NNNN-<slug>.md      DEC-NNNN; ADR: context/decision/alternatives/consequences; superseded_by
  handoffs/     YYYY-MM-DD-<slug>.md  done / current state / next steps / gotchas / touched
  templates/
```

CLAUDE.md protocol:
- **Start:** read BOARD and the newest handoff.
- **During:** every finding gets an issue file ("never leave a finding only in chat"). Status goes in both the frontmatter and BOARD. Logs are append-only.
- **End:** update BOARD, the campaign and issues, write a handoff, commit as `docs(tracking): …`.
- **Throughout:** mark anything unchecked "(unverified)".

### Size and health

| | Campaigns | Issues | Decisions | Handoffs | BOARD |
|---|---|---|---|---|---|
| Project A | 19 | 243 | 14 | 56 (21 on one day) | 225 lines / 54 KB |
| Project B | 22 | 40 | 6 | 20 | 76 lines |
| Project C | 11 | 392 | 42 | 48 | 421 lines / 88 KB / 216 commits |
| Project D | 6 | 22 | 4 | 6 | 58 lines |

### What worked

- **The template spread.** It reached three more projects in six weeks with almost no edits.
- **Issue-per-finding gives a real audit trail.** Project C's `acceptance.R` even queries issue status.
- **Decisions get cited.** Decisions written as statements, with the rejected alternatives, are referenced throughout CLAUDE.md files.
- **"Pick up cold" and "same commit as the work"** are shared by both lineages.
- **The C++ ledger has a Proven / Not proven discipline.** Each log entry has to say what it did *not* prove. This is stronger than the R lineage's "(unverified)".
- **Repo decisions and shipped decisions are kept apart.** Project C separates DEC-NNNN (repository decisions) from D-NNNN (data decisions that ship with the package).

### What rotted (verified)

1. **BOARD is maintained by hand and drifts.**
   - Project C: 63 closed issues are still listed, 51 "open" rows say "closed", and the "latest handoff" link is stale.
   - Project A "Next actions" still calls a campaign active after it closed.
   - The same stale links show up in Projects B and D.
2. **Campaign files turn into logs.** Project A CAMP-15 is **6,426 lines**, about 6,080 of them `## Log`. Its live state then moved to `docs/camp15/README.md`, so "where are we" is split across two files.
3. **Status vocabularies drift.**
   - Project C issues: `done` 93 vs `closed` 55, with neither normalised.
   - Project A issues: about 35 `status: open (<prose>)` variants.
   - Issue types grew far beyond the template.
4. **Scope churn is expensive.** DEC-0018 re-cut CAMP-01 and 03–06 in Project C, followed by DEC-0026 and DEC-0041. Every re-scope took a full decision record plus edits across many files.
5. **Parallel agents break "highest number + 1".** This led to `draft-*` issues, reserved ID ranges (`PARALLEL-WORK.md`), per-stream BOARD row ownership, and divergent BOARDs on two branches (ISSUE-0149).
6. **ID series multiply.** Project B's README needs a legend for about 30 series.
7. **Hard-coded pointers go stale.** Project B's CLAUDE.md "Resuming work" section names specific handoff files.
8. **Handoffs are written too often.** With 21 in a day, "newest handoff" is ambiguous, and template adherence drops: only 24 of 56 have "Next steps".
9. **Internal IDs leak into deliverables.** "CAMP-XX" appeared in Project D's report for colleagues.
10. **Decisions are left hanging.** Two `proposed` decisions have waited six weeks, and `DECISIONS-OPEN.md` contains only taken decisions.
11. **The plan lives outside the repo.** Project B's approved plan exists only in `~/.claude/plans/`.

### Idiosyncrasies that actually differ between projects

- **R package:** `devtools::check()` as the gate; `docs/` must be build-ignored; dev-only blocks are stripped for a public CRAN repo; registers in `data-raw/`.
- **C++ / Windows / team repo:** CLAUDE.md must stay **untracked** (the repo owner's rule). Evidence comes from VMs, screenshots and PowerShell harnesses. Decisions are framed for a product owner as options, a recommendation and a cost.
- **Analysis / paper / business case:** registers (runs, models, hypotheses, lockbox), figure IDs, outgoing communications (COMM-NN), and a deliverable that must not contain internal IDs.

The project's *kind* and *repo ownership* matter more than its language. Language mostly changes "what is the check command" and "how do we keep docs out of the build".

### From prompt history

The user returns to the same few prompts repeatedly. They are candidates for commands:
- "update the plan with what's been done, what you've learned, what's next"
- "do a final sweep before…"
- "continue autonomously until you need my input"
- "how far through the campaign are we?"
- "plan the next campaign"

Handoffs also cross repos and machines: a demo repository → the product repository, and HPC agent ↔ Windows agent.

---

## 2. What others do

### Vendor guidance

- **Anthropic.**
  - Keep CLAUDE.md under 200 lines, and "only write what Claude can't find by reading the repo".
  - Procedures go in **skills**, path rules in `.claude/rules/`, and must-hold rules in **hooks** (CLAUDE.md is advisory).
  - Plugins are the official way to reuse a setup across repos.
  - "Effective harnesses for long-running agents" (Nov 2025) describes an initializer session, `claude-progress.txt` + git log, a JSON feature list where agents may only flip `passes`, `init.sh` + smoke test, and one feature per session.
  - The Mar 2026 follow-up says every harness component encodes an assumption about what the model can't do, and should be removed as models improve.
  - Hooks: `SessionStart` can inject up to 10k characters; `PreCompact` steers the compaction summary; `Stop` can block "done".
- **OpenAI.**
  - The "Harness engineering" post (Feb 2026) is the closest match to this work. AGENTS.md is about 100 lines and is "a map, not a manual". `docs/` is the system of record, with `exec-plans/active|completed/` and `tech-debt-tracker.md`.
  - **CI checks docs freshness, and a recurring "doc-gardening" agent opens PRs when docs drift from the code.** The single big file failed because it went stale and couldn't be checked mechanically.
  - **ExecPlans** (PLANS.md) are self-contained living plans with mandatory Progress (timestamped), Surprises & Discoveries, Decision Log, and Outcomes & Retrospective sections.
- **AGENTS.md** is the cross-tool name for the instruction file, now under the Linux Foundation and used by 60k+ repos. Copilot, Gemini and Kiro follow the same pattern: a small root file plus path-scoped rules.
- **No vendor standardises handoffs, decisions or campaigns.**

### Open-source frameworks

| Framework | Core idea | Lesson |
|---|---|---|
| Cline Memory Bank | 6 fixed files, read *all* every task | Token-heavy; superseded by compaction |
| GitHub Spec Kit | constitution + per-feature spec/plan/tasks, slash commands | Criticised for markdown volume, duplicating the code, "spec-first not spec-anchored", and being waterfall-like |
| BMAD | 19 persona agents, many artifacts | Token and re-sharding burden |
| Agent OS | v3 **removed** spec/tasks/orchestration (plan mode does it) | Heavy frameworks get absorbed by the harness |
| Task Master | PRD → task graph via MCP | MCP context cost |
| beads | Dolt/JSONL issue graph, hash IDs, `bd ready`, memory decay | Solves concurrency and retirement, but "very buggy" and an opaque store |
| Backlog.md | Markdown task per file + decisions + CLI/MCP | Closest off-the-shelf match to `issues/` and `decisions/` |
| Continuous Claude | ledger + `/create_handoff` / `/resume_handoff` + hooks | Same vocabulary as these projects; hooks reload state |
| Letta context repos | memory = markdown in git, reflection/defrag subagents | Even the MemGPT company moved to git-backed files |

### Literature

- **Do context files help?** The evidence is mixed.
  - Gloaguen et al. 2026 (arXiv:2602.11988): no general success gain and +20% cost. LLM-generated files are worse than human-written ones; repository overviews don't help.
  - Lulla et al. 2026 (arXiv:2601.20404): −28.6% runtime and −16.6% tokens, with the same completion.
  - Khatri 2026 (arXiv:2607.27250): the choice of context strategy doesn't move correctness.
- **Instruction load.** IFScale (arXiv:2507.11538) and Chroma's "Context Rot" show adherence falls as instructions and context grow.
- **Editing memory.** ACE (arXiv:2510.04618) finds that whole-file LLM rewrites cause "context collapse", and incremental itemised updates work better. This supports append-only logs and keeping agents from regenerating whole tracking files.
- **Multi-session memory.** DreamBench-SWE (arXiv:2608.20664): any external memory beats none (82–97 vs 21 of 180), but the differences between memory designs were not significant. MemoSync (arXiv:2611.24165): memory that the developer can see and edit improves outcomes.
- **No study evaluates multi-file tracking systems** (campaigns, handoffs, ledgers). The approach used here is untested territory.

### Consensus vs contested (late 2026)

- **Agreed:**
  - a short always-loaded root file that acts as a map
  - progressive disclosure (skills, path rules, linked docs)
  - repo docs as the system of record and git as the history
  - hooks or CI for anything mandatory
  - living plans for long work
  - verify before marking done
- **Contested:**
  - whether context files help at all
  - markdown vs a structured store for task state
  - how much up-front spec to write
  - agent-written vs human-written memory
  - compaction vs reset plus handoff
- **No standard exists for the inner layer** (campaigns, handoffs, decisions, issues).

---

## 3. Opinion

**The design is fine; the maintenance model is the problem.** The `docs/tracking/` kernel is more complete than most published frameworks; only OpenAI's ExecPlans plus doc-gardening is comparable. Every failure in §1 comes from one of these:
- derived views (BOARD) maintained by hand
- free-text fields where a closed vocabulary was intended
- no size limits or retirement policy
- no allocation rule for parallel agents
- nothing enforced mechanically

The fix is to keep the kernel and add a small amount of determinism.

### Recommended shape

1. **Keep markdown and YAML frontmatter as the store, and treat frontmatter as the database.** It is human-reviewable, diffs in git, works on Windows, HPC and Linux, and needs no service. Don't adopt beads or an MCP tracker.
2. **Generate BOARD; don't hand-edit it.** A small, dependency-free script (`track board`) builds it from frontmatter: active campaigns with phase progress, open issues, proposed decisions, a waiting-on-user section, and the latest handoff. A short hand-written "Next actions / notes" block stays editable. This removes rot items 1, 7 and part of 8.
3. **`track lint`** checks closed status and type vocabularies, required frontmatter, broken ID links, campaign-file size caps, and internal IDs appearing in deliverable paths. It runs as a pre-commit hook and/or Stop hook, and in CI where one exists.
4. **Size and lifecycle rules.**
   - A campaign file holds the plan and *current* progress only. History goes in handoffs, and a closed campaign gets an Outcomes/Retrospective section (from ExecPlans).
   - One handoff per session, not per task.
   - Decisions are immutable once accepted and are superseded, not edited.
   - A cheap campaign re-scope operation: a `rescoped` status plus `superseded_by`, without a full decision record.
5. **Parallel work.** Workers write `draft-` items; the coordinator (or `track renumber`) assigns IDs when merging. This codifies what emerged organically in Project A and Project C.
6. **Borrow the Proven / Not proven discipline from the C++ ledger.** Handoffs and phase closes state what was verified and what wasn't.
7. **Inject state with a `SessionStart` hook** (generated BOARD summary + latest handoff, under 10k characters), instead of relying on "read BOARD first" in CLAUDE.md. Add a `PreCompact` reminder to write a handoff.
8. **Skills for the recurring rituals:**
   - `/track-init`: bootstrap with a profile
   - `/resume`
   - `/handoff`
   - `/campaign` (plan, re-scope, close)
   - `/sweep`: the "final sweep" prompt
   - `/status`: "how far through"
9. **Package everything as a Claude Code plugin served from this repo** (as a local marketplace), so every project gets the same version and fixes spread to all of them. Project-specific files (templates, README protocol, CLAUDE.md snippet) are copied in by `/track-init`.

---

### Avoiding overfitting to the existing projects

The author's existing projects are a **test set, not the spec**. The template is designed from invariants, and the existing projects and outside evidence are used to check it.

- **Core is defined by jobs, not files.** Any multi-session agent work, whatever its size or kind, needs:
  - orientation (where are we)
  - intent (goal and definition of done)
  - rationale (why we chose X)
  - loose ends (findings not yet dealt with)
  - continuity (what happened last time)
  - verification (proven vs not)

  Size changes only how finely each job is split.
- **Scale by levels, not variants.**
  - L0: one `STATE.md` (all jobs as sections)
  - L1: split out a plan file and decisions
  - L2: files per item, a generated board, lint
  - L3: parallel agents, custom registers

  A project starts at the lowest level that fits and is promoted when there is a signal (a second concurrent workstream, findings piling up, a second agent). Promotion is a mechanical split.
- **Variation comes from declaration, not baked-in profiles.** The core defines a contract: an *artifact type* = folder + ID prefix + frontmatter with a status from a declared vocabulary. Projects declare their own types (registers, communications, figures, VM scenarios) in config, and the board and lint tooling work over any declared type. Language and project-kind "profiles" are just optional preset parameters: the check command, build-ignore files, and where the docs live.
- **Generality test before v1:** dry-run against projects unlike any existing one:
  - a one-afternoon script
  - a Python web service
  - a paper with no code
  - a team repo where tracking can't be committed
  - work spanning two repos or machines

  The template should degrade gracefully (down to L0), never force ceremony.
- **The template will change.** It is versioned as a plugin, with a migration step, and parts are expected to be deleted as models improve.

## 4. Open design questions (see conversation)

- Scope: core / opt-in modules / out of scope.
- Profiles: r-package, cpp-cmake, python, analysis/paper; placement modes committed / build-ignored / untracked.
- Script language (Python stdlib is the proposal).
- Retrofit existing projects, or new projects only.
- Commit attribution policy (Project A: "no AI trailers").
