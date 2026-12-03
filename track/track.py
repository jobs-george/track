#!/usr/bin/env python3
"""track: plain-file work tracking for people and AI agents.

Campaigns, issues, decisions and handoffs live as markdown files with a small
frontmatter block in a `tracking/` folder. `track` creates them, keeps the
generated BOARD in sync, checks consistency, and enforces git conventions.

Single file, standard library only, Python >= 3.11. Run `track --help`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info < (3, 11):  # pragma: no cover
    sys.exit("track needs Python 3.11 or newer (found %d.%d)." % sys.version_info[:2])

import tomllib  # noqa: E402

VERSION = "0.1.0"
SCHEMA = 1
DEFAULT_DIR = "tracking"
STATUS_CAP = 8000

CORE_COMMIT_TYPES = ["feat", "fix", "docs", "test", "refactor", "perf", "build", "ci", "chore"]
HANDOFF_SECTIONS = ["Done", "State", "Proven", "Not proven", "Next"]
WAITING_VALUES = ["user", "external"]

# Matched case-insensitively anywhere in commit messages, PR text and guarded
# shell commands. They target attribution trailers and markers, not mentions.
BUILTIN_ATTRIBUTION = [
    r"co-authored-by:[^\n]*(claude|anthropic|openai|chatgpt|codex|copilot|gemini|cursor|devin|aider|windsurf)",
    r"co-authored-by:[^\n]*noreply@anthropic\.com",
    r"generated (with|by) \[?(claude|chatgpt|openai|copilot|codex|gemini|cursor|devin|aider|an? ai\b)",
    r"claude-session:",
    r"claude\.ai/code/session_",
    "\U0001F916",  # robot face
]

CORE_TYPES = {
    "campaign": dict(
        dir="campaigns", prefix="CAMP", digits=2,
        statuses=["planned", "active", "done", "abandoned", "superseded"],
        closed=["done", "abandoned", "superseded"],
        required=["id", "title", "status", "opened"],
        stamp_closed=True, max_lines=300,
        phase_statuses=["planned", "active", "blocked", "done", "abandoned"],
    ),
    "issue": dict(
        dir="issues", prefix="ISSUE", digits=4,
        statuses=["open", "in-progress", "blocked", "done", "wontfix", "duplicate"],
        closed=["done", "wontfix", "duplicate"],
        required=["id", "title", "type", "status", "opened"],
        kinds=["bug", "task", "debt", "question"],
        severities=["low", "medium", "high", "critical"],
        stamp_closed=True, max_lines=200,
    ),
    "decision": dict(
        dir="decisions", prefix="DEC", digits=4,
        statuses=["proposed", "accepted", "rejected", "superseded"],
        closed=["accepted", "rejected", "superseded"],
        required=["id", "title", "status", "date"],
        stamp_closed=False, max_lines=200,
    ),
}

PRESETS = {
    "r-package": dict(
        check='Rscript -e "devtools::check()"',
        extra_types=["data"],
        buildignore=[r"^tracking$", r"^AGENTS\.md$", r"^CLAUDE\.md$", r"^CLAUDE\.local\.md$", r"^\.github$"],
        checklist=(
            "## R package checks\n\n"
            "- [ ] `devtools::document()` run; `man/` and `NAMESPACE` committed with the change\n"
            "- [ ] `devtools::check()` clean (paste notes or warnings under Verification)\n"
            "- [ ] Regenerated data (`data/*.rda`) listed with the reason, or none\n\n"
        ),
    ),
}


class TrackError(Exception):
    """A user-facing error: printed without a traceback."""


class FMError(Exception):
    """Frontmatter could not be parsed."""


# --------------------------------------------------------------------------
# Time (TRACK_NOW pins "now" for tests: ISO datetime with offset)
# --------------------------------------------------------------------------

def now() -> dt.datetime:
    pinned = os.environ.get("TRACK_NOW")
    if pinned:
        return dt.datetime.fromisoformat(pinned)
    return dt.datetime.now().astimezone()


def today() -> str:
    return now().date().isoformat()


def parse_when(value: str) -> dt.datetime | None:
    """Parse a date or datetime; naive values are treated as UTC."""
    if not value:
        return None
    try:
        when = dt.datetime.fromisoformat(value)
    except ValueError:
        try:
            when = dt.datetime.combine(dt.date.fromisoformat(value), dt.time())
        except ValueError:
            return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=dt.timezone.utc)
    return when


# --------------------------------------------------------------------------
# Frontmatter: a YAML subset. `key: value`, split on the first ": ".
# Values may be double-quoted (JSON rules) or a list `[a, "b, c"]`.
# --------------------------------------------------------------------------

FM_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def _split_list(inner: str) -> list[str]:
    parts, buf, quoted, escaped = [], [], False, False
    for ch in inner:
        if quoted:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if quoted:
        raise FMError("unterminated quote in list")
    parts.append("".join(buf))
    return parts


def parse_value(raw: str):
    raw = raw.strip()
    if raw == "":
        return ""
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            raise FMError(f"bad quoted value: {raw}") from None
        if not isinstance(value, str):
            raise FMError(f"bad quoted value: {raw}")
        return value
    if raw.startswith("["):
        if not raw.endswith("]"):
            raise FMError(f"list must end with ]: {raw}")
        inner = raw[1:-1].strip()
        if not inner:
            return []
        out = []
        for part in _split_list(inner):
            item = parse_value(part)
            if isinstance(item, list):
                raise FMError("nested lists are not supported")
            if item != "":
                out.append(item)
        return out
    return raw


def format_scalar(value, in_list: bool = False) -> str:
    text = str(value)
    if text == "":
        return '""' if in_list else ""
    risky = (
        text != text.strip()
        or text[0] in "\"'[]{}#&*!|>%@`"
        or ": " in text
        or " #" in text
        or text.endswith(":")
        or "\n" in text
        or (in_list and any(c in text for c in ",[]"))
    )
    return json.dumps(text, ensure_ascii=False) if risky else text


def format_value(value) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(format_scalar(v, in_list=True) for v in value) + "]"
    return format_scalar(value)


def split_doc(text: str) -> tuple[dict, str]:
    """Split a document into (frontmatter dict, body). Raises FMError."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise FMError("missing frontmatter: the first line must be ---")
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        raise FMError("frontmatter is not closed with ---")
    fm: dict = {}
    for lineno, line in enumerate(lines[1:end], start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ": " in stripped:
            key, raw = stripped.split(": ", 1)
        elif stripped.endswith(":"):
            key, raw = stripped[:-1], ""
        else:
            raise FMError(f"line {lineno}: expected 'key: value'")
        key = key.strip()
        if not FM_KEY.match(key):
            raise FMError(f"line {lineno}: bad key {key!r}")
        if key in fm:
            raise FMError(f"line {lineno}: duplicate key {key!r}")
        fm[key] = parse_value(raw)
    return fm, "\n".join(lines[end + 1:])


def render_doc(fm: dict, body: str) -> str:
    lines = []
    for key, value in fm.items():
        formatted = format_value(value)
        lines.append(f"{key}: {formatted}" if formatted != "" else f"{key}:")
    return "---\n" + "\n".join(lines) + "\n---\n" + body


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def write_text(path: Path, text: str, crlf: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\r\n" if crlf else "\n")


# --------------------------------------------------------------------------
# Configuration and item types
# --------------------------------------------------------------------------

@dataclass
class TypeDef:
    name: str
    dir: str
    prefix: str
    digits: int = 4
    statuses: list = field(default_factory=lambda: ["open", "done"])
    closed: list = field(default_factory=lambda: ["done"])
    required: list = field(default_factory=lambda: ["id", "title", "status", "opened"])
    kinds: list = field(default_factory=list)
    severities: list = field(default_factory=list)
    phase_statuses: list = field(default_factory=list)
    stamp_closed: bool = True
    max_lines: int = 200
    enabled: bool = True

    def format_id(self, num: int) -> str:
        return f"{self.prefix}-{num:0{self.digits}d}"


DEFAULT_GIT = dict(
    subject="conventional", default_branch="main", protect_default=True, prs=True,
    check="", extra_types=[], attribution_patterns=[],
)


@dataclass
class Config:
    schema: int
    mode: str
    name: str
    deliverables: list
    git: dict
    external_refs: list  # regular expressions: IDs that belong to another project (not checked)
    types: dict  # name -> TypeDef (enabled and disabled)

    @property
    def enabled_types(self) -> list[TypeDef]:
        return [t for t in self.types.values() if t.enabled]


def build_types(raw_types: dict) -> dict:
    types = {}
    names = list(CORE_TYPES) + [n for n in raw_types if n not in CORE_TYPES]
    for name in names:
        spec = dict(CORE_TYPES.get(name, {}))
        override = raw_types.get(name, {})
        if not isinstance(override, dict):
            raise TrackError(f"tracking.toml: [types.{name}] must be a table")
        spec.update(override)
        if name not in CORE_TYPES:
            missing = [k for k in ("dir", "prefix") if k not in spec]
            if missing:
                raise TrackError(f"tracking.toml: [types.{name}] needs {', '.join(missing)}")
        known = set(TypeDef.__dataclass_fields__) - {"name"}
        unknown = set(spec) - known
        if unknown:
            raise TrackError(f"tracking.toml: [types.{name}] has unknown keys: {', '.join(sorted(unknown))}")
        tdef = TypeDef(name=name, **spec)
        if not re.fullmatch(r"[A-Z][A-Z0-9]*", tdef.prefix):
            raise TrackError(f"tracking.toml: prefix {tdef.prefix!r} must be upper-case letters/digits")
        bad = set(tdef.closed) - set(tdef.statuses)
        if bad:
            raise TrackError(f"tracking.toml: [types.{name}] closed statuses not in statuses: {', '.join(sorted(bad))}")
        types[name] = tdef
    prefixes = [t.prefix for t in types.values() if t.enabled]
    dupes = {p for p in prefixes if prefixes.count(p) > 1}
    if dupes:
        raise TrackError(f"tracking.toml: prefix used by more than one type: {', '.join(sorted(dupes))}")
    return types


def load_config(tdir: Path) -> Config:
    path = tdir / "tracking.toml"
    try:
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)
    except FileNotFoundError:
        raise TrackError(f"{path} not found; run `track init` first") from None
    except tomllib.TOMLDecodeError as exc:
        raise TrackError(f"{path}: {exc}") from None
    schema = raw.get("schema", 1)
    if not isinstance(schema, int) or schema > SCHEMA:
        raise TrackError(
            f"{path} uses schema {schema}, but this track.py (v{VERSION}) only knows schema {SCHEMA}. "
            "Update the vendored copy: run `track.py init --update-bin` from a newer track."
        )
    mode = raw.get("mode", "committed")
    if mode not in ("committed", "local"):
        raise TrackError(f"{path}: mode must be \"committed\" or \"local\"")
    project = raw.get("project", {})
    git = dict(DEFAULT_GIT)
    git.update(raw.get("git", {}))
    if git["subject"] not in ("conventional", "off"):
        raise TrackError(f"{path}: [git] subject must be \"conventional\" or \"off\"")
    return Config(
        schema=schema, mode=mode, name=project.get("name", ""),
        deliverables=list(project.get("deliverables", [])), git=git,
        external_refs=list(project.get("external_refs", [])),
        types=build_types(raw.get("types", {})),
    )


# --------------------------------------------------------------------------
# Project model
# --------------------------------------------------------------------------

@dataclass
class Item:
    tdef: TypeDef
    path: Path
    id: str = ""
    num: int = -1
    fm: dict = field(default_factory=dict)
    body: str = ""
    error: str = ""

    @property
    def status(self) -> str:
        return str(self.fm.get("status", ""))

    @property
    def title(self) -> str:
        return str(self.fm.get("title", ""))

    @property
    def is_open(self) -> bool:
        return self.status not in self.tdef.closed

    def aliases(self) -> list:
        value = self.fm.get("aliases", [])
        return value if isinstance(value, list) else [value] if value else []


@dataclass
class Handoff:
    path: Path
    fm: dict
    body: str
    error: str = ""

    @property
    def when(self) -> dt.datetime:
        return parse_when(str(self.fm.get("date", ""))) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)


