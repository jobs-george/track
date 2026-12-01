# Start here

There are two ways in. Either way, you give your agent one prompt and it follows the instructions in `prompts/`. They work with any coding agent that can read files and run commands: Claude Code, Codex, Copilot, Cursor, Gemini and others.

First, get a copy (you need Python 3.11+ and git):

```
git clone https://github.com/jobs-george/track ~/src/track
```

In the prompts below, replace `<TRACK_HOME>` with where you cloned it, for example `~/src/track` or `C:\Users\you\src\track`. Pull now and then to get fixes. Each project keeps its own copy of the tool; refresh it with `python <TRACK_HOME>/track/track.py init --update-bin`.

## A new project

Open the agent in the project's folder and paste:

> Set up work tracking in this repository by following `<TRACK_HOME>/prompts/new-project.md`. The goal of the project is: *…one or two sentences…*

The agent checks Python and git, looks at the project, proposes a setup (it will ask before doing anything), runs `track init`, drafts the first campaign from your goal, and writes the first handoff.

## An existing project with its own tracking

Open the agent in that project's folder and paste:

> Reorganise this project's tracking into the track template by following `<TRACK_HOME>/prompts/adopt-existing.md`.

The agent inventories the existing ledgers, boards, ADRs and agent files, and writes a mapping (old → new) for you to approve. Only after you approve does it migrate on a branch, keeping git history and old IDs. Nothing is deleted without your approval.

## Every session after that

- **Start:** the agent runs `track status`. With the Claude Code plugin this happens automatically.
- **End:** ask for a handoff (*"write a handoff"*, or `/track:handoff` in Claude Code). The agent writes what it did, what it proved, what it didn't prove, and what comes next.

Some prompts that work well mid-project:
- *"Where are we, and how far through the campaign?"*
- *"Plan the next campaign: …"*
- *"Do a final sweep: check the tracking files against the code and git history, and fix any drift."*
- *"Continue through the open items in the campaign until you need my input."*

## Claude Code users

Install the plugin once, so every project gets the status at session start, the `resume` and `handoff` skills, and the guard against AI attribution in commits and PRs:

```
claude plugin marketplace add jobs-george/track
claude plugin install track@track
```

To use your local clone instead, so that your own edits apply at the next session, add the marketplace with `claude plugin marketplace add <TRACK_HOME>`.
