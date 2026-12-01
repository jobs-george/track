# Adopt track in an existing project (instructions for an agent)

You have been asked to move this project's existing tracking into the **track** template without losing history or meaning. Existing tracking means ledgers, boards, campaign or roadmap files, ADRs, handoffs, and rules in agent files. Read this whole file before acting. Nothing gets moved until the user has approved a mapping.

`TRACK_HOME` is the root of the track repository: the folder that contains `prompts/`, `track/track.py` and `template/`. Use the path or URL the user gave you; if you can't find it, ask.

**Asking the user.** Where this guide says to get approval, ask and wait. If you are running non-interactively, write the mapping and stop, unless the user's message already approved going ahead.

## 1. Learn the target

Read `<TRACK_HOME>/template/tracking/README.md` (the protocol) and `<TRACK_HOME>/template/tracking/GIT.md`. Every item you create must fit that protocol:
- The item types are campaigns, issues, decisions and handoffs, plus any types declared in `tracking.toml`. Each has a fixed status vocabulary.
- BOARD.md is generated, never written by hand.
- Campaigns hold the current truth, not logs.
- Extra frontmatter fields (e.g. `owner`) are allowed and kept; lint ignores them.

## 2. Inventory (read-only)

List everything that carries project state or agent instructions, with sizes and last-change dates (`git log -1 --format=%cs -- <file>`):
- **Single-file systems:** `LEDGER.md`, `STATE.md`, `CAMPAIGN.md`, `ROADMAP.md`, `DECISIONS*.md`, `BUGFIXES.md`, `TODO.md`.
- **Folder systems:** `docs/tracking/`, `docs/adr/`, `docs/decisions/`, `campaigns/`, `issues/`, `handoffs/`, and per-campaign working folders. Include the old system's own README, templates and BOARD.
- **Agent files:** `CLAUDE.md` (including untracked or nested ones), `AGENTS.md`, `.cursor/rules`, `.github/copilot-instructions.md`. Note any **standing permissions** they grant, such as "commit and push without asking".
- **Git conventions already in place:** `.gitmessage`, `.github/pull_request_template.md`, hooks.
- **Plans outside the repository** (e.g. `~/.claude/plans/`) that the repository refers to.
- **Every ID series in use** (CAMP-NN, ISSUE-NNNN, DEC-NNNN, D7, H-NN, ...) and **every path to the old tracking folder**, wherever they appear: code comments, generated docs such as `man/*.Rd`, reports and rendered HTML (`git grep -n "docs/tracking"`).

As you go, record the drift you find: statuses outside the vocabulary, a board that disagrees with the item files, duplicate IDs, very large files, prose where a status should be.

## 3. Propose a mapping, and get approval

Write the proposal to the folder where this project keeps plans or designs (e.g. `docs/plan/`, `docs/design/`); create `docs/design/` if there is none. Show it to the user. It must contain the following.

**The settings,** as in step 3 of `new-project.md`, plus the **location**. The default is `tracking/` at the repository root. To keep the old path instead, use `init --dir docs/tracking`, which avoids editing every reference to it. Say which, and list the files that reference the old path.

**A mapping table** (`old file or section → new item or location → how`). Common cases:

| Old | New |
|---|---|
| Ledger "status" block | the active campaign's **Progress**, plus `NOTES.md` for loose next actions |
| Work logs (append-only history) in ledgers or campaigns | `tracking/archive/`, unchanged and linked from the campaign. Lint ignores `archive/`. |
| Campaign or roadmap file | `campaigns/CAMP-NN-slug.md`. **Keep the old number** when it was already CAMP-NN. Goal, exit criteria and phases go into the template sections; the log goes to `archive/`. |
| Closed campaign | `## Outcomes and retrospective` gets 1 to 3 lines taken from its final state, or "Migrated; see archive/…" |
| Issue files | `issues/ISSUE-NNNN-slug.md`, keeping the numbers. Statuses are normalised (closed, resolved, fixed → `done`). Prose after a status word goes into `## Log`. |
| ADRs, open-decision lists | `decisions/DEC-NNNN-slug.md`. Old IDs that don't fit the pattern (D7, ADR-3) go into `aliases`. |
| Old handoffs | `archive/handoffs/`, unchanged; the first new handoff summarises where things stand. (Moving them into `handoffs/` means adding a `date:` with time, and the Proven / Not proven sections.) |
| The old board, the old system's README and templates | `archive/`. The board is regenerated. |
| Waiting-on-user or waiting-on-others lists | `waiting_on: user` / `waiting_on: external` on the issues |
| All campaigns closed, follow-on work announced | `NOTES.md` next actions, or a `planned` campaign if the user agrees |
| Other live ID series | a custom type in `tracking.toml`; dead ones go to `archive/` |
| Tracking rules in CLAUDE.md or AGENTS.md | replaced by the track block. Project-specific rules, **including standing permissions**, stay outside the block and take precedence over it. |
| Existing `.gitmessage` or PR template | keep the project's own. Propose adding the Proven / Not proven split to the PR template. |
| Plans outside the repo | copied into the plans folder and linked from their campaign |

Also include:
- **A status normalisation table** (old word → new status).
- **What will not be migrated, and why.**
- **The drift you found.**

Do not continue until the user approves the mapping, with or without changes.

## 4. Migrate on a branch, in three commits

Git follows a rename only while the file stays similar. If you rename and heavily edit in the same commit, git can pair the wrong files and the history is lost. So:

1. **Moves only.**
   - `git switch -c chore/adopt-track`, then run `python <TRACK_HOME>/track/track.py init` with the agreed options.
   - Edit `tracking/tracking.toml`.
   - Move the old files with `git mv` into their new folders (`campaigns/`, `issues/`, `decisions/`, `archive/`), keeping their old file names and making no content changes.
   - Commit: `chore(tracking): move tracking files into the track layout`.
2. **Normalise.**
   - Preview with `tracking/bin/track normalize --dry-run --rename started=opened` (use whatever renames the mapping needs). It renames `NNNN-slug.md` to `ISSUE-NNNN-slug.md`, fills missing `id` fields from the file names, orders fields as in the template, and adds the missing ones. It never changes body text.
   - Run it without `--dry-run`. Use `track set` for statuses, and `track set ID --unset KEY` to drop fields.
   - If numbers clash, use `track renumber OLD NEW --alias`.
   - Files without frontmatter are skipped. Add frontmatter to them by hand first.
   - Commit: `chore(tracking): normalise item files`.
3. **Restructure content.**
   - Move logs to `archive/`, write Progress and Outcomes sections, and fill in `NOTES.md`.
   - Update the agent files.
   - Fix old paths outside `tracking/`. Regenerate generated files (e.g. `devtools::document()`, re-render reports) rather than editing their output by hand.
   - Commit: `docs(tracking): adopt the track template`.

Use the `track` command rather than importing `track.py` into your own scripts.

Delete nothing the mapping didn't approve. When unsure, move it to `archive/`.

## 5. Verify and hand off

- `track sync` reports **no errors**. Warnings that remain must be listed in the handoff with a reason.
- `track status` reads correctly. BOARD.md shows the same open work the old system claimed, apart from the drift you recorded.
- Check history survived: `git log --follow --oneline tracking/campaigns/<one file>` reaches back past the migration.
- Spot-check three migrated items against their originals.
- Write a handoff (`track handoff "adopt-track"`). It must state what was migrated, archived and normalised, what drift was found, and what was **not** checked.
- Commit only if the user asks, following `tracking/GIT.md`, with no AI attribution.