class Project:
    def __init__(self, tdir: Path):
        self.tdir = tdir.resolve()
        self.root = project_root(self.tdir)
        self.cfg = load_config(self.tdir)
        self.items: list[Item] = []
        self.handoffs: list[Handoff] = []
        self.stray: list[Path] = []
        self._scan()

    # -- scanning --
    def _scan(self) -> None:
        for tdef in self.cfg.enabled_types:
            folder = self.tdir / tdef.dir
            if not folder.is_dir():
                continue
            pattern = re.compile(rf"^{tdef.prefix}-(\d+)-[^/\\]+\.md$")
            for path in sorted(folder.glob("*.md")):
                item = Item(tdef=tdef, path=path)
                match = pattern.match(path.name)
                if not match:
                    item.error = f"file name should look like {tdef.prefix}-{'0' * tdef.digits}-slug.md"
                else:
                    item.num = int(match.group(1))
                    item.id = f"{tdef.prefix}-{match.group(1)}"
                try:
                    item.fm, item.body = split_doc(read_text(path))
                except FMError as exc:
                    item.error = item.error or str(exc)
                self.items.append(item)
        hdir = self.tdir / "handoffs"
        if hdir.is_dir():
            for path in sorted(hdir.glob("*.md")):
                try:
                    fm, body = split_doc(read_text(path))
                    self.handoffs.append(Handoff(path, fm, body))
                except FMError as exc:
                    self.handoffs.append(Handoff(path, {}, "", str(exc)))
            self.handoffs.sort(key=lambda h: (h.when, h.path.name))

    # -- lookups --
    def ref_regex(self) -> re.Pattern:
        prefixes = "|".join(sorted((t.prefix for t in self.cfg.enabled_types), key=len, reverse=True))
        if not prefixes:
            return re.compile(r"(?!x)x")
        return re.compile(rf"(?<![A-Za-z0-9_])({prefixes})-(\d+)(?:/(P\d+))?(?![A-Za-z0-9_])")

    def key_index(self) -> dict:
        """(prefix, number) -> list of items, including aliases."""
        index: dict = {}
        for item in self.items:
            if item.num >= 0:
                index.setdefault((item.tdef.prefix, item.num), []).append(item)
            for alias in item.aliases():
                match = re.fullmatch(r"([A-Z][A-Z0-9]*)-(\d+)", str(alias))
                if match:
                    index.setdefault((match.group(1), int(match.group(2))), []).append(item)
        return index

    def find(self, ident: str) -> Item:
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9]*)-(\d+)", ident.strip())
        if not match:
            raise TrackError(f"not an item ID: {ident!r}")
        key = (match.group(1).upper(), int(match.group(2)))
        hits = [i for i in self.key_index().get(key, []) if i.num == key[1] and i.tdef.prefix == key[0]]
        hits = hits or self.key_index().get(key, [])
        if not hits:
            raise TrackError(f"no item {ident}")
        if len(hits) > 1:
            names = ", ".join(str(h.path.relative_to(self.root)) for h in hits)
            raise TrackError(f"{ident} is ambiguous ({names}); fix with `track renumber`")
        if hits[0].error:
            raise TrackError(f"{ident} can't be edited safely: {self.rel_root(hits[0].path)}: {hits[0].error}. "
                             "Fix the file by hand (or with `track normalize`) first.")
        return hits[0]

    def type_by_name(self, name: str) -> TypeDef:
        tdef = self.cfg.types.get(name.lower())
        if tdef is None:
            for candidate in self.cfg.types.values():
                if candidate.prefix == name.upper():
                    tdef = candidate
        if tdef is None:
            known = ", ".join(t.name for t in self.cfg.enabled_types)
            raise TrackError(f"unknown type {name!r} (known: {known})")
        if not tdef.enabled:
            raise TrackError(f"type {tdef.name!r} is disabled in tracking.toml")
        return tdef

    def next_number(self, tdef: TypeDef) -> int:
        nums = [k[1] for k in self.key_index() if k[0] == tdef.prefix]
        return max(nums, default=0) + 1

    def rel(self, path: Path) -> str:
        return path.relative_to(self.tdir).as_posix()

    def rel_root(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def of_type(self, name: str) -> list[Item]:
        return sorted((i for i in self.items if i.tdef.name == name and not i.error), key=lambda i: (i.num, i.path.name))

    def tracked_docs(self) -> list[Path]:
        """Files whose references are checked."""
        docs = [i.path for i in self.items] + [h.path for h in self.handoffs]
        notes = self.tdir / "NOTES.md"
        if notes.exists():
            docs.append(notes)
        return docs


def find_tracking_dir(start: Path | None = None, explicit: str | None = None) -> Path:
    if explicit:
        path = Path(explicit)
        if (path / "tracking.toml").exists():
            return path.resolve()
        raise TrackError(f"no tracking.toml in {path}")
    env = os.environ.get("TRACK_DIR")
    if env and (Path(env) / "tracking.toml").exists():
        return Path(env).resolve()
    here = Path(__file__).resolve().parent
    if here.name == "bin" and (here.parent / "tracking.toml").exists():
        return here.parent
    cur = (start or Path.cwd()).resolve()
    for base in [cur, *cur.parents]:
        if (base / DEFAULT_DIR / "tracking.toml").exists():
            return base / DEFAULT_DIR
        if (base / "tracking.toml").exists() and base.name == DEFAULT_DIR:
            return base
    raise TrackError("no tracking folder found (looked for tracking/tracking.toml); run `track init`")


# --------------------------------------------------------------------------
# Campaign phases (a markdown table under "## Phases")
# --------------------------------------------------------------------------

def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _plain(text: str) -> str:
    return re.sub(r"[*_`~]", "", text).strip()


def parse_phases(body: str):
    """Return (header cells, [(line index, cells)]) of the phases table, or (None, [])."""
    lines = body.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Phases\b", l)), None)
    if start is None:
        return None, []
    i = start + 1
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        if lines[i].startswith("## "):
            return None, []
        i += 1
    if i + 1 >= len(lines):
        return None, []
    header = _cells(lines[i])
    rows = []
    j = i + 2
    while j < len(lines) and lines[j].lstrip().startswith("|"):
        rows.append((j, _cells(lines[j])))
        j += 1
    return header, rows


def phase_list(item: Item) -> list[dict]:
    header, rows = parse_phases(item.body)
    if not header:
        return []
    names = [_norm(h) for h in header]
    out = []
    for _, cells in rows:
        row = {names[k]: _plain(cells[k]) if k < len(cells) else "" for k in range(len(names))}
        pid = _plain(cells[0]) if cells else ""
        if re.fullmatch(r"P\d+", pid):
            row["_id"] = pid
            out.append(row)
    return out


def set_phase_cell(item: Item, phase: str, key: str, value: str) -> str:
    header, rows = parse_phases(item.body)
    if not header:
        raise TrackError(f"{item.id} has no phases table under '## Phases'")
    names = [_norm(h) for h in header]
    want = _norm(key)
    col = next((k for k, n in enumerate(names) if n == want), None)
    if col is None:
        col = next((k for k, n in enumerate(names) if n.startswith(want)), None)
    if col is None:
        raise TrackError(f"{item.id} phases table has no column {key!r} (columns: {', '.join(header)})")
    lines = item.body.split("\n")
    for idx, cells in rows:
        if cells and _plain(cells[0]) == phase:
            while len(cells) < len(header):
                cells.append("")
            cells[col] = value
            lines[idx] = "| " + " | ".join(cells) + " |"
            return "\n".join(lines)
    raise TrackError(f"{item.id} has no phase {phase}")


# --------------------------------------------------------------------------
# Git helpers
# --------------------------------------------------------------------------

def git(root: Path, *args: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        return 127, ""
    return proc.returncode, proc.stdout.strip()


def project_root(tdir: Path) -> Path:
    """The repository root: git's top level when the tracking folder is inside one, else the folder's parent.

    A tracking folder may sit below the root (`init --dir docs/tracking`), so its parent is not always the root.
    """
    code, top = git(tdir, "rev-parse", "--show-toplevel")
    if code == 0 and top:
        root = Path(top).resolve()
        if root == tdir or root in tdir.parents:
            return root
    return tdir.parent


def is_git_repo(root: Path) -> bool:
    return git(root, "rev-parse", "--is-inside-work-tree")[1] == "true"


def git_dir_path(root: Path, name: str) -> Path:
    code, out = git(root, "rev-parse", "--git-path", name)
    path = Path(out)
    return path if path.is_absolute() else root / path


def hooks_problem(project: Project) -> str:
    """Empty string when the git hooks are active, else a short explanation."""
    root = project.root
    if not is_git_repo(root):
        return ""
    if project.cfg.mode == "local":
        hook = git_dir_path(root, "hooks") / "commit-msg"
        ok = hook.exists() and "track" in hook.read_text(encoding="utf-8", errors="replace")
        hooks = [hook]
    else:
        _, configured = git(root, "config", "--get", "core.hooksPath")
        expected = project.tdir / "githooks"
        ok = bool(configured) and (root / configured).resolve() == expected.resolve()
        hooks = [expected / "commit-msg", expected / "pre-commit"]
    if not ok:
        return f"git hooks are not active; run `{project.rel_root(project.tdir)}/bin/track init --hooks-only`"
    if os.name != "nt":
        lazy = [h.name for h in hooks if h.exists() and not os.access(h, os.X_OK)]
        if lazy:
            return f"git hooks not executable ({', '.join(lazy)}); run `track init --hooks-only`"
    return ""


# --------------------------------------------------------------------------
# BOARD (a pure function of the files: no dates relative to today)
# --------------------------------------------------------------------------

def md_cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def link(project: Project, item: Item) -> str:
    return f"[{item.id}]({project.rel(item.path)})"


def board_text(project: Project) -> str:
    out = [
        "# Board",
        "",
        "<!-- Generated by `track board` from the files in this folder. Do not edit by hand:",
        "     change items with `track new/set/close`, then run `track sync`. Hand-written notes",
        "     go in NOTES.md. On a merge conflict in this file, keep either side and run `track board`. -->",
        "",
    ]
    campaigns = project.of_type("campaign") if "campaign" in project.cfg.types and project.cfg.types["campaign"].enabled else []
    active = [c for c in campaigns if c.status == "active"]
    planned = [c for c in campaigns if c.status == "planned"]

    totals = []
    for tdef in project.cfg.enabled_types:
        items = [i for i in project.items if i.tdef is tdef and not i.error]
        if items:
            open_n = sum(1 for i in items if i.is_open)
            totals.append(f"{tdef.name}s {open_n} open / {len(items) - open_n} closed")
    totals.append(f"handoffs {len([h for h in project.handoffs if not h.error])}")
    out += ["Totals: " + "; ".join(totals) + ".", ""]

    out += ["## Active campaigns", ""]
    if active:
        out += ["| Campaign | Title | Phases done | Current phase |", "|---|---|---|---|"]
        for c in active:
            phases = phase_list(c)
            done = sum(1 for p in phases if p.get("status") == "done")
            current = next((p for p in phases if p.get("status") == "active"), None) or next(
                (p for p in phases if p.get("status") not in ("done", "abandoned")), None)
            cur = f"{current['_id']}: {current.get('title', '')} ({current.get('status', '')})" if current else "-"
            out.append(f"| {link(project, c)} | {md_cell(c.title)} | {done}/{len(phases)} | {md_cell(cur)} |")
    else:
        out.append("_None._")
    out.append("")

    waiting = []
    for item in sorted(project.items, key=lambda i: (i.tdef.prefix, i.num)):
        if item.error or not item.is_open:
            continue
        if item.fm.get("waiting_on") == "user":
            waiting.append(f"- {link(project, item)} {md_cell(item.title)} ({item.status})")
        elif item.tdef.name == "decision" and item.status == "proposed":
            waiting.append(f"- {link(project, item)} {md_cell(item.title)} (decision to accept or reject)")
    out += ["## Waiting on you", ""] + (waiting or ["_Nothing._"]) + [""]
    external = [f"- {link(project, i)} {md_cell(i.title)} ({i.status})"
                for i in sorted(project.items, key=lambda i: (i.tdef.prefix, i.num))
                if not i.error and i.is_open and i.fm.get("waiting_on") == "external"]
    if external:
        out += ["## Waiting on others", ""] + external + [""]

    if "issue" in project.cfg.types and project.cfg.types["issue"].enabled:
        issues = [i for i in project.of_type("issue") if i.is_open]
        out += ["## Open issues", ""]
        if not issues:
            out += ["_None._", ""]
        groups: dict = {}
        for issue in issues:
            camp = str(issue.fm.get("campaign", "")).split("/")[0] or "No campaign"
            groups.setdefault(camp, []).append(issue)
        for camp in sorted(groups, key=lambda g: (g == "No campaign", g)):
            out += [f"### {camp}", "", "| Issue | Title | Type | Status | Severity | Phase |", "|---|---|---|---|---|---|"]
            for issue in groups[camp]:
                phase = str(issue.fm.get("campaign", ""))
                phase = phase.split("/", 1)[1] if "/" in phase else ""
                out.append(
                    f"| {link(project, issue)} | {md_cell(issue.title)} | {md_cell(issue.fm.get('type', ''))} | "
                    f"{md_cell(issue.status)} | {md_cell(issue.fm.get('severity', ''))} | {phase} |")
            out.append("")

    others = []
    for tdef in project.cfg.enabled_types:
        if tdef.name in ("campaign", "issue", "decision"):
            continue
        for item in project.of_type(tdef.name):
            if item.is_open:
                others.append(f"- {link(project, item)} {md_cell(item.title)} ({item.status})")
    if others:
        out += ["## Other open items", ""] + others + [""]

    if planned:
        out += ["## Planned campaigns", ""] + [f"- {link(project, c)} {md_cell(c.title)}" for c in planned] + [""]

    out += ["## Latest handoffs", ""]
    recent = [h for h in project.handoffs if not h.error][-3:]
    if recent:
        for h in reversed(recent):
            label = str(h.fm.get("date", ""))[:16].replace("T", " ") or h.path.stem
            extra = ", ".join(str(h.fm.get(k)) for k in ("campaign", "agent") if h.fm.get(k))
            out.append(f"- [{label}]({project.rel(h.path)})" + (f" ({md_cell(extra)})" if extra else ""))
    else:
        out.append("_None yet._")
    out.append("")
    return "\n".join(out)


def write_board(project: Project) -> bool:
    path = project.tdir / "BOARD.md"
    text = board_text(project)
    if path.exists() and read_text(path) == text:
        return False
    write_text(path, text)
    return True


def refresh(project: Project) -> Project:
    fresh = Project(project.tdir)
    write_board(fresh)
    return fresh


# --------------------------------------------------------------------------
# Lint
# --------------------------------------------------------------------------

@dataclass
class Finding:
    level: str  # "error" or "warning"
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.level}: {self.where}: {self.message}"


def lint(project: Project) -> list[Finding]:
    out: list[Finding] = []
    err = lambda w, m: out.append(Finding("error", w, m))  # noqa: E731
    warn = lambda w, m: out.append(Finding("warning", w, m))  # noqa: E731

    index = project.key_index()
    seen: dict = {}
    for item in project.items:
        where = project.rel_root(item.path)
        if item.error:
            err(where, item.error)
            continue
        tdef, fm = item.tdef, item.fm
        for key in tdef.required:
            if fm.get(key) in (None, "", []):
                err(where, f"missing required field '{key}'")
        if fm.get("id") and fm.get("id") != item.id:
            err(where, f"id '{fm.get('id')}' does not match the file name ({item.id})")
        if item.id in seen:
            err(where, f"duplicate ID {item.id} (also {project.rel_root(seen[item.id])}); "
                       f"resolve with `track renumber {item.id} <NEW> --file <path>`")
        else:
            seen[item.id] = item.path
        if item.status and item.status not in tdef.statuses:
            err(where, f"status '{item.status}' is not one of: {', '.join(tdef.statuses)}")
        if tdef.stamp_closed and item.status in tdef.closed and not fm.get("closed"):
            err(where, f"status '{item.status}' needs a 'closed' date (use `track close`)")
        if tdef.kinds and fm.get("type") and fm["type"] not in tdef.kinds:
            err(where, f"type '{fm['type']}' is not one of: {', '.join(tdef.kinds)}")
        if tdef.severities and fm.get("severity") and fm["severity"] not in tdef.severities:
            err(where, f"severity '{fm['severity']}' is not one of: {', '.join(tdef.severities)}")
        if fm.get("waiting_on") and fm["waiting_on"] not in WAITING_VALUES:
            err(where, f"waiting_on must be blank or one of: {', '.join(WAITING_VALUES)}")
        if item.status == "superseded" and not fm.get("superseded_by"):
            err(where, "superseded items need 'superseded_by'")
        if tdef.phase_statuses:
            for phase in phase_list(item):
                status = phase.get("status", "")
                if status not in tdef.phase_statuses:
                    err(where, f"phase {phase['_id']} status '{status}' is not one of: {', '.join(tdef.phase_statuses)}")
        lines = item.body.count("\n") + len(fm) + 2
        if lines > tdef.max_lines:
            warn(where, f"{lines} lines (limit {tdef.max_lines}); move history into handoffs or split the work")
        camp = re.match(r"([A-Z][A-Z0-9]*-\d+)", str(fm.get("campaign", "")))
        if camp and item.is_open:
            owners = [c for c in project.items if c.tdef.name == "campaign" and not c.error and c.id == camp.group(1)]
            if owners and not owners[0].is_open:
                warn(where, f"open, but its campaign {owners[0].id} is {owners[0].status}; "
                            "move it to another campaign or clear the field")

    for h in project.handoffs:
        where = project.rel_root(h.path)
        if h.error:
            err(where, h.error)
            continue
        if not re.match(r"^\d{4}-\d{2}-\d{2}-\d{4}-.+\.md$", h.path.name):
            warn(where, "handoff file name should look like YYYY-MM-DD-HHMM-slug.md")
        if not parse_when(str(h.fm.get("date", ""))):
            err(where, "handoff needs a 'date' (ISO date or datetime)")
        headings = {m.group(1).strip().lower() for m in re.finditer(r"^##\s+(.+)$", h.body, re.M)}
        missing = [s for s in HANDOFF_SECTIONS if s.lower() not in headings]
        if missing:
            warn(where, f"handoff is missing sections: {', '.join(missing)}")
        if re.search(r"^<[^>\n]+>\s*$", h.body, re.M):
            warn(where, "handoff still contains template placeholder lines (<...>)")
        lines = h.body.count("\n") + len(h.fm) + 2
        if lines > 150:
            warn(where, f"{lines} lines (limit 150); keep handoffs to one session")

    # references
    ref = project.ref_regex()
    external = [re.compile(rf"(?:{p})") for p in project.cfg.external_refs]
    campaigns = {(i.tdef.prefix, i.num): i for i in project.items if i.tdef.name == "campaign" and not i.error}
    for path in project.tracked_docs():
        try:
            text = read_text(path)
        except OSError:
            continue
        reported = set()
        for match in ref.finditer(text):
            key = (match.group(1), int(match.group(2)))
            token = match.group(0)
            if token in reported:
                continue
            if any(x.fullmatch(f"{match.group(1)}-{match.group(2)}") for x in external):
                continue
            if key not in index:
                reported.add(token)
                err(project.rel_root(path), f"reference to unknown item {match.group(1)}-{match.group(2)}")
            elif match.group(3) and key in campaigns:
                ids = {p["_id"] for p in phase_list(campaigns[key])}
                if match.group(3) not in ids:
                    reported.add(token)
                    err(project.rel_root(path), f"reference to unknown phase {token}")

    # board
    board = project.tdir / "BOARD.md"
    if not board.exists() or read_text(board) != board_text(project):
        err(project.rel_root(board), "BOARD.md is out of date: run `track board` "
            "(on a merge conflict in BOARD.md, keep either side, then run `track board`)")

    # deliverables
    for pattern in project.cfg.deliverables:
        for path in sorted(project.root.glob(pattern)):
            if not path.is_file() or project.tdir in path.resolve().parents or path.stat().st_size > 5_000_000:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            found = sorted({m.group(0) for m in ref.finditer(text)})
            if found:
                shown = ", ".join(found[:5]) + (" ..." if len(found) > 5 else "")
                warn(project.rel_root(path), f"deliverable mentions internal IDs ({shown}); readers can't resolve them")
    return out


# --------------------------------------------------------------------------
# Status (orientation for the start of a session)
# --------------------------------------------------------------------------

def section(body: str, name: str) -> str:
    match = re.search(rf"^##\s+{re.escape(name)}\s*$(.*?)(?=^##\s|\Z)", body, re.M | re.S | re.I)
    return match.group(1).strip() if match else ""


def clip(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 15].rstrip() + "\n... (truncated)"


def status_text(project: Project) -> str:
    out = [f"# Tracking status: {project.cfg.name or project.root.name}", ""]
    campaigns = [c for c in project.items if c.tdef.name == "campaign" and not c.error]
    active = sorted((c for c in campaigns if c.status == "active"), key=lambda c: c.num)
    for c in active:
        phases = phase_list(c)
        done = sum(1 for p in phases if p.get("status") == "done")
        cur = next((p for p in phases if p.get("status") == "active"), None)
        line = f"Active campaign: {c.id} {c.title} ({project.rel_root(c.path)}), {done}/{len(phases)} phases done"
        if cur:
            line += f", current {cur['_id']}: {cur.get('title', '')}"
        out.append(line)
    if not active:
        out.append("Active campaign: none")

    counts = []
    for tdef in project.cfg.enabled_types:
        items = [i for i in project.items if i.tdef is tdef and not i.error and i.is_open]
        if items:
            blocked = sum(1 for i in items if i.status == "blocked")
            noun = tdef.name if len(items) == 1 else tdef.name + "s"
            counts.append(f"{len(items)} {noun}" + (f" ({blocked} blocked)" if blocked else ""))
    out.append("Open: " + (", ".join(counts) if counts else "nothing"))

    waiting = [i for i in project.items if not i.error and i.is_open and (
        i.fm.get("waiting_on") == "user" or (i.tdef.name == "decision" and i.status == "proposed"))]
    if waiting:
        out.append("Waiting on the user: " + "; ".join(f"{i.id} {i.title}" for i in sorted(waiting, key=lambda i: i.id)[:10]))

    handoffs = [h for h in project.handoffs if not h.error]
    if handoffs:
        last = handoffs[-1]
        who = f", by {last.fm.get('agent')}" if last.fm.get("agent") else ""
        out += ["", f"Latest handoff: {project.rel_root(last.path)} ({last.fm.get('date', '')}{who})"]
        for name in ("Next", "Not proven"):
            text = section(last.body, name)
            if text:
                out += [f"{name}:", clip(text, 1500)]
    else:
        out += ["", "Latest handoff: none yet"]

    warnings = []
    problem = hooks_problem(project)
    if problem:
        warnings.append(problem)
    current = now()
    for d in (i for i in project.items if i.tdef.name == "decision" and i.status == "proposed" and not i.error):
        when = parse_when(str(d.fm.get("date", "")))
        if when and (current - when).days > 14:
            warnings.append(f"{d.id} has been proposed for {(current - when).days} days")
    for c in active:
        stamps = [h.when for h in handoffs if c.id in str(h.fm.get("campaign", ""))]
        last_seen = max(stamps) if stamps else parse_when(str(c.fm.get("opened", "")))
        if last_seen and (current - last_seen).days > 14:
            warnings.append(f"{c.id} is active but has no handoff for {(current - last_seen).days} days")
    errors = [f for f in lint(project) if f.level == "error"]
    if errors:
        warnings.append(f"`track lint` reports {len(errors)} error(s), first: {errors[0]}")
    if warnings:
        out += ["", "Warnings:"] + [f"- {w}" for w in warnings]

    tdir = project.rel_root(project.tdir)
    out += ["", f"Board: {tdir}/BOARD.md. Notes: {tdir}/NOTES.md. Protocol: {tdir}/README.md."]
    return clip("\n".join(out), STATUS_CAP)


# --------------------------------------------------------------------------
# Commit and PR checks
# --------------------------------------------------------------------------

def attribution_hits(text: str, extra: list | None = None) -> list[str]:
    """The distinct lines of text that carry AI attribution."""
    hits: list[str] = []
    for pattern in BUILTIN_ATTRIBUTION + list(extra or []):
        for match in re.finditer(pattern, text, re.I):
            start = text.rfind("\n", 0, match.start()) + 1
            end = text.find("\n", match.end())
            line = text[start:end if end >= 0 else len(text)].strip().strip("\"'")
            line = line if len(line) <= 100 else line[:97] + "..."
            if line not in hits:
                hits.append(line)
    return hits


def strip_git_comments(message: str) -> str:
    lines = []
    for line in message.replace("\r\n", "\n").split("\n"):
        if line.startswith("# ------------------------ >8 ------------------------"):
            break
        if not line.startswith("#"):
            lines.append(line)
    return "\n".join(lines).strip()


SUBJECT_RE = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()\s]+)\))?(?P<bang>!)?: (?P<desc>\S.*)$")
EXEMPT_SUBJECT = re.compile(r"^(Merge |Revert |fixup! |squash! |amend! |Initial commit$)")


