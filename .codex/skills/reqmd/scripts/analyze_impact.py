#!/usr/bin/env python3
"""Report ReqMd impact links from existing index files only."""

from __future__ import annotations

import argparse
import re
from collections import deque
from pathlib import Path

from update_index import index_path


LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def slug(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip())
    return re.sub(r"-+", "-", text)


def markdown_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.md") if p.is_file())


def is_index(path: Path) -> bool:
    return path.name in {"@.md", "=.md"}


def index_kind(path: Path) -> str | None:
    if path.name == "@.md":
        return "@"
    if path.name == "=.md":
        return "="
    return None


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def iter_index_sections(path: Path, text: str | None = None):
    kind = index_kind(path)
    current_label: str | None = None
    current_slug: str | None = None
    links: list[tuple[str, str]] = []

    if text is None:
        text = read_text(path)
    for line in text.splitlines():
        if line.startswith("## "):
            if current_label is not None and current_slug is not None:
                yield current_label, current_slug, links
            links = []
            current_label = None
            current_slug = None
            if kind == "@":
                m = re.match(r"^##\s+\[([^\]]+)\]\([^)]+\)", line)
                if m:
                    current_label = m.group(1)
                    current_slug = slug(current_label)
            elif kind == "=":
                m = re.match(r"^##\s+(.+?)\s*$", line)
                if m:
                    label = LINK_RE.sub(lambda link: link.group(1), m.group(1)).strip()
                    current_label = label
                    current_slug = slug(label)
            continue
        if current_label is not None:
            for match in LINK_RE.finditer(line):
                links.append((match.group(1), match.group(2)))

    if current_label is not None and current_slug is not None:
        yield current_label, current_slug, links


def collect_indexes(root: Path):
    sections = []
    for path in markdown_files(root):
        if not is_index(path):
            continue
        for label, section_slug, links in iter_index_sections(path):
            sections.append(
                {
                    "path": path,
                    "kind": index_kind(path),
                    "label": label,
                    "slug": section_slug,
                    "links": links,
                }
            )
    return sections


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze ReqMd impact from indexes")
    parser.add_argument("root", help="Requirement root to scan")
    parser.add_argument("terms", nargs="+", help="Names or root-relative index fragments such as sys/=#signal")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    sections = collect_indexes(root)
    def display(key):
        return f"{rel(key[0], root)}#{key[1]}"

    nodes = {(s["path"], s["slug"]): s for s in sections}
    selected = set()
    for term in args.terms:
        if "#" in term:
            base, fragment = term.split("#", 1)
            candidates = {(index_path(root / "query", base), fragment)} & nodes.keys()
        else:
            candidates = {key for key, s in nodes.items() if term in (s["label"], s["slug"])}
        if len(candidates) != 1:
            print(f"Ambiguous: {term}; select a path:" if candidates else f"Unknown: {term}")
            for key in sorted(candidates):
                print(display(key))
            return 2
        selected.update(candidates)

    graph = {key: set() for key in nodes}
    broken = set()
    for key, section in nodes.items():
        for label, dest in section["links"]:
            other = (index_path(key[0], dest), dest.partition("#")[2])
            if other not in nodes or nodes[other]["label"] != label:
                broken.add((key, dest))
                continue
            graph[key].add(other)
            graph[other].add(key)

    for start in sorted(selected):
        print(f"source: {display(start)}")
        distance = {start: 0}
        queue = deque([start])
        while queue:
            here = queue.popleft()
            for other in sorted(graph[here]):
                if other in distance:
                    continue
                depth = distance[other] = distance[here] + 1
                queue.append(other)
                kind = "direct" if depth == 1 else "indirect"
                print(f"confirmed {kind} depth={depth}: {display(other)} via {display(here)}")
        for key, dest in sorted(broken):
            if key in distance:
                print(f"review needed: {display(key)} -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
