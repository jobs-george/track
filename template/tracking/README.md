# Tracking

This folder is the project's working memory. It is plain markdown, so any agent or person can pick up the work without an earlier session's chat history. Git holds the history; these files hold the current state, the intent and the reasons.

The `track` command maintains it: `{{tdir}}/bin/track <command>` (sh), or `{{tdir}}\bin\track.cmd <command>` on Windows. Run `track --help` for all commands.

## What lives here

```
{{tdir}}/
├── BOARD.md        generated overview: active campaigns, waiting on you, open issues, latest handoffs
├── NOTES.md        hand-written next actions and notes (the only free-form file)
├── tracking.toml   configuration: item types, statuses, git rules, deliverables
├── GIT.md          commit, branch and PR conventions
├── campaigns/      CAMP-NN-slug.md     a multi-session goal, split into phases
├── issues/         ISSUE-NNNN-slug.md  one problem, task or question each
├── decisions/      DEC-NNNN-slug.md    a choice and why (lightweight ADR)
├── handoffs/       YYYY-MM-DD-HHMM-slug.md  one per session
├── archive/        optional: history carried over from an older system (not checked)
├── templates/      used by `track new` and `track handoff`
├── githooks/       git hooks that enforce GIT.md
└── bin/            the track tool (vendored; update with `track init --update-bin`)
```

The `campaigns/`, `issues/` and `decisions/` folders appear when first used. A small project may only ever have handoffs.

## Concepts

| Item | ID | What it is |
|---|---|---|
| Campaign | `CAMP-NN` | A goal that takes several sessions. It has exit criteria and ordered phases. |
| Phase | `CAMP-NN/Pn` | A step inside a campaign: ideally one branch and one PR. Phases are rows in the campaign's table. |
| Issue | `ISSUE-NNNN` | One bug, task, piece of debt or question. It may belong to a campaign phase. |
| Decision | `DEC-NNNN` | A choice someone might later ask "why?" about. The title states the decision. |
| Handoff | date | What one session did, what is true now, what was and wasn't proven, and what comes next. |

Projects can declare more item types in `tracking.toml` (for example outgoing messages or figures). `track` treats them like issues.

IDs are sequential and never reused. `track new` picks the next number. If two branches create the same number, `track lint` reports it; fix it with `track renumber`.

## Statuses

| Item | Statuses (closed ones in bold) |
|---|---|
| Campaign | planned, active, **done**, **abandoned**, **superseded** |
| Phase | planned, active, blocked, done, abandoned |
| Issue | open, in-progress, blocked, **done**, **wontfix**, **duplicate** |
| Decision | proposed, **accepted**, **rejected**, **superseded** |

Issue `type`: bug, task, debt, question. Issue `severity`: low, medium, high, critical. Set `waiting_on: user` (or `external`) when something can't move without the user or someone outside; it then shows under "Waiting on you". `tracking.toml` can extend these lists.

## Protocol for agents (and people)

**At the start of a session**
1. Run `track status`. It shows the active campaign, what is waiting on the user, and the latest handoff's Next and Not proven sections.
2. Read the active campaign file and any issue you are about to work on.

**During work**
- Every bug, loose end or question you find that you won't fix right now gets an issue: `track new issue "Title" type=bug`. Never leave a finding only in chat, a commit message or a handoff.
- Change statuses with `track set` and `track close`, never by editing tables by hand. Phases: `track set CAMP-01/P2 status=done`.
- Record a choice as a decision when someone might later ask why: `track new decision "Use X for Y"`. Accepted decisions are not edited; replace one with a new decision and `track close DEC-0001 superseded --by DEC-0007`.
- When a plan is approved (for example in an agent's plan mode), copy it into the campaign file. If it is long, put it in a repository doc and link it from the campaign. Plans that live only in a tool's private folder are lost to everyone else.
- Keep the campaign's **Progress** section true: rewrite it as things change. History belongs in handoffs, not in the campaign.
- Record only what you verified. Mark anything else "(unverified)".

**At the end of a session** (if anything changed)
1. `track handoff "short-slug"`, then fill in every section. Be honest in **Proven** and **Not proven**.
2. `track sync` (regenerates BOARD.md and checks everything).
3. Commit tracking changes with the work they describe (see GIT.md).

**Changing course.** If a campaign's goal changes, close it as superseded and start a new one: `track new campaign "New goal"`, then `track close CAMP-01 superseded --by CAMP-02`, and add one dated line to its Progress explaining why. Write a decision only if the reason is a real trade-off.

## Rules

- Keep files short and factual. Link to code as `path/to/file:line`.
- BOARD.md is generated; edit the items instead. Hand-written notes go in NOTES.md.
- Campaign files stay under about 300 lines and handoffs under 150; `track lint` warns beyond that.
- Closed items stay in place with their final status.
- Internal IDs (CAMP-NN, ISSUE-NNNN, ...) mean nothing to outside readers. Keep them out of deliverables (reports, papers, READMEs); `track lint` checks the files listed under `deliverables` in tracking.toml.
- Run `track lint` whenever in doubt. The git hooks run it on commits that touch this folder.