def check_message(text: str, project: Project | None, kind: str = "commit") -> list[str]:
    """Problems with a commit message or PR (title + body). Empty means OK."""
    problems = []
    extra = project.cfg.git.get("attribution_patterns", []) if project else []
    hits = attribution_hits(text, extra)
    if hits:
        problems.append("AI attribution is not allowed in commits or PRs; remove: " + "; ".join(hits))
    if project is None:
        return problems
    subject = next((l for l in text.split("\n") if l.strip()), "")
    ref = project.ref_regex()
    if project.cfg.mode == "local":
        ids = sorted({m.group(0) for m in ref.finditer(text)})
        if ids:
            problems.append(f"tracking is local to this clone, so IDs must not appear in {kind} text: {', '.join(ids)}")
        return problems
    if project.cfg.git.get("subject") == "conventional" and not EXEMPT_SUBJECT.match(subject):
        types = CORE_COMMIT_TYPES + list(project.cfg.git.get("extra_types", []))
        match = SUBJECT_RE.match(subject)
        if not match:
            problems.append(f"subject must look like 'type(scope): summary' (types: {' '.join(types)}); got: {subject!r}")
        elif match.group("type") not in types:
            problems.append(f"unknown type '{match.group('type')}' (allowed: {' '.join(types)})")
        if len(subject) > 72:
            problems.append(f"subject is {len(subject)} characters; keep it to 72")
    ids = sorted({m.group(0) for m in ref.finditer(subject)})
    if ids and kind == "commit":
        problems.append(f"tracking IDs belong in a 'Refs:' trailer, not the subject: {', '.join(ids)}")
    return problems


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def open_project(args) -> Project:
    return Project(find_tracking_dir(explicit=getattr(args, "dir", None)))


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > 50:
        cut = slug[:51].rfind("-")
        slug = slug[:cut] if cut > 20 else slug[:50]
    return slug.rstrip("-") or "item"


