---
name: resume
description: Get oriented at the start of a session, or after a break, in a project that uses track (it has a tracking/ folder). Use for "where are we?", "how far through the campaign are we?", "what's next?", or before continuing work.
---

# Resume work in a track project

1. Run `tracking/bin/track status` (from cmd or PowerShell: `tracking\bin\track.cmd status`).
   - If there is no `tracking/` folder, say so. Offer to set it up by following `${CLAUDE_PLUGIN_ROOT}/prompts/new-project.md`, or, if the project has its own older tracking system, `${CLAUDE_PLUGIN_ROOT}/prompts/adopt-existing.md`.
2. Read the active campaign file and the latest handoff in full.
3. Check the record against reality: `git status`, `git branch --show-current`, `git log --oneline -10`. Note any mismatch, for example a handoff that mentions uncommitted work when the tree is clean, or commits newer than the last handoff.
4. Answer briefly:
   - where things stand: the phase out of the total, and which exit criteria are met;
   - what is waiting on the user;
   - what is **not proven**;
   - the one next step you propose.
   Don't start the work until the user says so.
