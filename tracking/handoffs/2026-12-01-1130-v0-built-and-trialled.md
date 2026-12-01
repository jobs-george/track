---
date: 2026-12-01T11:30+00:00
commit: ab541aa1f76493f829b283a259aedf5d4bc3b203
campaign: CAMP-01
branch: feat/track-v0
agent: claude-code@windows
---

# Handoff: 2026-12-01: v0 built and trialled

## Done

- Surveyed the tracking systems across the author's projects folder and the published approaches: `docs/research/2026-12-01-tracking-survey.md`. Wrote the v0 plan, which the user approved: `docs/design/2026-12-01-v0-plan.md`.
- Built `track/track.py` (single file, stdlib, Python 3.11+), the template (`template/`), launchers, git hooks, the entry-point prompts (`prompts/`), START-HERE, README and a CI workflow.
- Built the Claude Code adapter: the plugin and marketplace at the repo root, the `resume` and `handoff` skills, and hooks. Installed it at user scope from the local marketplace.
- User-level settings: `"attribution"` is off in `~/.claude/settings.json`, and `~/.claude/CLAUDE.md` holds the no-attribution rule.
- Ran two fresh-agent trials (new-project and adopt-existing) on scratch repositories and fixed everything they found.

## State

- Branch `feat/track-v0`, 10 commits ahead of `main`. The branch hasn't been merged or pushed, and there is no remote.
- All tests pass, and `track sync` is clean.
- Workbench tracks itself (`tracking/`). Its hooks are active, so commits here are checked.

## Proven

- `python -m unittest discover tests`: 41 tests OK on Windows, Python 3.13, Git for Windows, `core.autocrlf=true`.
- Git hooks in real repositories: these are rejected:
  - an AI trailer
  - a session link
  - a bad subject
  - an ID in the subject
  - a commit on main once there are commits

  A plain mention of Claude in a message passes.
- In headless `claude -p` sessions: SessionStart injected the status block, and the PreToolUse guard blocked a `git commit` carrying a co-author trailer.
- The adopt trial migrated a clone of a real R analysis project (6 campaigns, 22 issues, 4 decisions) to a clean lint, with `git log --follow` history intact.

## Not proven

- Linux, macOS and HPC behaviour: CI has never run (ISSUE-0001, ISSUE-0003).
- A non-Claude agent following the guides (ISSUE-0002).
- `normalize` and the rewritten adopt guide were not rerun end to end after the fixes. Only the unit tests cover them.
- The `PreCompact` hook text has not been seen in a real compaction.

## Next

1. The user reviews the `feat/track-v0` branch, then decides whether to merge it into main and whether to create a GitHub repository. That would unblock ISSUE-0001 and ISSUE-0004.
2. Use the new-project prompt on the next real project, and note any friction as issues here.
3. Consider adopting the largest existing system (Project C in the survey) with `prompts/adopt-existing.md`. It is the largest system: 392 issues and parallel streams.

## Gotchas

- The plugin loads `<TRACK_HOME>` in place. A broken `track/track.py` or `hooks/run.sh` here affects every Claude Code session, so run the tests before saving.
- After editing `track/track.py`, run `python track/track.py init --update-bin` so the vendored copy in `tracking/bin/` matches the source. CI checks this.
- On Windows, `python3` is the Microsoft Store stub; the launchers try `python` first.
- Commits to `main` here are blocked by this repository's own hook. Merge through a branch, or ask the user before using `--no-verify`.

## Touched

Commits since the last handoff or branch point (e8df75afce):

- ab541aa fix: apply findings from a fresh agent adopting a real project
- 25aa828 fix: apply findings from a fresh agent following the new-project guide
- 6ff35bd ci: test on Linux, Windows and macOS with Python 3.11 and 3.13
- a987815 feat(adapter): add the Claude Code plugin and local marketplace
- e214004 docs: add entry-point prompts, START-HERE and README
- d954d08 docs(tracking): track the workbench's own development with track
- 01364a4 fix(track): detect the default branch instead of the current one
- 543807b feat(template): add the files track init copies into a project
- c0ccc8a feat(track): add the track command-line tool and tests

Items: CAMP-01 (P8 active), ISSUE-0001 to ISSUE-0005 opened.