def parse_assignments(pairs: list[str]) -> dict:
    out = {}
    for pair in pairs:
        if "=" not in pair:
            raise TrackError(f"expected key=value, got {pair!r}")
        key, value = pair.split("=", 1)
        key = key.strip()
        if not FM_KEY.match(key):
            raise TrackError(f"bad field name {key!r}")
        out[key] = parse_value(value) if value.strip().startswith(("[", '"')) else value.strip()
    return out


def check_field_values(item_tdef: TypeDef, fields: dict) -> None:
    status = fields.get("status")
    if status is not None and status not in item_tdef.statuses:
        raise TrackError(f"status must be one of: {', '.join(item_tdef.statuses)}")
    kind = fields.get("type")
    if kind and item_tdef.kinds and kind not in item_tdef.kinds:
        raise TrackError(f"type must be one of: {', '.join(item_tdef.kinds)} (add more as `kinds` in tracking.toml)")
    sev = fields.get("severity")
    if sev and item_tdef.severities and sev not in item_tdef.severities:
        raise TrackError(f"severity must be one of: {', '.join(item_tdef.severities)}")
    waiting = fields.get("waiting_on")
    if waiting and waiting not in WAITING_VALUES:
        raise TrackError(f"waiting_on must be blank or one of: {', '.join(WAITING_VALUES)}")


