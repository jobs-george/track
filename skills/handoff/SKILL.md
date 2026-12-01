---
name: handoff
description: Write the end-of-session handoff in a project that uses track (it has a tracking/ folder), so the next session can resume cold. Use when the user says to wrap up, write a handoff, update the tracking, or before ending, pausing or compacting a long session.
---

# Write a handoff

1. **Record findings first.**
   - Every bug, loose end or question that is still open gets an issue: `tracking/bin/track new issue "<title>" type=bug`.
   - Bring statuses up to date with `track set` and `track close`, including phases: `track set CAMP-NN/Pn status=done`.
   - Rewrite the active campaign's **Progress** section so it is true now.
2. **Create the handoff:** `tracking/bin/track handoff "<short-slug>"`. Add `--agent claude-code@<machine>` when work moves between machines. The `Touched` section comes pre-filled from git.
3. **Fill in every section** and delete the `<...>` placeholder lines:
   - **Done:** what changed, concretely.
   - **State:** branch, uncommitted work, what passes or fails now.
   - **Proven:** what you verified, with the command and result.
   - **Not proven:** what you did not or could not verify. Be honest; this is what the next session most needs.
   - **Next:** a numbered list. Item 1 is a concrete first action.
   - **Gotchas:** traps, surprises, environment quirks.
   - **Touched:** complete the git summary with the items (IDs) and key files.
4. **Check:** run `tracking/bin/track sync` until it reports clean.
5. **Commit only if the user asks.** Use the form `docs(tracking): handoff <slug>`, put IDs in a `Refs:` trailer, and add no AI attribution.
6. **Reply** with the handoff path and its Next list.
