#!/usr/bin/env python3
"""Validate ProDoc frontmatter without external YAML dependencies.

This validator intentionally supports the ProDoc subset used by this skill:

reqmd_prodoc:
  requirement_specs:
    - path/to/reqmd-root-or-index:
      - REQ_ID
  knowledge_files:
    - file.md
  propagation_docs:
    lateral:
      - peer.md
    upstream:
      - parent.md
    downstream:
      - child.md
"""

from __future__ import annotations

from extract_sections import extract, is_prodoc
import argparse
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
INDEX_HEADING_RE = re.compile(r"^## \[([A-Z][A-Z0-9_]*)\]", re.M)


class ProDocError(ValueError):
    pass


def extract_frontmatter(path: Path, text=None) -> list[str]:
    if text is None:
        text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ProDocError("missing YAML frontmatter fence")
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i]
    raise ProDocError("unterminated YAML frontmatter")


def parse_prodoc(lines: list[str]) -> dict:
    if sum(line.rstrip() == "reqmd_prodoc:" for line in lines) != 1:
        raise ProDocError("expected one top-level reqmd_prodoc key")

    data = {"requirement_specs": [], "knowledge_files": [], "propagation_docs": {}}
    section: str | None = None
    direction: str | None = None
    current_req_path: str | None = None

    seen = set()
    active = False
    for raw in lines:
        raw = re.sub(r"\s+#.*$", "", raw).rstrip()
        if raw and not raw[0].isspace() and not raw.startswith("#"):
            active = raw == "reqmd_prodoc:"
        if not active:
            continue
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        text = raw.strip()

        if indent == 0 and text == "reqmd_prodoc:":
            section = None
            direction = None
            current_req_path = None
            continue
        if text in ("knowledge_files: []", "propagation_docs: {}") or (
            section == "propagation_docs" and text.endswith(": []")
        ):
            text = text.split(":")[0] + ":"
        if indent == 2 and text.endswith(":"):
            key = text[:-1]
            if key not in {"requirement_specs", "knowledge_files", "propagation_docs"}:
                raise ProDocError(f"unsupported reqmd_prodoc key: {key}")
            if key in seen:
                raise ProDocError(f"duplicate field {key}")
            seen.add(key)
            section = key
            direction = None
            current_req_path = None
            continue

        if section == "requirement_specs":
            if indent == 4 and text.startswith("- ") and text.endswith(":"):
                current_req_path = text[2:-1].strip()
                if not current_req_path:
                    raise ProDocError("empty requirement_specs path")
                data["requirement_specs"].append({current_req_path: []})
                continue
            if indent == 6 and text.startswith("- "):
                if not current_req_path or not data["requirement_specs"]:
                    raise ProDocError("requirement ID without requirement_specs path")
                ident = text[2:].strip()
                if not ID_RE.match(ident):
                    raise ProDocError(f"invalid requirement ID: {ident}")
                data["requirement_specs"][-1][current_req_path].append(ident)
                continue

        if section == "knowledge_files" and indent == 4 and text.startswith("- "):
            data["knowledge_files"].append(text[2:].strip())
            continue

        if section == "propagation_docs":
            if indent == 4 and text.endswith(":"):
                direction = text[:-1]
                if direction not in {"lateral", "upstream", "downstream"}:
                    raise ProDocError(f"unsupported propagation direction: {direction}")
                if direction in data["propagation_docs"]:
                    raise ProDocError(f"duplicate direction {direction}")
                data["propagation_docs"][direction] = []
                continue
            if indent == 6 and text.startswith("- "):
                if not direction:
                    raise ProDocError("propagation target without direction")
                data["propagation_docs"].setdefault(direction, []).append(
                    text[2:].strip()
                )
                continue

        raise ProDocError(f"unsupported frontmatter line: {raw}")

    if not data["requirement_specs"]:
        raise ProDocError("requirement_specs is required")
    if len(set(data["knowledge_files"])) != len(data["knowledge_files"]):
        raise ProDocError("duplicate knowledge file")
    if len({next(iter(x)) for x in data["requirement_specs"]}) != len(
        data["requirement_specs"]
    ):
        raise ProDocError("duplicate requirement_specs path")
    for entry in data["requirement_specs"]:
        for path, ids in entry.items():
            if not ids or len(ids) != len(set(ids)):
                raise ProDocError(
                    f"{path}: specify one or more distinct requirement IDs"
                )
    return data


def resolve_req_index(base: Path, ref: str) -> Path:
    p = (base / ref).resolve()
    if p.is_dir():
        return p / "@.md"
    if p.name == "@.md":
        return p
    return p / "@.md"


def validate_doc(path: Path, text=None) -> list[str]:
    errors: list[str] = []
    base = path.parent
    try:
        data = parse_prodoc(extract_frontmatter(path, text))
    except (OSError, UnicodeError, ProDocError) as exc:
        return [f"{path}: {exc}"]

    sections = [x["id"] for x in extract(path, text)]
    if len(set(sections)) != len(sections):
        errors.append(f"{path}: duplicate section ID")
    for item in data["requirement_specs"]:
        for ref_path, ids in item.items():
            index = resolve_req_index(base, ref_path)
            if not index.is_file():
                errors.append(
                    f"{path}: missing requirement index {ref_path} -> {index}"
                )
                continue
            try:
                available = INDEX_HEADING_RE.findall(
                    index.read_text(encoding="utf-8-sig")
                )
            except OSError as exc:
                errors.append(f"{path}: cannot read requirement index {index}: {exc}")
                continue
            for ident in ids:
                if available.count(ident) != 1:
                    errors.append(
                        f"{path}: requirement ID {ident} missing or duplicated in {index}"
                    )

    for rel in data["knowledge_files"]:
        if not (base / rel).resolve().is_file():
            errors.append(f"{path}: missing knowledge file {rel}")

    targets_seen = set()
    for direction, targets in data["propagation_docs"].items():
        for rel in targets:
            target = (base / rel).resolve()
            if target in targets_seen or target == path.resolve():
                errors.append(f"{path}: duplicate or self propagation target {rel}")
            targets_seen.add(target)
            if target.is_file() and not is_prodoc(
                target.read_text(encoding="utf-8-sig").splitlines()
            ):
                errors.append(f"{path}: target is not ProDoc {rel}")
            if not target.is_file():
                errors.append(f"{path}: missing {direction} propagation target {rel}")

    return errors


def candidate(path, text=None):
    lines = (
        path.read_text(encoding="utf-8-sig") if text is None else text
    ).splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if re.match(r"^reqmd_prodoc\s*:", line):
            return True
    return False


def iter_markdown(target: Path):
    if target.is_file():
        yield target
    else:
        yield from sorted(target.rglob("*.md"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Validate ProDoc frontmatter.")
    parser.add_argument(
        "targets", nargs="+", help="ProDoc markdown files or directories"
    )
    args = parser.parse_args(argv)

    errors: list[str] = []
    checked = 0
    for raw in args.targets:
        target = Path(raw)
        if not target.exists():
            errors.append(f"{target}: path does not exist")
            continue
        for path in iter_markdown(target):
            try:
                if target.is_file() or candidate(path):
                    checked += 1
                    errors.extend(validate_doc(path))
            except (OSError, ValueError) as exc:
                errors.append(f"{path}: {exc}")

    if errors:
        print("ProDoc validation failed:")
        for err in errors:
            print(f"- {err}")
        return 1
    print(f"OK: {checked} ProDoc file(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