def cmd_new(args) -> int:
    project = open_project(args)
    tdef = project.type_by_name(args.type)
    num = project.next_number(tdef)
    ident = tdef.format_id(num)
    template = project.tdir / "templates" / f"{tdef.name}.md"
    if template.exists():
        fm, body = split_doc(read_text(template))
    else:
        fm = {"id": "", "title": "", "status": "", "opened": "", "closed": ""}
        body = "\n# {{id}}: {{title}}\n\n## Notes\n\n## Log\n\n- {{date}}: opened.\n"
    fields = parse_assignments(args.fields)
    if args.campaign:
        fields["campaign"] = args.campaign
    check_field_values(tdef, fields)
    fm["id"] = ident
    fm["title"] = args.title
    if not fm.get("status"):
        fm["status"] = tdef.statuses[0]
    for key in ("opened", "date"):
        if key in fm or key in tdef.required:
            fm[key] = fm.get(key) or today()
    fm.update(fields)
    for key, value in (("{{id}}", ident), ("{{title}}", args.title), ("{{date}}", today())):
        body = body.replace(key, value)
    path = project.tdir / tdef.dir / f"{ident}-{slugify(args.title)}.md"
    if path.exists():
        raise TrackError(f"{path} already exists")
    write_text(path, render_doc(fm, body))
    refresh(project)
    print(f"{ident} created: {project.rel_root(path)}")
    return 0


def cmd_set(args) -> int:
    project = open_project(args)
    fields = parse_assignments(args.fields)
    if not fields and not args.unset:
        raise TrackError("nothing to set; pass key=value pairs or --unset KEY")
    if "/" in args.id:
        ident, phase = args.id.split("/", 1)
        item = project.find(ident)
        if item.tdef.name != "campaign":
            raise TrackError("phases belong to campaigns (e.g. CAMP-01/P2)")
        body = item.body
        for key, value in fields.items():
            if _norm(key) == "status" and value not in item.tdef.phase_statuses:
                raise TrackError(f"phase status must be one of: {', '.join(item.tdef.phase_statuses)}")
            item.body = body = set_phase_cell(item, phase.upper(), key, str(value))
        write_text(item.path, render_doc(item.fm, body))
    else:
        item = project.find(args.id)
        if "id" in fields:
            raise TrackError("change IDs with `track renumber`")
        check_field_values(item.tdef, fields)
        item.fm.update(fields)
        for key in args.unset or []:
            if key in ("id", "title", "status"):
                raise TrackError(f"'{key}' can't be removed")
            item.fm.pop(key, None)
        if (item.tdef.stamp_closed and item.fm.get("status") in item.tdef.closed and not item.fm.get("closed")):
            item.fm["closed"] = today()
        write_text(item.path, render_doc(item.fm, item.body))
    refresh(project)
    changes = ", ".join([f"{k}={format_value(v)}" for k, v in fields.items()] + [f"-{k}" for k in (args.unset or [])])
    print(f"{args.id}: {changes} ({project.rel_root(item.path)})")
    return 0


def cmd_close(args) -> int:
    project = open_project(args)
    item = project.find(args.id)
    status = args.status or item.tdef.closed[0]
    if status not in item.tdef.closed:
        raise TrackError(f"{status!r} is not a closed status for {item.tdef.name} (use: {', '.join(item.tdef.closed)})")
    if status == "superseded" and not (args.by or item.fm.get("superseded_by")):
        raise TrackError("superseded needs --by <ID>")
    item.fm["status"] = status
    if args.by:
        item.fm["superseded_by"] = args.by
    if item.tdef.stamp_closed:
        item.fm["closed"] = today()
    write_text(item.path, render_doc(item.fm, item.body))
    refresh(project)
    print(f"{item.id} -> {status}")
    return 0


def cmd_board(args) -> int:
    project = open_project(args)
    if args.check:
        path = project.tdir / "BOARD.md"
        if not path.exists() or read_text(path) != board_text(project):
            print("BOARD.md is out of date: run `track board`", file=sys.stderr)
            return 1
        return 0
    changed = write_board(project)
    print("BOARD.md updated" if changed else "BOARD.md already up to date")
    return 0


def print_findings(findings: list[Finding], strict: bool) -> int:
    errors = [f for f in findings if f.level == "error"]
    for f in findings:
        print(f)
    if not findings:
        print("track lint: clean")
    else:
        print(f"track lint: {len(errors)} error(s), {len(findings) - len(errors)} warning(s)")
    return 1 if errors or (strict and findings) else 0


def cmd_lint(args) -> int:
    return print_findings(lint(open_project(args)), args.strict)


def cmd_sync(args) -> int:
    project = open_project(args)
    if write_board(project):
        print("BOARD.md updated")
    return print_findings(lint(Project(project.tdir)), args.strict)


def cmd_status(args) -> int:
    try:
        project = open_project(args)
    except TrackError as exc:
        if args.hook:
            return 0
        raise exc
    try:
        print(status_text(project))
    except Exception as exc:  # a broken file must never break session start
        if not args.hook:
            raise
        print(f"track status failed: {exc}. Run `track lint`.")
    return 0


