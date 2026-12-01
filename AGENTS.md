# Agent instructions

<!-- track:start -->
## Work tracking

This project keeps its working memory in `tracking/`: plain markdown, so any agent or person can resume without chat history. The protocol is in `tracking/README.md`, and the git rules are in `tracking/GIT.md`. Run the tool as `tracking/bin/track <command>` (sh) or `tracking\bin\track.cmd <command>` (Windows).

**Start of a session:** run `track status`. Then read the active campaign file and any issue you are about to work on.

**During work:**
- Every bug, loose end or question you find but won't fix now becomes an issue: `track new issue "<title>" type=bug`. Never leave a finding only in chat or a commit message.
- Change statuses only with `track set` / `track close`. `BOARD.md` is generated; never edit it by hand.
- Record a choice someone might later question: `track new decision "<the decision>"`.
- When a plan is approved (e.g. in plan mode), copy it into the campaign file, or into a repository doc linked from it.
- Mark anything you did not verify "(unverified)".

**End of a session** (if anything changed): run `track handoff "<slug>"` and fill in every section, honestly separating Proven from Not proven. Then run `track sync`.

**Git:**
- No AI attribution in commits or PRs (no AI co-author trailers, "Generated with" footers or session links).
- Commit subjects use the form `type(scope): summary`. Tracking IDs go in a `Refs:` trailer, never in the subject.
- Commit or push only when asked, unless this project's instructions outside this block give standing permission.
<!-- track:end -->
