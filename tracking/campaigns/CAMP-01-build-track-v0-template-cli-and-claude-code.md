---
id: CAMP-01
title: "Build track v0: template, CLI and Claude Code adapter"
status: active
opened: 2026-12-01
closed:
superseded_by:
---

# CAMP-01: Build track v0: template, CLI and Claude Code adapter

## Goal

Replace the ad-hoc, per-project agent tracking systems with one reusable template. It should be general, so it doesn't fit only the existing projects. It should work with any agent, so the repository can be made public. It should enforce what matters mechanically. The design and evidence are in `docs/design/2026-12-01-v0-plan.md` (the approved plan, copied from plan mode) and `docs/research/2026-12-01-tracking-survey.md`.

## Exit criteria

- [ ] `track` covers init, new, set, close, handoff, status, board, lint, sync, renumber, commit-check, pr-check and guard, with unit tests.
- [ ] Each of the six observed pain points has a named acceptance test: BOARD drift, status drift, giant files, parallel IDs, leakage, unenforced conventions.
- [ ] Generality dry-runs pass: handoffs-only, issues disabled, paper with no code, local mode, two repositories.
- [ ] Two entry-point prompts (new project, adopt existing) exist, and each has been followed by a fresh agent.
- [ ] The Claude Code plugin installs from the local marketplace and injects `track status` at session start.
- [ ] The project check passes: `python -m unittest discover tests`.

## Out of scope

- Migrating existing projects. The adopt prompt covers that later, project by project.
- Upgrading a project between template versions, beyond `init --update-bin`.
- Campaign and sweep skills; draft IDs; more presets than r-package.

## Phases

Change a phase with `track set CAMP-01/P1 status=active`. Phase statuses: planned, active, blocked, done, abandoned.

| Phase | Title | Status | Branch / PR |
|---|---|---|---|
| P1 | Scaffold and research survey | done | main |
| P2 | track core: items, board, lint, status, renumber | done | feat/track-v0 |
| P3 | init, template files, launchers; dogfood | done | feat/track-v0 |
| P4 | Git module: commit-check, pr-check, hooks, local mode, r-package preset | done | feat/track-v0 |
| P5 | Handoff with git prefill | done | feat/track-v0 |
| P6 | Entry-point prompts, START-HERE, README | done | feat/track-v0 |
| P7 | Claude Code adapter: plugin, skills, hooks | done | feat/track-v0 |
| P8 | CI workflow, fresh-agent tests, final handoff | active | feat/track-v0 |

## Progress

- P1 to P7 are done; P8 is active. 41 unit and acceptance tests pass on Windows (Python 3.13, Git for Windows). Every one of the six pain points has a named test.
- The Claude Code plugin is installed from the local marketplace. Proven in headless sessions: SessionStart injects `track status`, and the PreToolUse guard blocks a commit carrying an AI co-author trailer.
- Fresh Claude agents followed both guides. new-project: a scratch Python repository. adopt-existing: a clone of a real R analysis project, with 6 campaigns, 22 issues and 4 decisions migrated, lint clean and history kept. Their findings are fixed, including a data-loss bug in `track set`.
- Not proven: CI on Linux/macOS (ISSUE-0001), a non-Claude agent (ISSUE-0002), and the HPC (ISSUE-0003). All three wait on the user.

## Surprises and discoveries

- 2026-12-01: Dogfooding caught init recording the current feature branch as the default branch. Detection now prefers origin/HEAD, then main/master.
- 2026-12-01: Migrating with renames plus heavy edits in one commit made git pair the wrong files. The adopt guide now uses three commits: moves, normalise, restructure.
- 2026-12-01: The phase table's Issues column duplicated each issue's own campaign field and drifted, so it was removed.
- 2026-12-01: Approved plans can be long (this one is about 200 lines). Copying them into the campaign would break its 300-line cap. The protocol now allows a repository design doc linked from the campaign instead.
- 2026-12-01: Slugs were cut mid-word at 50 characters; they now cut at a word boundary.

## Outcomes and retrospective

<Write this when the campaign closes: what was achieved against the exit criteria, and what to do differently.>