def cmd_renumber(args) -> int:
    project = open_project(args)
    old, new = args.old.upper(), args.new.upper()
    om = re.fullmatch(r"([A-Z][A-Z0-9]*)-(\d+)", old)
    nm = re.fullmatch(r"([A-Z][A-Z0-9]*)-(\d+)", new)
    if not (om and nm) or om.group(1) != nm.group(1):
        raise TrackError("renumber OLD NEW: both must be IDs with the same prefix, e.g. ISSUE-0007 ISSUE-0042")
    key_old = (om.group(1), int(om.group(2)))
    key_new = (nm.group(1), int(nm.group(2)))
    index = project.key_index()
    if key_new in index:
        raise TrackError(f"{new} is already used")
    holders = [i for i in project.items if i.num == key_old[1] and i.tdef.prefix == key_old[0]]
    if args.file:
        target = Path(args.file).resolve()
        holders = [i for i in holders if i.path.resolve() == target]
    if not holders:
        raise TrackError(f"no item {old}" + (f" at {args.file}" if args.file else ""))
    if len(holders) > 1:
        names = ", ".join(project.rel_root(h.path) for h in holders)
        raise TrackError(f"{old} is used by several files ({names}); pick one with --file")
    item = holders[0]
    if item.error:
        raise TrackError(f"{project.rel_root(item.path)}: {item.error}. Fix the file (or run `track normalize`) first.")
    duplicate = len([i for i in project.items if i.num == key_old[1] and i.tdef.prefix == key_old[0]]) > 1
    new_id = item.tdef.format_id(key_new[1])
    old_re = re.compile(rf"(?<![A-Za-z0-9_]){key_old[0]}-0*{key_old[1]}(?![0-9A-Za-z_])")
    slug = item.path.name.split("-", 2)[2] if item.path.name.count("-") >= 2 else "item.md"
    new_path = item.path.with_name(f"{new_id}-{slug}")
    item.fm["id"] = new_id
    if args.alias:
        aliases = item.aliases()
        if old not in aliases:
            item.fm["aliases"] = aliases + [item.id]
    write_text(item.path, render_doc(item.fm, old_re.sub(new_id, item.body)))
    if is_git_repo(project.root) and git(project.root, "ls-files", "--error-unmatch", str(item.path))[0] == 0:
        git(project.root, "mv", str(item.path), str(new_path))
    else:
        item.path.rename(new_path)
    print(f"{project.rel_root(item.path)} -> {project.rel_root(new_path)}")
    others = [p for p in project.tracked_docs() if p.resolve() != item.path.resolve() and p.exists()]
    if duplicate:
        users = [p for p in others if old_re.search(read_text(p))]
        if users:
            print(f"{old} was a duplicate, so references were not rewritten. Check which item these mean:")
            for p in users:
                print(f"  {project.rel_root(p)}")
    else:
        for p in others:
            text = read_text(p)
            if old_re.search(text):
                write_text(p, old_re.sub(new_id, text))
                print(f"  updated references in {project.rel_root(p)}")
    refresh(project)
    return 0


def cmd_normalize(args) -> int:
    """Bring item files into the template's shape (useful when adopting an older system).

    Renames NNNN-slug.md to PREFIX-NNNN-slug.md, fills `id` from the file name if missing,
    renames or drops fields, orders fields as in the template, and adds missing template
    fields (blank). Unknown extra fields are kept at the end. Body text is never changed.
    """
    project = open_project(args)
    rename_map = {}
    for pair in args.rename or []:
        old, _, new = pair.partition("=")
        if not old.strip() or not new.strip():
            raise TrackError(f"--rename expects OLD=NEW, got {pair!r}")
        rename_map[old.strip()] = new.strip()
    drops = set(args.drop or [])
    changed = skipped = 0
    for tdef in project.cfg.enabled_types:
        folder = project.tdir / tdef.dir
        if not folder.is_dir():
            continue
        template = project.tdir / "templates" / f"{tdef.name}.md"
        order = list(split_doc(read_text(template))[0]) if template.exists() else list(tdef.required)
        list_fields = {k for k, v in (split_doc(read_text(template))[0].items() if template.exists() else []) if isinstance(v, list)}
        for path in sorted(folder.glob("*.md")):
            rel = project.rel_root(path)
            text = read_text(path)
            try:
                fm, body = split_doc(text)
            except FMError as exc:
                print(f"skip {rel}: {exc} (add frontmatter by hand, then rerun)")
                skipped += 1
                continue
            name = re.match(rf"^(?:{tdef.prefix}-)?(\d+)-(.+)\.md$", path.name)
            idm = re.fullmatch(rf"{tdef.prefix}-(\d+)", str(fm.get("id", "")).strip())
            if idm:
                ident = tdef.format_id(int(idm.group(1)))
            elif name:
                ident = tdef.format_id(int(name.group(1)))
            else:
                print(f"skip {rel}: no usable id in the frontmatter or the file name")
                skipped += 1
                continue
            for old, new in rename_map.items():
                if old in fm and new not in fm:
                    fm[new] = fm.pop(old)
                elif old in fm:
                    fm.pop(old)
            for key in drops:
                fm.pop(key, None)
            fm["id"] = ident
            ordered = {k: fm.pop(k) if k in fm else ([] if k in list_fields else "") for k in order}
            ordered.update(fm)
            slug = name.group(2) if name else path.stem
            new_path = path.with_name(f"{ident}-{slug}.md")
            new_text = render_doc(ordered, body)
            actions = (["fields"] if new_text != text else []) + (
                [f"rename to {new_path.name}"] if new_path.name != path.name else [])
            if not actions:
                continue
            changed += 1
            print(f"{'would fix' if args.dry_run else 'fixed'} {rel}: {', '.join(actions)}")
            if args.dry_run:
                continue
            if new_path != path and new_path.exists():
                print(f"  not renamed: {project.rel_root(new_path)} already exists")
                new_path = path
            write_text(path, new_text)
            if new_path != path:
                if is_git_repo(project.root) and is_tracked(project.root, path):
                    git(project.root, "mv", str(path), str(new_path))
                else:
                    path.rename(new_path)
    if not args.dry_run and changed:
        refresh(project)
    print(f"{changed} file(s) {'to change' if args.dry_run else 'changed'}, {skipped} skipped")
    return 1 if skipped else 0


def git_touched(project: Project) -> str:
    root = project.root
    if not is_git_repo(root):
        return "<Not a git repository: list the files and items you changed.>"
    if git(root, "rev-parse", "--verify", "HEAD")[0] != 0:
        return "<No commits yet: list the files and items you changed.>"
    base = ""
    previous = [h for h in project.handoffs if not h.error and h.fm.get("commit")]
    if previous:
        commit = str(previous[-1].fm["commit"])
        if git(root, "merge-base", "--is-ancestor", commit, "HEAD")[0] == 0:
            base = commit
    if not base:
        branch = project.cfg.git.get("default_branch", "main")
        code, out = git(root, "merge-base", branch, "HEAD")
        _, head = git(root, "rev-parse", "HEAD")
        if code == 0 and out and out != head:
            base = out
    rng = f"{base}..HEAD" if base else "HEAD~10..HEAD"
    code, log = git(root, "log", "--oneline", "--no-decorate", "-n", "30", rng)
    if code != 0:
        code, log = git(root, "log", "--oneline", "--no-decorate", "-n", "10")
    _, stat = git(root, "diff", "--shortstat", rng) if base else (0, "")
    _, dirty = git(root, "status", "--porcelain")
    lines = [f"Commits since the last handoff or branch point ({base[:10]}):" if base
             else "Recent commits (no earlier handoff or branch point to compare with; keep only this session's):", ""]
    lines += [f"- {l}" for l in log.splitlines()] or ["- (none)"]
    if stat:
        lines += ["", f"Diff: {stat.strip()}"]
    dirty_n = len([l for l in dirty.splitlines() if l.strip()])
    lines += ["", f"Uncommitted changes: {dirty_n} file(s)" if dirty_n else "Working tree clean."]
    lines += ["", "<Add the items (issues, decisions) and key files this session touched.>"]
    return "\n".join(lines)


def cmd_handoff(args) -> int:
    project = open_project(args)
    stamp = now()
    template = project.tdir / "templates" / "handoff.md"
    if template.exists():
        fm, body = split_doc(read_text(template))
    else:
        fm = {"date": "", "commit": "", "campaign": "", "branch": "", "agent": ""}
        body = "\n# Handoff: {{title}}\n\n" + "\n\n".join(f"## {s}\n\n" for s in HANDOFF_SECTIONS) + "## Touched\n\n{{touched}}\n"
    root = project.root
    active = [c.id for c in project.items if c.tdef.name == "campaign" and c.status == "active" and not c.error]
    fm["date"] = stamp.isoformat(timespec="minutes")
    fm["commit"] = git(root, "rev-parse", "HEAD")[1] if is_git_repo(root) else ""
    if fm["commit"] and not re.fullmatch(r"[0-9a-f]{7,64}", fm["commit"]):
        fm["commit"] = ""
    fm["campaign"] = args.campaign or (active[0] if len(active) == 1 else ", ".join(active))
    fm["branch"] = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1] if is_git_repo(root) else ""
    fm["agent"] = args.agent or os.environ.get("TRACK_AGENT", "")
    title = args.slug.replace("-", " ")
    body = body.replace("{{title}}", f"{stamp.date().isoformat()}: {title}")
    body = body.replace("{{touched}}", git_touched(project))
    path = project.tdir / "handoffs" / f"{stamp.strftime('%Y-%m-%d-%H%M')}-{slugify(args.slug)}.md"
    if path.exists():
        raise TrackError(f"{path} already exists")
    write_text(path, render_doc(fm, body))
    refresh(project)
    print(project.rel_root(path))
    print("Fill in every section, especially Proven and Not proven, then run `track sync`.")
    return 0


