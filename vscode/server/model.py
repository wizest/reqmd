"""A versioned Markdown overlay. All core writes are confined to disposable copies."""

from __future__ import annotations

import fnmatch
import os
import re
import shutil
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from urllib.request import url2pathname

from analyze_impact import iter_index_sections, is_index
from compare_relations import relations
from move_requirement import blocks, move
from repair_index_links import repair_file
from reqmd_core import graph_for, traverse
from update_index import (
    INLINE_CODE,
    LINK_RE,
    anchor,
    index_path,
    target_base,
    update,
    read_text,
    link_target,
    ensure_section_link,
)
from validate_reqmd import collect_index_sections, validate


def local(uri):
    parsed = urlparse(uri)
    if parsed.scheme != "file" or parsed.netloc not in ("", "localhost"):
        raise ValueError("Only local file URIs are supported")
    return Path(url2pathname(parsed.path)).resolve()


def units(s):
    return len(s.encode("utf-16-le")) // 2


def position(row, col):
    return dict(line=row, character=col)


def span(row, line, a=0, b=None):
    return dict(
        start=position(row, units(line[:a])), end=position(row, units(line[:b]))
    )


def full(text):
    lines = text.split("\n")
    return dict(start=position(0, 0), end=position(len(lines) - 1, units(lines[-1])))


def offset(text, pos):
    lines = text.split("\n")
    n = pos["line"]
    size = pos["character"] * 2
    return sum(len(line) + 1 for line in lines[:n]) + len(
        lines[n].encode("utf-16-le")[:size].decode("utf-16-le")
    )


def keystr(key):
    return key[0].as_posix() + "#" + key[1]


@dataclass
class Hit:
    path: Path
    key: tuple
    name: str
    row: int
    start: int
    end: int
    first: int
    last: int
    role: str
    depth: int = 0


def parse(path, text, root):
    """Source spans use Python offsets until converted to UTF-16 at the protocol boundary."""
    lines = text.split("\n")
    protected = set()
    for start, end, kind in blocks(text):
        if kind == "code":
            first = text.count("\n", 0, start)
            protected.update(range(first, first + len(text[start:end].splitlines())))
    # Match the CLI's paragraph-wide inline code spans, retaining source columns.
    visible = lines.copy()
    first = 0
    for n in range(len(lines) + 1):
        if (
            n == len(lines)
            or n in protected
            or not lines[n].strip()
            or re.match(r"^#{1,6}\s+", lines[n])
        ):
            if first < n:
                paragraph = " ".join(lines[first:n])
                masked = INLINE_CODE.sub(lambda m: " " * len(m[0]), paragraph)
                pos = 0
                for row in range(first, n):
                    visible[row] = masked[pos : pos + len(lines[row])]
                    pos += len(lines[row]) + 1
            first = n + 1
    hits = []
    active = False
    index = is_index(path)
    for n, line in enumerate(lines):
        if n in protected:
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)", line)
        if heading:
            active = False
            depth = len(heading[1])
            match = LINK_RE.match(line, heading.start(2))
            if index and depth == 2:
                name = match[1] if match else heading[2].strip()
                a = match.start(1) if match else heading.start(2)
                hits.append(
                    Hit(
                        path,
                        (path, anchor(name)),
                        name,
                        n,
                        a,
                        a + len(name),
                        0,
                        len(line),
                        "index",
                        depth,
                    )
                )
                active = True
            elif not index and match and match[2] == "@":
                hits.append(
                    Hit(
                        path,
                        (path.parent / "@.md", anchor(match[1])),
                        match[1],
                        n,
                        match.start(1),
                        match.end(1),
                        0,
                        len(line),
                        "source",
                        depth,
                    )
                )
                active = True
            continue
        if not active:
            continue
        clean = visible[n]
        for m in LINK_RE.finditer(clean):
            if Path(target_base(m[2])).name not in ("@", "=", "@.md", "=.md"):
                continue
            if "#" in m[2] and m[2].partition("#")[2] != anchor(m[1]):
                continue
            dest = index_path(root / path, m[2])
            if dest.is_relative_to(root):
                hits.append(
                    Hit(
                        path,
                        (dest.relative_to(root), anchor(m[1])),
                        m[1],
                        n,
                        m.start(1),
                        m.end(1),
                        m.start(),
                        m.end(),
                        "link",
                    )
                )
    sections = []
    if index:
        for name, slug, links in iter_index_sections(path, text):
            sections.append(dict(path=root / path, slug=slug, label=name, links=links))
    return lines, hits, sections


