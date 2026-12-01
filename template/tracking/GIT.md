# Git conventions

These rules apply to people and agents alike. Rules marked ★ are enforced by the git hooks in `{{tdir}}/githooks/`. Project-specific settings are in the `[git]` section of `{{tdir}}/tracking.toml`.

## ★ No AI attribution

Commit messages, PR titles and PR bodies carry no AI attribution. That means:
- no `Co-authored-by` trailers naming an AI tool;
- no "Generated with …" footers;
- no robot emoji;
- no agent session links.

Turn off your tool's attribution setting too. In Claude Code, set `"attribution": false` in `~/.claude/settings.json`.

## Commits

- ★ The subject has the form `type(scope): summary`. It is imperative, at most 72 characters, and has no full stop. This applies when `[git] subject = "conventional"`.
- **Types:** `feat fix docs test refactor perf build ci chore`, plus any `extra_types` in tracking.toml.
- **Scope** is optional and names the area changed. Use `tracking` for commits that only touch this folder.
- ★ Tracking IDs never go in the subject. Put them in a trailer: `Refs: ISSUE-0004, CAMP-01/P2`. Outside readers can't resolve IDs, and a subject should make sense on its own.
- The body says why the change was needed and what it does, wrapped at 72 characters.
- Make one logical change per commit. Commit generated files with the change that produced them.
- Commit tracking updates together with the work they describe.
- A commit message template is set up for you: `git config commit.template {{tdir}}/gitmessage.txt`.

Example:

```
fix(import): handle empty sheets in the sales workbook

The importer assumed every sheet had a header row and crashed on the
two empty 2019 sheets. Empty sheets are now skipped with a warning.

Refs: ISSUE-0012
```

## Branches

- ★ Don't commit directly to the default branch. This applies when `protect_default = true`; the very first commit is allowed.
- Name branches `<type>/<short-kebab-slug>`, for example `feat/price-model` or `fix/empty-sheets`.
- Aim for one campaign phase per branch and one branch per PR.

## Pull requests

- The title uses the same format as a commit subject.
- Fill in every section of the template, writing "n/a" rather than deleting a section.
- Under Verification, keep what you **proved** (commands run, results) separate from what you did **not** prove.
- Run the project check (`check` in tracking.toml) before opening.
- Squash-merge single-purpose branches unless the project says otherwise, and delete the branch after merging.

## Agents

- Commit, push or open PRs only when the user asks, or when the project's agent instructions give standing permission.
- Never bypass the hooks (`--no-verify`) unless the user asks for it.
- If a hook rejects a commit, fix the message or the problem it reports. Don't work around it.

## Local mode

When `mode = "local"` (tracking kept out of git in a repository you don't own), the subject format is not enforced. Tracking IDs must not appear anywhere in commit or PR text, because nobody else can resolve them.