def cmd_commit_check(args) -> int:
    message = strip_git_comments(Path(args.file).read_text(encoding="utf-8", errors="replace"))
    if not message:
        return 0
    try:
        project = open_project(args)
    except TrackError:
        project = None
    problems = check_message(message, project, "commit")
    for p in problems:
        print(f"track: commit rejected: {p}", file=sys.stderr)
    if problems:
        print("track: see tracking/GIT.md. To bypass once (only if the user asks): git commit --no-verify", file=sys.stderr)
    return 1 if problems else 0


def cmd_pr_check(args) -> int:
    body = ""
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8", errors="replace")
    elif args.body is not None:
        body = args.body
    try:
        project = open_project(args)
    except TrackError:
        project = None
    problems = check_message((args.title or "") + "\n\n" + body, project, "PR")
    for p in problems:
        print(f"track: PR problem: {p}", file=sys.stderr)
    return 1 if problems else 0


def cmd_precommit(args) -> int:
    project = open_project(args)
    root = project.root
    problems = []
    if project.cfg.git.get("protect_default") and project.cfg.mode == "committed":
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
        has_head = git(root, "rev-parse", "--verify", "HEAD")[0] == 0
        if has_head and branch == project.cfg.git.get("default_branch"):
            problems.append(f"don't commit directly to {branch}; create a branch first: git switch -c <type>/<slug>")
    _, staged = git(root, "diff", "--cached", "--name-only")
    prefix = project.rel_root(project.tdir) + "/"
    if any(p.startswith(prefix) for p in staged.splitlines()):
        errors = [f for f in lint(project) if f.level == "error"]
        problems += [f"lint {f}" for f in errors]
    for p in problems:
        print(f"track: commit blocked: {p}", file=sys.stderr)
    if problems:
        print("track: to bypass once (only if the user asks): git commit --no-verify", file=sys.stderr)
    return 1 if problems else 0


FILE_FLAG = re.compile(r"(?:^|\s)(?:-F|--file|--body-file)(?:=|\s+)(\"[^\"]+\"|'[^']+'|\S+)")


def cmd_guard(args) -> int:
    """Check an agent's shell command before it runs (used by agent hooks).

    Reads the command from stdin, either raw or as JSON with tool_input.command
    (Claude Code hook format). Exit 2 blocks the command; the reason goes to stderr.
    """
    data = sys.stdin.read()
    command, cwd = data, Path.cwd()
    try:
        payload = json.loads(data)
        command = payload.get("tool_input", {}).get("command", "") or ""
        cwd = Path(payload.get("cwd") or cwd)
    except (json.JSONDecodeError, AttributeError):
        pass
    if not re.search(r"\bgit\b[^\n|;&]*\bcommit\b|\bgh\s+pr\s+(create|edit)\b", command):
        return 0
    texts = [command]
    for match in FILE_FLAG.finditer(command):
        name = match.group(1).strip("\"'")
        path = Path(name) if Path(name).is_absolute() else cwd / name
        if path.is_file() and path.stat().st_size < 1_000_000:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
    try:
        project = Project(find_tracking_dir(start=cwd))
        extra = project.cfg.git.get("attribution_patterns", [])
    except TrackError:
        extra = []
    hits = attribution_hits("\n".join(texts), extra)
    if hits:
        print("Blocked by track: AI attribution is not allowed in commits or pull requests "
              f"(found: {'; '.join(hits)}). Remove it and run the command again.", file=sys.stderr)
        return 2
    return 0


# --------------------------------------------------------------------------
# init
# --------------------------------------------------------------------------

def source_root() -> Path:
    """The track distribution this file was run from (contains template/)."""
    return Path(__file__).resolve().parent.parent


def render(text: str, values: dict) -> str:
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def upsert_block(path: Path, block: str) -> str:
    begin, end = "<!-- track:start -->", "<!-- track:end -->"
    block = block.strip() + "\n"
    if not path.exists():
        write_text(path, "# Agent instructions\n\n" + block)
        return "created"
    text = read_text(path)
    if begin in text and end in text:
        new = text[: text.index(begin)] + block.rstrip("\n") + text[text.index(end) + len(end):]
        if new == text:
            return "unchanged"
        write_text(path, new)
        return "updated"
    write_text(path, text.rstrip("\n") + "\n\n" + block)
    return "appended"


def add_lines(path: Path, lines: list[str]) -> list[str]:
    existing = read_text(path).split("\n") if path.exists() else []
    missing = [l for l in lines if l not in existing]
    if missing:
        text = "\n".join(existing).rstrip("\n")
        write_text(path, (text + "\n" if text else "") + "\n".join(missing) + "\n")
    return missing


def is_tracked(root: Path, path: Path) -> bool:
    return git(root, "ls-files", "--error-unmatch", str(path))[0] == 0


def install_hooks(root: Path, tdir: Path, mode: str, src: Path, report: list) -> None:
    if not is_git_repo(root):
        report.append("hooks: skipped (not a git repository)")
        return
    rel = tdir.relative_to(root).as_posix()
    hooks = {}
    for name in ("commit-msg", "pre-commit"):
        hooks[name] = render(read_text(src / "template" / "githooks" / name), {"tdir": rel})
    if mode == "local":
        hdir = git_dir_path(root, "hooks")
        for name, text in hooks.items():
            dest = hdir / name
            if dest.exists() and "track" not in read_text(dest):
                report.append(f"hooks: {dest} exists and is not ours; left alone. Call `{rel}/bin/track` from it.")
                continue
            write_text(dest, text)
            dest.chmod(0o755)
        report.append(f"hooks: installed in {hdir}")
        return
    gdir = tdir / "githooks"
    for name, text in hooks.items():
        write_text(gdir / name, text)
        (gdir / name).chmod(0o755)
    report.append(f"wrote {rel}/githooks/commit-msg and pre-commit")
    _, current = git(root, "config", "--get", "core.hooksPath")
    managers = [n for n in (".pre-commit-config.yaml", ".husky", "lefthook.yml") if (root / n).exists()]
    hdir = git_dir_path(root, "hooks")
    custom = [p.name for p in hdir.glob("*") if p.is_file() and not p.name.endswith(".sample")] if hdir.is_dir() else []
    if current and current != f"{rel}/githooks":
        report.append(f"hooks: core.hooksPath is already {current!r}; call {rel}/githooks/* from your hooks")
    elif managers or custom:
        report.append(f"hooks: another hook setup exists ({', '.join(managers + custom)}); "
                      f"call {rel}/githooks/commit-msg and pre-commit from it")
    else:
        git(root, "config", "core.hooksPath", f"{rel}/githooks")
        report.append(f"hooks: core.hooksPath -> {rel}/githooks (per clone: rerun `track init --hooks-only`)")
    if os.name == "nt":
        report.append(f"hooks: on Windows git does not record the executable bit; before the first commit run: "
                      f"git add --chmod=+x {rel}/githooks/commit-msg {rel}/githooks/pre-commit {rel}/bin/track")


def detect_name(root: Path) -> str:
    """Project name from DESCRIPTION (R) or pyproject.toml (Python), else the folder name."""
    desc = root / "DESCRIPTION"
    if desc.is_file():
        match = re.search(r"^Package:\s*(\S+)", read_text(desc), re.M)
        if match:
            return match.group(1)
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        try:
            with open(pyproject, "rb") as fh:
                name = tomllib.load(fh).get("project", {}).get("name")
            if name:
                return str(name)
        except (tomllib.TOMLDecodeError, OSError):
            pass
    return root.name


LEGACY_TRACKING = ["docs/tracking", "LEDGER.md", "docs/LEDGER.md", "docs/ledger.md", "docs/adr", "docs/decisions",
                   "ROADMAP.md", "docs/campaign", "memory-bank", "HANDOFF.md"]


def detect_default_branch(root: Path) -> str:
    """The branch work merges into, not merely the one checked out right now."""
    code, out = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if code == 0 and out:
        return out.split("/", 1)[-1]
    for name in ("main", "master"):
        if git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}")[0] == 0:
            return name
    code, out = git(root, "config", "--get", "init.defaultBranch")
    if code == 0 and out:
        return out
    code, out = git(root, "symbolic-ref", "--short", "HEAD")
    return out if code == 0 and out else "main"


def copy_bin(src: Path, tdir: Path) -> None:
    bindir = tdir / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / "track" / "track.py", bindir / "track.py")
    write_text(bindir / "track", read_text(src / "track" / "track"))
    (bindir / "track").chmod(0o755)
    write_text(bindir / "track.cmd", read_text(src / "track" / "track.cmd"), crlf=True)


