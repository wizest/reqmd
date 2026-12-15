#!/usr/bin/env python3
"""Add missing ReqMd index sections."""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import Path


ID_HEADING_RE = re.compile(r"^(#{1,6})\s+\[([A-Z][A-Z0-9_]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING_RE = re.compile(r"^#{1,6}\s+")
LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
FENCE_RE = re.compile(r"^\s*```")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def heading_text(line: str) -> str:
    body = re.sub(r"^#{1,6}\s+", "", line).strip()
    return LINK_RE.sub(lambda m: m.group(1), body)


def anchor(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip())
    return re.sub(r"-+", "-", text)


def unique_anchor(text: str, seen: dict[str, int]) -> str:
    base = anchor(text)
    count = seen.get(base, 0)
    seen[base] = count + 1
    if count == 0:
        return base
    return f"{base}-{count}"


def target_base(target: str) -> str:
    return target.split("#", 1)[0].strip()


def is_identifier_target(target: str) -> bool:
    base = target_base(target)
    if base == "@" or base.endswith("/@"):
        return True
    if base == "@.md" or base.endswith("/@.md"):
        return "#" in target
    return False


def is_helper_target(target: str) -> bool:
    base = target_base(target)
    if base == "=" or base.endswith("/="):
        return True
    if base == "=.md" or base.endswith("/=.md"):
        return "#" in target
    return False


def iter_links(line: str):
    for match in LINK_RE.finditer(line):
        yield match.group(1), match.group(2)


@dataclass
class Requirement:
    path: Path
    req_id: str
    source: str
    helpers: set[tuple[Path, str]] = field(default_factory=set)
    references: set[tuple[Path, str]] = field(default_factory=set)


def index_path(doc: Path, target: str) -> Path:
    base = target_base(target)
    return (doc.parent / (base if base.endswith(".md") else base + ".md")).resolve()


def collect_requirements(doc: Path) -> list[Requirement]:
    found = []
    current = None
    in_fence = False
    seen: dict[str, int] = {}
    for line in read_text(doc).splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if HEADING_RE.match(line):
            current = None
            fragment = unique_anchor(heading_text(line), seen)
            match = ID_HEADING_RE.match(line)
            if match and is_identifier_target(match[3]):
                current = Requirement(doc, match[2], f"{doc.name}#{fragment}")
                found.append(current)
        elif current:
            for label, target in iter_links(line):
                if is_helper_target(target):
                    current.helpers.add((index_path(doc, target), label))
                elif is_identifier_target(target):
                    current.references.add((index_path(doc, target), label))
    return found


def scan(root: Path, errors: list[str]) -> dict[tuple[Path, str], Requirement]:
    requirements = {}
    anchors = {}

    def register(index, name):
        key = (index, anchor(name))
        previous = anchors.setdefault(key, name)
        if previous != name or not key[1]:
            errors.append(f"ERROR: {index}: invalid or conflicting anchor: {previous}, {name}")

    for doc in sorted(root.rglob("*.md")):
        if not doc.resolve().is_relative_to(root):
            errors.append(f"ERROR: outside root: {doc}")
            continue
        if doc.name == "=.md":
            for name in re.findall(r"^##[ \t]+(.+)$", read_text(doc), re.M):
                register(doc, LINK_RE.sub(r"\1", name).strip())
        elif doc.name != "@.md":
            for req in collect_requirements(doc):
                key = (doc.parent / "@.md", req.req_id)
                if key in requirements:
                    errors.append(f"ERROR: {doc}: duplicate identifier {req.req_id} (also {requirements[key].path})")
                requirements[key] = req
    for req in requirements.values():
        for index, name in sorted(req.helpers):
            if not index.is_relative_to(root) or not index.parent.is_dir():
                errors.append(f"ERROR: {req.path}: invalid helper path {index}")
            else:
                register(index, name)
    return requirements


def link_target(source: Path, index: Path, name: str) -> str:
    base = Path(os.path.relpath(index.with_suffix(""), source.parent)).as_posix()
    return f"{base}#{anchor(name)}"


def ensure_section(index: Path, kind: str, name: str, source: str) -> bool:
    if index.exists():
        text = read_text(index)
    else:
        title = "Identifier Index" if kind == "@" else "Helper Index"
        text = f"# {title}\n"

    if kind == "@":
        heading_re = re.compile(rf"^##\s+\[{re.escape(name)}\]\([^)]+\)[ \t]*$", re.MULTILINE)
        heading = f"## [{name}]({source})"
    else:
        heading_re = re.compile(
            rf"^##\s+(?:\[{re.escape(name)}\]\([^)]+\)|{re.escape(name)})[ \t]*$",
            re.MULTILINE,
        )
        heading = f"## {name}"
    changed = False

    match = heading_re.search(text)
    if not match:
        block = f"\n\n{heading}\n\n"
        text = text.rstrip() + block
        changed = True
    else:
        old_heading = match.group(0)
        if old_heading != heading:
            text = text[: match.start()] + heading + text[match.end() :]
            changed = True

    if changed:
        write_text(index, text.rstrip() + "\n")
    return changed


def ensure_section_link(index: Path, section_name: str, label: str, target: str) -> bool:
    if not index.exists():
        return False

    text = read_text(index)
    heading_re = re.compile(
        rf"^##\s+(?:\[{re.escape(section_name)}\]\([^)]+\)|{re.escape(section_name)})[ \t]*$",
        re.MULTILINE,
    )
    match = heading_re.search(text)
    if not match:
        return False

    link_line = f"- [{label}]({target})"
    next_heading = re.search(r"^##\s+", text[match.end() :], re.MULTILINE)
    section_end = match.end() + next_heading.start() if next_heading else len(text)
    section = text[match.end() : section_end]
    for existing, dest in iter_links(section):
        if existing == label and index_path(index, dest) == index_path(index, target):
            return False

    insert_at = section_end
    while insert_at > match.end() and text[insert_at - 1] in "\r\n":
        insert_at -= 1
    suffix = text[section_end:].lstrip("\r\n")
    separator = "\n\n" if suffix else "\n"
    new_text = text[:insert_at].rstrip() + "\n" + link_line + separator + suffix
    write_text(index, new_text.rstrip() + "\n")
    return True


def update(root: Path) -> list[str]:
    root = root.resolve()
    errors = []
    requirements = scan(root, errors)
    if errors:
        raise ValueError("\n".join(errors))
    changes = []
    for (ids, name), req in requirements.items():
        if ensure_section(ids, "@", name, req.source):
            changes.append(f"updated {ids}")
        for helpers, helper in sorted(req.helpers):
            if ensure_section(helpers, "=", helper, ""):
                changes.append(f"updated {helpers}")
            if ensure_section_link(ids, name, helper, link_target(ids, helpers, helper)):
                changes.append(f"updated {ids}")
            if ensure_section_link(helpers, helper, name, link_target(helpers, ids, name)):
                changes.append(f"updated {helpers}")
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description="Add missing ReqMd index sections")
    parser.add_argument("root", nargs="?", default=".", help="Requirement root to update")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    try:
        changes = update(root)
    except ValueError as exc:
        print(exc)
        return 1
    if changes:
        for item in sorted(set(changes)):
            print(item)
    else:
        print("No index changes needed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
