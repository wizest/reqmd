#!/usr/bin/env python3
"""Validate ReqMd requirement documents and indexes."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from compare_relations import removed_relations
from update_index import index_path, scan, stale_usage_lines


ID_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
HELPER_RE = re.compile(r"^[a-z][a-z0-9_]*$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def slug(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text.strip())
    text = re.sub(r"-+", "-", text)
    return text


def markdown_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.md") if p.is_file())


def is_index(path: Path) -> bool:
    return path.name in {"@.md", "=.md"}


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def iter_links(text: str):
    for match in LINK_RE.finditer(text):
        yield match.group(1), match.group(2)


def index_kind(path: Path) -> str | None:
    if path.name == "@.md":
        return "@"
    if path.name == "=.md":
        return "="
    return None


def target_base(target: str) -> str:
    return target.split("#", 1)[0]


def collect_index_sections(root: Path) -> dict[Path, set[str]]:
    sections: dict[Path, set[str]] = {}
    for path in markdown_files(root):
        if not is_index(path):
            continue
        found: set[str] = set()
        kind = index_kind(path)
        for line in read_text(path).splitlines():
            if kind == "@":
                m = re.match(r"^##\s+\[([^\]]+)\]\([^)]+\)", line)
                if m:
                    found.add(m.group(1))
            elif kind == "=":
                m = re.match(r"^##\s+(.+?)\s*$", line)
                if m:
                    label = LINK_RE.sub(lambda link: link.group(1), m.group(1)).strip()
                    found.add(label)
        sections[path.resolve()] = found
    return sections


def collect_index_links(root: Path) -> dict[Path, dict[str, set[tuple[Path, str]]]]:
    index_links: dict[Path, dict[str, set[tuple[Path, str]]]] = {}
    for path in markdown_files(root):
        if not is_index(path):
            continue
        kind = index_kind(path)
        current: str | None = None
        found: dict[str, set[tuple[Path, str]]] = {}
        for line in read_text(path).splitlines():
            if line.startswith("## "):
                current = None
                if kind == "@":
                    m = re.match(r"^##\s+\[([^\]]+)\]\([^)]+\)", line)
                    if m:
                        current = slug(m.group(1))
                elif kind == "=":
                    m = re.match(r"^##\s+(.+?)\s*$", line)
                    if m:
                        label = LINK_RE.sub(lambda link: link.group(1), m.group(1)).strip()
                        current = slug(label)
                if current:
                    found.setdefault(current, set())
                continue
            if current:
                for label, _target in iter_links(line):
                    found.setdefault(current, set()).add((index_path(path, _target), label))
        index_links[path.resolve()] = found
    return index_links


def validate(root: Path, scope: Path | None = None, *, parsed=None) -> tuple[list[str], list[str]]:
    root = root.resolve()
    scope = scope or root
    errors: list[str] = []
    warnings: list[str] = []
    sections = collect_index_sections(root)
    index_links = collect_index_links(root)
    source_requirements = scan(root, errors, scope, parsed=parsed)

    used = {helper for req in source_requirements.values() for helper in req.helpers}
    for path, names in sections.items():
        if not path.is_relative_to(scope):
            continue
        relative = rel(path, root)
        validate_index_file(path, root, read_text(path), sections, errors, source_requirements)
        for n in sorted(stale_usage_lines(path, source_requirements)):
            errors.append(f"REPAIRABLE: {relative}:{n}: stale usage link; run update_index.py")
        for name in sorted(names):
            if (path, name) in index_links[path].get(slug(name), set()):
                errors.append(f"ERROR: {relative}: self-link {name}")
            if path.name == "=.md" and (path, name) not in used:
                warnings.append(f"{relative}: unused helper {name}")

    for (ids, name), req in source_requirements.items():
        if not req.path.is_relative_to(scope):
            continue
        location = rel(req.path, root)
        if name not in sections.get(ids, set()):
            errors.append(f"REPAIRABLE: {location}: missing identifier section {name}")
        for index, label in sorted(req.references):
            if (index, label) not in source_requirements:
                errors.append(f"ERROR: {location}: unknown identifier {label} in {index}")
        for helpers, helper in sorted(req.helpers):
            if not helper.startswith("=") and not HELPER_RE.fullmatch(helper):
                errors.append(f"ERROR: {location}: invalid helper name '{helper}'")
            for source, label, dest, other in (
                (ids, name, helpers, helper), (helpers, helper, ids, name)
            ):
                links = index_links.get(source, {}).get(slug(label), set())
                if (dest, other) not in links:
                    errors.append(f"REPAIRABLE: {source}#{slug(label)}: missing link to {dest}#{slug(other)}")
    return errors, warnings


def validate_index_file(
    path: Path,
    root: Path,
    text: str,
    sections: dict[Path, set[str]],
    errors: list[str],
    requirements: dict,
) -> None:
    kind = index_kind(path)
    assert kind is not None
    relative = rel(path, root)

    if re.search(r"^\s*(?:`{3,}|~{3,})\s*ya?ml\s*$", text, flags=re.MULTILINE | re.I):
        errors.append(f"ERROR: {relative}: index files must not contain YAML blocks")

    seen: set[str] = set()
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith("# "):
            continue
        if not line.startswith("## "):
            item = re.match(r"^\s*[-*+]\s+(.+)$", line)
            link = LINK_RE.fullmatch(item[1].strip()) if item else None
            if not seen or not link or Path(target_base(link[2])).name not in {"@", "=", "@.md", "=.md"}:
                errors.append(f"ERROR: {relative}:{lineno}: expected a list link to an index section")
            continue
        if kind == "@":
            m = re.match(r"^##\s+\[([^\]]+)\]\(([^)]+)\)\s*$", line)
            if not m:
                errors.append(f"ERROR: {relative}:{lineno}: malformed identifier index heading link")
                continue
            label, target = m.group(1), m.group(2)
            req = requirements.get((path, label))
            if not req:
                errors.append(f"ERROR: {relative}:{lineno}: missing source for {label}, confirm before removing links")
            elif ((path.parent / target_base(target)).resolve() != req.path
                  or target.partition("#")[2] != req.source.partition("#")[2]):
                errors.append(f"REPAIRABLE: {relative}:{lineno}: expected source {req.source}")
            if "#" not in target:
                errors.append(f"REPAIRABLE: {relative}:{lineno}: index heading link must include source document fragment; run update_index.py")
            if target.startswith("@#"):
                errors.append(f"ERROR: {relative}:{lineno}: index heading must link to source document section")
        else:
            if re.match(r"^##\s+\[[^\]]+\]\([^)]+\)\s*$", line):
                errors.append(f"ERROR: {relative}:{lineno}: helper index heading must not be a link")
                continue
            m = re.match(r"^##\s+(.+?)\s*$", line)
            if not m:
                errors.append(f"ERROR: {relative}:{lineno}: malformed helper index heading")
                continue
            label = m.group(1).strip()
        fragment = slug(label)
        if fragment in seen:
            errors.append(f"ERROR: {relative}:{lineno}: duplicate index section '{fragment}'")
        seen.add(fragment)
        if kind == "@" and not ID_RE.match(label):
            errors.append(f"ERROR: {relative}:{lineno}: invalid identifier section '{label}'")
        if kind == "=" and not label.startswith("=") and not HELPER_RE.match(label):
            errors.append(f"ERROR: {relative}:{lineno}: invalid helper section '{label}'")
    matches = ((number, match) for number, line in enumerate(text.splitlines(), 1)
               for match in LINK_RE.finditer(line))
    for lineno, match in matches:
        label, target = match.group(1), match.group(2)
        target_without_fragment = target_base(target)
        if "#" not in target and (
            target_without_fragment in {"@", "=", "@.md", "=.md"}
            or target.endswith("/@")
            or target.endswith("/=")
            or target.endswith("/@.md")
            or target.endswith("/=.md")
        ):
            errors.append(
                f"REPAIRABLE: {relative}:{lineno}: index link to '{label}' must include fragment; run repair_index_links.py"
            )
            continue
        if target.startswith("@#") or target.startswith("=#") or target.startswith("@.md#") or target.startswith("=.md#") or "/@#" in target or "/=#" in target or "/@.md#" in target or "/=.md#" in target:
            target_path = index_path(path, target)
            fragment = target.split("#", 1)[1]
            if target_path not in sections:
                errors.append(f"ERROR: {relative}:{lineno}: missing target index {target}, review before deleting")
            elif fragment != slug(label):
                errors.append(f"ERROR: {relative}:{lineno}: label {label} disagrees with {target}")
            else:
                target_sections = sections.get(target_path.resolve(), set())
                if label not in target_sections:
                    errors.append(
                        f"REVIEW: {relative}:{lineno}: target fragment '{fragment}' not found in {rel(target_path, root)}"
                    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ReqMd documents")
    parser.add_argument("root", nargs="?", default=".", help="Requirement root to validate")
    parser.add_argument("--target", default=".", help="Directory relative to the project root")
    parser.add_argument("--baseline", metavar="REV", help="Report missing manual relationships against a Git revision")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.exists():
        print(f"ERROR: root does not exist: {root}", file=sys.stderr)
        return 2

    scope = (root / args.target).resolve()
    if not scope.is_dir() or not scope.is_relative_to(root):
        parser.error("--target must be a directory within root")
    errors, warnings = validate(root, scope)
    if args.baseline is not None:
        try:
            errors.extend(removed_relations(root, scope, args.baseline))
        except (OSError, ValueError) as exc:
            parser.error(f"Cannot compare baseline: {exc}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(error)

    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"OK: {len(markdown_files(scope))} markdown file(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