class Project:
    def __init__(self, root, options):
        self.root, self.options = root, options
        self.temp = TemporaryDirectory()
        self.stage = Path(self.temp.name).resolve()
        self.text, self.parsed, self.versions = {}, {}, {}
        self.sources, self.index, self.graph = {}, {}, {}
        self.cache = {}
        self.refs = defaultdict(list)
        self.excludes = [
            ".git",
            ".codex",
            "node_modules",
            ".venv",
            "__pycache__",
            ".vscode-test",
            *options.get("exclude", []),
        ]
        self.conflicts = set()
        self.dirty = True

    def allowed(self, path):
        return not any(
            fnmatch.fnmatch(path.as_posix(), pattern) or pattern in path.parts
            for pattern in self.excludes
        )

    def load(self):
        for folder, dirs, files in os.walk(self.root):
            base = Path(folder).relative_to(self.root)
            dirs[:] = [
                d
                for d in dirs
                if self.allowed(base / d) and not (Path(folder) / d).is_symlink()
            ]
            for name in files:
                if name.endswith(".md"):
                    self.reload(base / name)

    def path(self, uri):
        absolute = local(uri)
        if not absolute.is_relative_to(self.root):
            raise ValueError("Document outside ReqMd scope")
        path = absolute.relative_to(self.root)
        if path.suffix != ".md" or not self.allowed(path):
            raise ValueError("Document outside ReqMd scope")
        return path

    def reload(self, path):
        file = self.root / path
        if path in self.versions or not self.allowed(path) or file.is_symlink():
            return
        if file.is_file():
            try:
                self.put(path, read_text(file))
            except (OSError, UnicodeError):
                return
        else:
            self.cache.pop(self.stage / path, None)
            self.text.pop(path, None)
            self.parsed.pop(path, None)
            (self.stage / path).unlink(missing_ok=True)
            self.dirty = True

    def put(self, path, text):
        text = text.replace("\r\n", "\n")
        if self.text.get(path) == text:
            return
        self.text[path] = text
        file = self.stage / path
        self.cache.pop(file, None)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        self.parsed[path] = parse(path, text, self.stage)
        self.dirty = True

    def build(self):
        if not self.dirty:
            return
        self.refs.clear()
        self.sources.clear()
        self.index.clear()
        sections = []
        for lines, hits, entries in self.parsed.values():
            sections.extend(entries)
            for hit in hits:
                self.refs[hit.key].append(hit)
                if hit.role == "source":
                    self.sources[hit.key] = hit
                elif hit.role == "index":
                    self.index[hit.key] = hit
        # Duplicate definitions must never pick the last file scanned.
        self.conflicts = {
            key
            for key, hits in self.refs.items()
            if sum(h.role == "source" for h in hits) > 1
            or sum(h.role == "index" for h in hits) > 1
            or len({h.name for h in hits}) > 1
        }
        for key in self.conflicts:
            self.sources.pop(key, None)
            self.index.pop(key, None)
        graph, _ = graph_for(sections)

        def relative(key):
            return (key[0].relative_to(self.stage), key[1])

        self.graph = {
            relative(k): {relative(v) for v in vs} - self.conflicts
            for k, vs in graph.items()
            if relative(k) not in self.conflicts
        }
        self.dirty = False

    def uri(self, path):
        return (self.root / path).as_uri()

    def location(self, h):
        line = self.parsed[h.path][0][h.row]
        return dict(uri=self.uri(h.path), range=span(h.row, line, h.start, h.end))

    def at(self, path, pos):
        row, col = pos["line"], pos["character"]
        lines, hits, _ = self.parsed[path]
        return next(
            (
                h
                for h in hits
                if h.row == row
                and units(lines[row][: h.first]) <= col <= units(lines[row][: h.last])
            ),
            None,
        )

    def title(self, h):
        line = self.parsed[h.path][0][h.row]
        return LINK_RE.sub("", line).lstrip("# ").strip() if h.role == "source" else ""

    def nodes(self, include_conflicts=False):
        entries = self.index | self.sources
        # MCP can explain why a path-qualified lookup is blocked.
        if include_conflicts:
            for key in sorted(self.conflicts):
                entries[key] = self.refs[key][0]
        return [
            dict(
                id=keystr(k),
                conflict=k in self.conflicts,
                label=h.name,
                title=self.title(h),
                kind="identifier" if k[0].name == "@.md" else "helper",
                path=k[0].parent.as_posix(),
                location=self.location(h),
                neighbors=sorted(map(keystr, self.graph.get(k, ()))),
            )
            for k, h in entries.items()
        ]

    def diagnostics(self):
        result = defaultdict(list)
        self.build()
        errors, warnings = validate(self.stage, parsed=self.cache)
        patterns = [
            "invalid identifier",
            "invalid helper (name|section)",
            "definition must|list link|invalid helper path|malformed .*heading",
            "must include fragment",
            "fragment|target index|expected source|disagrees|unknown identifier",
            "index files must not contain YAML",
            "duplicate index|conflicting anchor",
            "duplicate identifier",
            "YAML|code fence",
            "missing identifier section|missing link",
        ]
        aliases = {path.as_posix(): path for path in self.text}
        for severity, messages in [(1, errors), (2, warnings)]:
            for raw in messages:
                msg = re.sub(r"^(ERROR|REPAIRABLE|REVIEW): ", "", raw)
                msg = msg.replace(str(self.stage) + os.sep, "").replace("\\", "/")
                loc, _, detail = msg.partition(":")
                file, _, fragment = (
                    loc.rpartition("#")
                    if "#" in loc and loc not in aliases
                    else (loc, "", "")
                )
                path = aliases.get(file)
                if path is None and fragment:
                    # Both indexes may be missing. Prefer a real source heading
                    # from either end, even when duplicate definitions exist.
                    keys = [(Path(file), fragment)]
                    other = re.search(r"missing link to (.+)#([^\s]+)", detail)
                    if other:
                        keys.append((Path(other[1]), other[2]))
                    for key in keys:
                        hit = next(
                            (h for h in self.refs.get(key, ()) if h.role == "source"),
                            None,
                        )
                        if hit:
                            path = hit.path
                            detail = f"{hit.row + 1}: {detail}"
                            break
                if path is None:
                    raise ValueError(f"Cannot locate ReqMd diagnostic: {msg}")
                lines, hits, _ = self.parsed[path]
                numbered = re.match(r"(\d+):", detail)
                row = int(numbered[1]) - 1 if numbered else 0
                if not numbered:
                    hit = next(
                        (
                            h
                            for h in reversed(hits)
                            if (fragment and h.key == (path, fragment))
                            or (
                                not fragment
                                and re.search(
                                    r"(?<!\w)" + re.escape(h.name) + r"(?!\w)", detail
                                )
                            )
                        ),
                        None,
                    )
                    if hit:
                        row = hit.row
                row = min(max(row, 0), len(lines) - 1)
                code = next(
                    (
                        i
                        for i, pattern in enumerate(patterns, 1)
                        if re.search(pattern, detail, re.I)
                    ),
                    11,
                )
                result[path].append(
                    dict(
                        range=span(row, lines[row]),
                        severity=severity,
                        code=f"REQMD{code:03}",
                        source="ReqMd",
                        data=dict(
                            category=raw.partition(":")[0]
                            if severity == 1
                            else "WARNING"
                        ),
                        message=msg,
                    )
                )
        return result

    def summary(self, results):
        counts = dict(ERROR=0, REPAIRABLE=0, REVIEW=0, WARNING=0)
        for diagnostics in results.values():
            for diagnostic in diagnostics:
                category = diagnostic["data"]["category"]
                counts[category if category in counts else "ERROR"] += 1
        if counts["ERROR"] or counts["REVIEW"]:
            action = "review"
        elif counts["REPAIRABLE"]:
            action = "preview_indexes"
        elif not self.sources:
            action = "check_scope"
        elif counts["WARNING"]:
            action = "check_warnings"
        else:
            action = "none"
        return dict(
            documents=len(self.text),
            requirements=len(self.sources),
            errors=counts["ERROR"] + counts["REPAIRABLE"] + counts["REVIEW"],
            warnings=counts["WARNING"],
            repairable=counts["REPAIRABLE"],
            review=counts["REVIEW"],
            nextAction=action,
            semanticReview="not_assessed",
        )

    def change_relation(self, stage, params):
        keys = {keystr(k): k for k in self.index}
        a, b = (keys[x] for x in params["relation"])
        if a == b or a[0].name != b[0].name:
            raise ValueError(
                "Only distinct nodes of the same kind support manual links"
            )
        if not params["remove"]:
            if b not in self.graph.get(a, set()):
                name = self.index[b].name
                ensure_section_link(
                    stage / a[0],
                    self.index[a].name,
                    name,
                    link_target(stage / a[0], stage / b[0], name),
                )
            return
        for source, dest in ((a, b), (b, a)):
            path = stage / source[0]
            current = None
            kept = []
            for line in read_text(path).splitlines(keepends=True):
                if line.startswith("## "):
                    current = anchor(LINK_RE.sub(r"\1", line[3:].strip()))
                link = re.fullmatch(r"\s*[-*+]\s+(.+?)\s*", line)
                m = LINK_RE.fullmatch(link[1]) if link else None
                if (
                    current == source[1]
                    and m
                    and m[1] == self.index[dest].name
                    and index_path(path, m[2]) == stage / dest[0]
                ):
                    continue
                kept.append(line)
            path.write_text("".join(kept), encoding="utf-8")

    def preview(self, params):
        with TemporaryDirectory() as tmp:
            stage = Path(tmp).resolve()
            shutil.copytree(self.stage, stage, dirs_exist_ok=True)
            if "relation" in params:
                self.change_relation(stage, params)
            elif "selector" in params:
                dest = (stage / params["destination"]).resolve()
                if not dest.is_relative_to(stage):
                    raise ValueError("Invalid destination")
                move(stage, params["selector"], dest)
            else:
                update(stage)
                sections = collect_index_sections(stage)
                for file in sections:
                    repair_file(file, stage, sections)
            changes = []
            for file in sorted(stage.rglob("*.md")):
                path = file.relative_to(stage)
                after = read_text(file)
                if self.text.get(path) != after:
                    changes.append(
                        dict(
                            uri=self.uri(path), before=self.text.get(path), after=after
                        )
                    )
            return changes

    def baseline(self, revision):
        def git(*args):
            result = subprocess.run(
                ["git", *args], cwd=self.root, capture_output=True, timeout=20
            )
            if result.returncode:
                raise ValueError(result.stderr.decode(errors="replace"))
            return result.stdout

        rev = (
            git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
            .decode()
            .strip()
        )
        previous = {}
        for entry in git("ls-tree", "-rz", rev, "--", ".").split(b"\0"):
            if not entry:
                continue
            meta, raw = entry.split(b"\t", 1)
            path = Path(os.fsdecode(raw))
            if path.suffix == ".md" and self.allowed(path):
                previous[path] = meta.split()[2].decode()
        changes, seeds, old_graph, indexes = [], set(), [], []
        # Read all baseline objects with one Git process even for large projects.
        previous = dict(sorted(previous.items(), key=lambda pair: pair[0].as_posix()))
        batch = subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=self.root,
            input="".join(oid + "\n" for oid in previous.values()).encode(),
            capture_output=True,
            timeout=60,
            check=True,
        ).stdout
        cursor = 0
        for path in sorted(
            previous.keys() | self.text.keys(), key=lambda p: p.as_posix()
        ):
            old = None
            if path in previous:
                header = batch.index(b"\n", cursor)
                size = int(batch[cursor:header].split()[-1])
                cursor = header + size + 2
                old = (
                    batch[header + 1 : cursor - 1]
                    .decode("utf-8-sig")
                    .replace("\r\n", "\n")
                )
            new = self.text.get(path)
            if old is not None and is_index(path):
                indexes.append((self.stage / path, old))
            prior = parse(path, old or "", self.stage)
            old_graph.extend(prior[2])
            if new == old:
                continue
            kind = "added" if old is None else "deleted" if new is None else "modified"
            changes.append(dict(path=path.as_posix(), kind=kind))

            def parts(parsed):
                lines, hits, _ = parsed
                heads = [h for h in hits if h.role != "link"]
                return {
                    h.key: lines[
                        h.row : heads[i + 1].row if i + 1 < len(heads) else None
                    ]
                    for i, h in enumerate(heads)
                }

            left = parts(prior)
            right = parts(self.parsed.get(path, ([], [], [])))
            seeds.update(
                k for k in left.keys() | right.keys() if left.get(k) != right.get(k)
            )
        graph = {k: set(v) for k, v in self.graph.items()}
        old, _ = graph_for(old_graph)
        for (p, slug), vs in old.items():
            graph.setdefault((p.relative_to(self.stage), slug), set()).update(
                (v.relative_to(self.stage), s) for v, s in vs
            )
        impact = {keystr(k): 0 for k in seeds}
        for _, key, depth in traverse(graph, seeds):
            impact[keystr(key)] = depth
        now = [(self.stage / p, t) for p, t in self.text.items() if is_index(p)]
        missing = relations(indexes, self.stage) - relations(now, self.stage)
        lost = [
            f"{p.relative_to(self.stage)} [{a}] ↔ {q.relative_to(self.stage)} [{b}]"
            for (p, a), (q, b) in sorted(missing)
        ]
        return dict(changes=changes, impact=impact, lost=lost)