def cmd_init(args) -> int:
    src = source_root()
    if not (src / "template").is_dir():
        raise TrackError("init must be run from a full copy of track (with its template/ folder), "
                         "not from a project's vendored tracking/bin/track.py")
    root = Path.cwd().resolve()
    tdir = (root / args.dir).resolve()
    rel = tdir.relative_to(root).as_posix()
    report: list[str] = []

    if args.update_bin:
        if not (tdir / "tracking.toml").exists():
            raise TrackError(f"no {rel}/tracking.toml here")
        copy_bin(src, tdir)
        print(f"updated {rel}/bin to track {VERSION}")
        return 0

    existing_mode = None
    if (tdir / "tracking.toml").exists():
        existing_mode = load_config(tdir).mode
    else:
        legacy = [p for p in LEGACY_TRACKING if (root / p).exists()]
        legacy += [p.relative_to(root).as_posix() for p in root.glob("docs/*/LEDGER.md")]
        if legacy:
            report.append(f"note: existing tracking found ({', '.join(legacy)}); to migrate it, "
                          "follow prompts/adopt-existing.md (`track normalize` helps)")
    mode = args.mode or existing_mode or "committed"
    git_repo = is_git_repo(root)
    if mode == "local" and not git_repo:
        raise TrackError("local mode needs a git repository")

    if args.hooks_only:
        install_hooks(root, tdir, mode, src, report)
        print("\n".join(report))
        return 0

    preset = PRESETS.get(args.preset or "", {})
    if args.preset and not preset:
        raise TrackError(f"unknown preset {args.preset!r} (known: {', '.join(PRESETS)})")
    default_branch = detect_default_branch(root) if git_repo else "main"
    values = {
        "tdir": rel, "name": args.name or detect_name(root), "mode": mode, "default_branch": default_branch,
        "check": preset.get("check", ""),
        "extra_types": ", ".join(json.dumps(t) for t in preset.get("extra_types", [])),
        "checklist": preset.get("checklist", ""),
    }

    tsrc = src / "template" / "tracking"
    for path in sorted(tsrc.rglob("*")):
        if path.is_dir():
            continue
        dest = tdir / path.relative_to(tsrc)
        if dest.exists() and not args.force:
            continue
        if dest.name in ("tracking.toml", "NOTES.md") and dest.exists():
            continue  # never overwrite configuration or hand-written notes, even with --force
        write_text(dest, render(read_text(path), values))
        report.append(f"wrote {dest.relative_to(root).as_posix()}")
    (tdir / "handoffs").mkdir(exist_ok=True)
    copy_bin(src, tdir)
    report.append(f"wrote {rel}/bin/ (track {VERSION})")

    block = render(read_text(src / "template" / "agents-block.md"), values)
    agents = root / "AGENTS.md"
    excludes = []
    if mode == "local":
        excludes.append(f"/{rel}/")
        if git_repo and is_tracked(root, agents):
            report.append("AGENTS.md is tracked by the team; not edited")
            target = root / "CLAUDE.local.md" if args.claude else None
            if target:
                report.append(f"{upsert_block(target, block)} CLAUDE.local.md (Claude Code reads it automatically)")
                excludes.append("/CLAUDE.local.md")
            report.append(f"For other agents, point them at {rel}/README.md")
        else:
            report.append(f"{upsert_block(agents, block)} AGENTS.md (kept out of git)")
            excludes.append("/AGENTS.md")
            if args.claude:
                claude = root / "CLAUDE.md"
                if git_repo and is_tracked(root, claude):
                    report.append("CLAUDE.md is tracked by the team; not edited (Claude reads AGENTS.md via CLAUDE.local.md)")
                    upsert_block(root / "CLAUDE.local.md", "<!-- track:start -->\n@AGENTS.md\n<!-- track:end -->")
                    excludes.append("/CLAUDE.local.md")
                elif not claude.exists():
                    write_text(claude, "@AGENTS.md\n")
                    excludes.append("/CLAUDE.md")
                    report.append("created CLAUDE.md (@AGENTS.md, kept out of git)")
        added = add_lines(git_dir_path(root, "info/exclude"), excludes)
        if added:
            report.append(f"added to .git/info/exclude: {' '.join(added)}")
        add_lines(git_dir_path(root, "info/attributes"), [f"{rel}/** text eol=lf", f"{rel}/bin/track.cmd text eol=crlf"])
    else:
        report.append(f"{upsert_block(agents, block)} AGENTS.md")
        if args.claude:
            claude = root / "CLAUDE.md"
            if not claude.exists():
                write_text(claude, "@AGENTS.md\n")
                report.append("created CLAUDE.md (@AGENTS.md)")
            elif "@AGENTS.md" not in read_text(claude):
                write_text(claude, read_text(claude).rstrip("\n") + "\n\n@AGENTS.md\n")
                report.append("added @AGENTS.md to CLAUDE.md")
        added = add_lines(root / ".gitattributes", [f"{rel}/** text eol=lf", f"{rel}/bin/track.cmd text eol=crlf"])
        if added:
            report.append("updated .gitattributes (LF for tracking files)")
        pr_template = root / ".github" / "pull_request_template.md"
        if not pr_template.exists():
            write_text(pr_template, render(read_text(src / "template" / "pull_request_template.md"), values))
            report.append("wrote .github/pull_request_template.md")
        if preset.get("buildignore"):
            added = add_lines(root / ".Rbuildignore", preset["buildignore"])
            if added:
                report.append(f"added to .Rbuildignore: {' '.join(added)}")
    if git_repo:
        git(root, "config", "commit.template", f"{rel}/gitmessage.txt")
        report.append(f"git config commit.template {rel}/gitmessage.txt")
    install_hooks(root, tdir, mode, src, report)
    project = Project(tdir)
    write_board(project)
    report.append(f"wrote {rel}/BOARD.md")
    print("\n".join(report))
    print(f"\nNext: fill in [git] check and [project] deliverables in {rel}/tracking.toml, "
          f"then `{rel}/bin/track new campaign \"<goal>\"` and `{rel}/bin/track sync`.")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="track", description=__doc__.split("\n\n")[1].replace("\n", " "))
    parser.add_argument("--version", action="version", version=f"track {VERSION}")
    parser.add_argument("--dir", help="tracking folder (default: found from here upwards)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("init", help="set up tracking in the current directory")
    p.add_argument("--mode", choices=["committed", "local"], help="committed (default) or local (kept out of git)")
    p.add_argument("--preset", help=f"project preset ({', '.join(PRESETS)})")
    p.add_argument("--name", help="project name (default: folder name)")
    p.add_argument("--claude", dest="claude", action="store_true", default=True, help="add Claude Code pointers (default)")
    p.add_argument("--no-claude", dest="claude", action="store_false", help="don't create or edit CLAUDE.md")
    p.add_argument("--force", action="store_true", help="overwrite template files (never tracking.toml)")
    p.add_argument("--hooks-only", action="store_true", help="only (re)install the git hooks")
    p.add_argument("--update-bin", action="store_true", help="only refresh the vendored tracking/bin/")
    p.add_argument("--dir", default=DEFAULT_DIR, help="tracking folder to create (default: tracking)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("new", help="create an item: track new issue \"Title\" [key=value ...]")
    p.add_argument("type", help="campaign, issue, decision or a declared type")
    p.add_argument("title")
    p.add_argument("fields", nargs="*", help="extra fields, e.g. type=bug severity=high waiting_on=user")
    p.add_argument("--campaign", help="CAMP-NN or CAMP-NN/Pn this item belongs to")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("set", help="set fields: track set ISSUE-0003 status=blocked | track set CAMP-01/P2 status=done")
    p.add_argument("id")
    p.add_argument("fields", nargs="*")
    p.add_argument("--unset", action="append", metavar="KEY", help="remove a field (repeatable)")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("close", help="close an item (stamps the closed date)")
    p.add_argument("id")
    p.add_argument("status", nargs="?", help="closed status (default: the first one, e.g. done)")
    p.add_argument("--by", help="the replacing item, for superseded")
    p.set_defaults(func=cmd_close)

    p = sub.add_parser("handoff", help="write an end-of-session handoff prefilled from git")
    p.add_argument("slug")
    p.add_argument("--agent", help="who is handing off, e.g. claude-code@laptop (or set TRACK_AGENT)")
    p.add_argument("--campaign", help="override the campaign field")
    p.set_defaults(func=cmd_handoff)

    p = sub.add_parser("status", help="short orientation for the start of a session")
    p.add_argument("--hook", action="store_true", help="never fail; print nothing without a tracking folder")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("board", help="regenerate BOARD.md")
    p.add_argument("--check", action="store_true", help="exit 1 if BOARD.md is out of date")
    p.set_defaults(func=cmd_board)

    p = sub.add_parser("lint", help="check the tracking files")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("sync", help="regenerate BOARD.md, then lint")
    p.add_argument("--strict", action="store_true")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("renumber", help="change an item's ID and update references")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--file", help="which file, when OLD is a duplicate")
    p.add_argument("--alias", action="store_true", help="keep OLD in the item's aliases")
    p.set_defaults(func=cmd_renumber)

    p = sub.add_parser("normalize", help="bring item files into the template's shape (file names, field order)")
    p.add_argument("--dry-run", action="store_true", help="only show what would change")
    p.add_argument("--rename", action="append", metavar="OLD=NEW", help="rename a field, e.g. started=opened")
    p.add_argument("--drop", action="append", metavar="KEY", help="remove a field")
    p.set_defaults(func=cmd_normalize)

    p = sub.add_parser("commit-check", help="check a commit message file (git commit-msg hook)")
    p.add_argument("file")
    p.set_defaults(func=cmd_commit_check)

    p = sub.add_parser("pr-check", help="check a pull request title and body")
    p.add_argument("--title", default="")
    p.add_argument("--body")
    p.add_argument("--body-file")
    p.set_defaults(func=cmd_pr_check)

    p = sub.add_parser("precommit", help="checks for the git pre-commit hook")
    p.set_defaults(func=cmd_precommit)

    p = sub.add_parser("guard", help="check an agent's shell command for AI attribution (stdin; exit 2 blocks)")
    p.set_defaults(func=cmd_guard)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except TrackError as exc:
        print(f"track: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
