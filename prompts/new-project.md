# Set up track in a new project (instructions for an agent)

You have been asked to set up work tracking in this repository with **track**. track keeps the project's working memory as plain markdown in a `tracking/` folder, so you or any later agent can resume without chat history. Read this whole file before acting.

`TRACK_HOME` is the root of the track repository: the folder that contains `prompts/`, `track/track.py` and `template/`. Use the path or URL the user gave you. If you can't find it, ask; don't guess.

**Asking the user.** Where this guide says to get the user's OK, ask and wait.
- If you are running non-interactively, continue with the defaults only if the user's message already told you to. Then list every choice you made in your final report.
- Otherwise, stop after the proposal.

## 1. Check the basics

- **Python 3.11 or newer.** Try `python --version`, then `python3 --version`, then `py -3 --version` on Windows. On Windows, `python3` is often a placeholder that only opens the Microsoft Store. If none of them is 3.11 or newer, tell the user and stop.
- **Git.** Is this a git repository (`git status`)? Note the current branch and whether there are commits.
- **Ownership.** Is this the user's own repository, or a shared or team repository where tracking files must not be committed? Look at the remote and the contributors, and ask if unsure. This decides the mode.

## 2. Inspect the project (read-only)

Find out, briefly:
- **What kind of project it is** (package, application, analysis, paper, infrastructure, ...) and its languages.
- **The command that proves the work is sound** (tests, build, `R CMD check`, a render). This becomes `check`. Run it once now. If it can't run (for example, the test runner is missing), record that as Not proven in the first handoff and as an issue. Don't drop it.
- **Existing agent instruction files** (`AGENTS.md`, `CLAUDE.md`, `.cursor/`, `.github/copilot-instructions.md`) and **any existing tracking** (ledgers, roadmaps, ADRs). **If there is existing tracking, stop and use `adopt-existing.md` instead.**
- **Documentation generators that own a folder** (pkgdown, mkdocs, Sphinx), so `tracking/` doesn't clash with them.
- **Deliverables that outside readers see** (reports, papers, README). Internal IDs must stay out of them.
- **Whether issues live in an external tracker** (GitHub Issues, Jira).

## 3. Propose a setup, and get the user's OK

Show the user a short table, then wait for their OK.

| Setting | Options | Default |
|---|---|---|
| mode | `committed` (tracking lives in git) or `local` (kept out of git, for repos you don't own) | committed |
| preset | `r-package` if there is a `DESCRIPTION` file; otherwise none | none |
| `[git] check` | the command from step 2 | empty |
| `[git] extra_types` | extra commit types the project needs (e.g. `data`, `model`) | none |
| `[git] prs` and `protect_default` | `true` if work reaches the default branch through branches and PRs; `false` for solo projects that commit straight to it | true |
| `[project] deliverables` | glob patterns for files outside readers see (include `README.md` if it is written for outsiders) | none |
| issues | built in, or `enabled = false` when an external tracker is used | built in |
| extra item types | only if clearly needed now (e.g. outgoing messages); they can be added later | none |
| Claude Code pointer | `CLAUDE.md` containing `@AGENTS.md`, so that Claude Code reads AGENTS.md (`--no-claude` to skip). Other agents read `AGENTS.md` directly. | on |

Prefer the defaults. Configuration that nobody needs yet is clutter.

## 4. Initialise

From the repository root:

```
python <TRACK_HOME>/track/track.py init [--mode local] [--preset r-package] [--no-claude]
```

`init` prints everything it does:
- creates `tracking/`;
- adds a block to `AGENTS.md` between `<!-- track:start -->` and `<!-- track:end -->` (keep project-specific instructions outside that block);
- adds `.gitattributes` lines for `tracking/`;
- creates `.github/pull_request_template.md` if it is missing;
- sets the git `commit.template`;
- installs git hooks via `core.hooksPath`.

Then edit `tracking/tracking.toml` to set the agreed `check`, `extra_types`, `deliverables`, `prs` / `protect_default` and any type settings.

From here on, use the project's own copy of the tool:
- `tracking/bin/track <command>` from any POSIX shell, including Git Bash and WSL;
- `tracking\bin\track.cmd <command>` from cmd or PowerShell.

## 5. Plan the first piece of work (if the user gave a goal)

- **For work that spans sessions,** run `track new campaign "<goal as a short title>"`. Fill in Goal, Exit criteria (observable and checkable), Out of scope, and 3 to 7 Phases, each ideally one branch and one PR. Show the user the campaign, together with the step 3 proposal if you can, then run `track set CAMP-01 status=active`.
- **Copy any approved plan** (from plan mode or similar) into the campaign, or into a doc under `docs/` linked from it.
- **For a small, single-session job,** skip the campaign; handoffs alone are fine.
- **Don't invent issues or decisions** to fill the folders.
- **Replace the `<...>` placeholder lines** in the sections you fill in. The Outcomes section stays a placeholder until the campaign closes.
- **To link an issue to a phase,** set the issue's own field (`track set ISSUE-0001 campaign=CAMP-01/P2`). Don't edit the phase table for that; BOARD.md lists issues by phase.

## 6. Verify

- `track sync` reports `track lint: clean`.
- `track status` shows the campaign (if any) and no warnings about hooks.

## 7. Hand off

Write the first handoff before any commit, so it is committed together with the setup: `track handoff "set-up-tracking"`. Set `--agent` (or the `TRACK_AGENT` environment variable) to say who you are and where, e.g. `codex@laptop`. Fill in every section and delete the placeholder lines. Then run `track sync` until it is clean.

## 8. Commit only if asked

If the user asks you to commit:
- **Branch first if needed.** If the repository already has commits and `protect_default` is true, create a branch: `git switch -c chore/set-up-tracking`. The hook blocks commits on the default branch; only the very first commit of a new repository is allowed there.
- **Stage the files** with `git add -A`. On Windows, git doesn't record the executable bit, so after staging also run:
  `git add --chmod=+x tracking/githooks/commit-msg tracking/githooks/pre-commit tracking/bin/track`
- **Commit** with a message like `chore: set up work tracking`, putting tracking IDs in a `Refs:` trailer. No AI attribution, ever.
- **If a hook rejects the commit,** fix what it reports. Never use `--no-verify` unless the user explicitly asks.

## 9. Report

Tell the user, in a few lines:
- what was created, and the agreed settings;
- whether the check command ran;
- how to resume. Every agent starts a session with `track status`, as the `AGENTS.md` block says; the Claude Code plugin runs it automatically.
