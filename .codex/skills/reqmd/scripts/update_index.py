#!/usr/bin/env python3
"""Synchronize ReqMd sections and derived usage links."""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("ReqMd requires PyYAML. Install with python -m pip install PyYAML")


ID_HEADING_RE = re.compile(r"^(#{1,6})\s+\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING_RE = re.compile(r"^#{1,6}\s+")
LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")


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
    heading_line: int = 1
    link_lines: dict[tuple[Path, str], int] = field(default_factory=dict)
    attribute_keys: set[str] = field(default_factory=set)


def index_path(doc: Path, target: str) -> Path:
    base = target_base(target)
    return (doc.parent / (base if base.endswith(".md") else base + ".md")).resolve()


class AttributeLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if key in seen:
                raise ValueError(f"duplicate YAML key {key!r}")
            seen.add(key)
        return super().construct_mapping(node, deep)


def collect_requirements(doc: Path, errors: list[str]) -> list[Requirement]:
    found = []
    current = None
    allow_attributes = False
    seen: dict[str, int] = {}
    body = []
    first_line = 0

    def flush_body():
        if current and body:
            # Preserve offsets across multiline inline code.
            text = INLINE_CODE.sub(lambda m: " " * len(m[0]), " ".join(body))
            row, offset = 0, 0
            for match in LINK_RE.finditer(text):
                while offset + len(body[row]) < match.start():
                    offset += len(body[row]) + 1
                    row += 1
                line = first_line + row
                label, target = match.groups()
                if not (is_helper_target(target) or is_identifier_target(target)):
                    continue
                link = (index_path(doc, target), label)
                current.link_lines.setdefault(link, line)
                if "#" in target and target.partition("#")[2] != anchor(label):
                    errors.append(f"ERROR: {doc}:{line}: label {label} disagrees with {target}")
                if is_helper_target(target):
                    if not label.startswith("=") and not re.fullmatch(r"[a-z][a-z0-9_]*", label):
                        errors.append(f"ERROR: {doc}:{line}: invalid helper name '{label}'")
                    current.helpers.add(link)
                elif is_identifier_target(target):
                    current.references.add(link)
        body.clear()

    lines = iter(enumerate(read_text(doc).splitlines(), 1))
    for number, line in lines:
        if not line.strip():
            flush_body()
            continue
        if not body and line.startswith(("    ", "\t")):
            allow_attributes = False
            continue
        fence = FENCE_RE.match(line)
        if fence:
            flush_body()
            marker, info = fence.groups()
            content = []
            for _, inner in lines:
                if re.fullmatch(r"\s*" + marker[0] + "{" + str(len(marker)) + r",}\s*", inner):
                    break
                content.append(inner)
            else:
                errors.append(f"ERROR: {doc}:{number}: unclosed code fence")
            if current and info.strip().lower() in ("yaml", "yml"):
                if not allow_attributes:
                    errors.append(f"ERROR: {doc}:{number}: YAML allowed once immediately after heading")
                try:
                    data = yaml.load("\n".join(content), Loader=AttributeLoader)
                    if not isinstance(data, dict):
                        raise ValueError("expected a YAML mapping")
                    current.attribute_keys.update(map(str, data))
                except (yaml.YAMLError, TypeError, ValueError) as exc:
                    errors.append(f"ERROR: {doc}:{number}: invalid YAML: {exc}")
            allow_attributes = False
            continue
        allow_attributes = False
        if HEADING_RE.match(line):
            flush_body()
            current = None
            fragment = unique_anchor(heading_text(line), seen)
            match = ID_HEADING_RE.match(line)
            if match and (is_identifier_target(match[3]) or Path(target_base(match[3])).name == "@.md"):
                if match[3] != "@":
                    errors.append(f"ERROR: {doc}:{number}: requirement definition must use local (@)")
                    continue
                if not re.fullmatch(r"[A-Z][A-Z0-9_]*", match[2]):
                    errors.append(f"ERROR: {doc}:{number}: invalid identifier name {match[2]}")
                    continue
                current = Requirement(doc, match[2], f"{doc.name}#{fragment}", heading_line=number)
                allow_attributes = True
                found.append(current)
        elif current:
            if not body:
                first_line = number
            body.append(line)
    flush_body()
    return found


def scan(root: Path, errors: list[str], scope: Path | None = None, *, parsed=None) -> dict[tuple[Path, str], Requirement]:
    scope = scope or root
    requirements = {}
    anchors = {}

    def register(index, name, source):
        key = (index, anchor(name))
        previous = anchors.setdefault(key, name)
        if index.is_relative_to(scope) and (previous != name or not key[1]):
            errors.append(f"ERROR: {source}: invalid or conflicting anchor in {index}: {previous}, {name}")

    for doc in sorted(root.rglob("*.md")):
        diagnostics = errors if doc.is_relative_to(scope) else []
        if not doc.resolve().is_relative_to(root):
            diagnostics.append(f"ERROR: outside root: {doc}")
            continue
        if doc.name == "=.md":
            for name in re.findall(r"^##[ \t]+(.+)$", read_text(doc), re.M):
                register(doc, LINK_RE.sub(r"\1", name).strip(), doc)
        elif doc.name != "@.md":
            if parsed is None:
                entries = collect_requirements(doc, diagnostics)
            else:
                # The language server invalidates this cache when overlay text changes.
                if doc not in parsed:
                    issues = []
                    parsed[doc] = (collect_requirements(doc, issues), issues)
                entries, issues = parsed[doc]
                diagnostics.extend(issues)
            for req in entries:
                key = (doc.parent / "@.md", req.req_id)
                if key in requirements:
                    diagnostics.append(f"ERROR: {doc}:{req.heading_line}: duplicate identifier {req.req_id} (also {requirements[key].path})")
                requirements[key] = req
    for req in requirements.values():
        for index, name in sorted(req.helpers):
            if not index.is_relative_to(root) or not index.parent.is_dir():
                if req.path.is_relative_to(scope):
                    errors.append(f"ERROR: {req.path}:{req.link_lines[index, name]}: invalid helper path {index}")
            else:
                register(index, name, req.path)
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


def stale_usage_lines(path: Path, requirements: dict) -> set[int]:
    """Only standalone usage links owned by a still-defined requirement are derived."""
    obsolete = set()
    section = None
    for number, line in enumerate(read_text(path).splitlines(), 1):
        if HEADING_RE.match(line):
            section = heading_text(line) if line.startswith("## ") else None
            continue
        if not section or not re.match(r"^\s*[-*+]\s+", line):
            continue
        match = LINK_RE.fullmatch(line.strip()[1:].strip())
        if not match:
            continue
        label, target = match.groups()
        if "#" in target and target.partition("#")[2] != anchor(label):
            continue  # Ambiguous destination needs review, not automatic removal.
        here = (path, section)
        there = (index_path(path, target), label)
        if path.name == "@.md" and is_helper_target(target):
            owner, helper = here, there
        elif path.name == "=.md" and is_identifier_target(target):
            owner, helper = there, here
        else:
            continue
        if owner in requirements and helper not in requirements[owner].helpers:
            obsolete.add(number)
    return obsolete


def update(root: Path) -> list[str]:
    root = root.resolve()
    errors = []
    requirements = scan(root, errors)
    if errors:
        raise ValueError("\n".join(errors))
    changes = []
    for index in root.rglob("*.md"):
        if index.name not in {"@.md", "=.md"}:
            continue
        stale = stale_usage_lines(index, requirements)
        if stale:
            lines = read_text(index).splitlines(keepends=True)
            write_text(index, "".join(line for n, line in enumerate(lines, 1) if n not in stale))
            changes.append(f"updated {index}")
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
    parser = argparse.ArgumentParser(description="Synchronize ReqMd sections and derived usage links")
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
