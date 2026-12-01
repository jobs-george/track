# track

**Plain-file working memory for projects run with AI coding agents.**

Agents forget everything between sessions. The usual fix is to have them keep notes: ledgers, plans, handoff documents. Done ad hoc, every project grows its own system, and each one rots in the same ways:
- the status board drifts from the items it summarises;
- status words multiply;
- one plan file grows to thousands of lines;
- parallel agents collide on IDs;
- internal IDs leak into reports;
- written conventions are ignored.

track is one small, general version of that system, with the boring parts enforced by a tool instead of by good intentions.

- **Plain markdown in your repo.** A `tracking/` folder of campaigns, issues, decisions and handoffs. Each file has a few frontmatter fields. Readable on GitHub, diffable, reviewable.
- **A generated board.** `BOARD.md` is rebuilt from the items, so it can't drift.
- **A checker.** `track lint` catches unknown statuses, broken references, duplicate IDs from parallel branches, oversized files, and internal IDs in your deliverables.
- **Handoffs grounded in git.** `track handoff` pre-fills what changed since the last one, and asks you to say what was *proven* and what was *not*.
- **Git conventions as hooks.** Conventional commit subjects, tracking IDs in a `Refs:` trailer, no direct commits to the default branch, and no AI attribution in commits or PRs.
- **Agent-agnostic.** Any agent that reads `AGENTS.md` and can run a command can use it. Claude Code gets an optional plugin as a convenience layer.

Read [START-HERE.md](START-HERE.md) to set up a new project or migrate an existing one.

```
git clone https://github.com/jobs-george/track
```

Claude Code users can also install the plugin: `claude plugin marketplace add jobs-george/track`, then `claude plugin install track@track`.

## How it fits together

| Layer | What | Where |
|---|---|---|
| Template | Files copied into a project by `track init`: protocol, git conventions, item templates, hooks, the `AGENTS.md` block | [`template/`](template/) |
| Tool | `track`: one Python file, standard library only, Python 3.11+. It is vendored into each project as `tracking/bin/track.py`, so projects never depend on this repository at run time | [`track/`](track/) |
| Adapters | Claude Code plugin: session-start status, `resume` and `handoff` skills, and a guard against attribution in commits and PRs. Adapters only call `track`; without them you lose convenience, not function | [`skills/`](skills/), [`hooks/`](hooks/), [`.claude-plugin/`](.claude-plugin/) |
| Entry points | Instructions an agent follows to set up a new project or adopt an existing one | [`prompts/`](prompts/) |

## Concepts

| Item | ID | Purpose |
|---|---|---|
| Campaign | `CAMP-NN` | A goal spanning several sessions: exit criteria, phases (`CAMP-NN/Pn`), and a Progress section that is always true now |
| Issue | `ISSUE-NNNN` | One bug, task, debt or question. Every finding becomes one, so nothing lives only in chat |
| Decision | `DEC-NNNN` | A choice and its reasons. Accepted decisions are superseded, never edited |
| Handoff | date | One per session: done, state, proven, not proven, next, gotchas |

A small project can live on handoffs alone. The folders appear on first use. Projects can switch types off (e.g. issues in GitHub) or declare their own (e.g. outgoing messages), and the board and checker handle them.

## Commands

Run as `tracking/bin/track` (sh) or `tracking\bin\track.cmd` (Windows) inside a project:

| Command | Does |
|---|---|
| `status` | Orientation for a new session: active campaign, waiting on you, latest handoff's next steps, warnings |
| `new <type> "<title>" [k=v ...]` | Create an item with the next free ID |
| `set <ID> k=v ...` / `set CAMP-01/P2 status=done` | Edit fields or a phase row safely |
| `close <ID> [status] [--by ID]` | Close an item and stamp the date |
| `handoff "<slug>"` | Write the end-of-session handoff, pre-filled from git |
| `sync` | Regenerate the board, then lint |
| `lint [--strict]` | Check everything |
| `renumber OLD NEW [--file F] [--alias]` | Resolve duplicate IDs, or renumber during adoption |
| `normalize [--dry-run] [--rename old=new] [--drop key]` | Bring legacy item files into the template's shape (file names, field order); used when adopting an older system |
| `init [--mode local] [--preset r-package] [--hooks-only] [--update-bin]` | Set up, repair hooks, or refresh the vendored tool (run from this repository) |
| `commit-check`, `pr-check`, `precommit`, `guard` | Used by git hooks, CI and agent hooks |

## Design notes

- **General first.** The core covers six jobs any multi-session project has: orientation, intent, rationale, loose ends, continuity and verification. Size and project kind change only how much of it you use. The one preset (`r-package`) only adds build-ignore lines and a check command.
- **Enforce, don't exhort.** Rules that matter are checked by hooks and `lint`. Prose instructions alone were ignored in practice.
- **Small always-loaded context.** The `AGENTS.md` block is about 25 lines, and `track status` stays under 8,000 characters. The details live in files that are read when needed.
- The evidence behind these choices, a survey of real projects and of published approaches, is in [`docs/research/`](docs/research/). The v0 plan is in [`docs/design/`](docs/design/).

## Development

```
python -m unittest discover tests
```

This repository tracks its own development with track (see [`tracking/`](tracking/)). After changing `track/track.py`, refresh the vendored copy with `python track/track.py init --update-bin`.

Licence: MIT. Status: v0, in use by its author. The command and file formats may still change; `tracking.toml` carries a schema number, and track refuses to run against a newer schema.
