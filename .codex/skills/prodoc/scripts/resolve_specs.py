#!/usr/bin/env python3
"""Resolve ProDoc requirement_specs to ReqMd index entries and source files."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


from validate_prodoc import (
    ProDocError,
    extract_frontmatter,
    parse_prodoc,
    resolve_req_index,
)
from extract_sections import read_text


INDEX_HEADING_RE = re.compile(r"^##\s+\[([A-Z][A-Z0-9_]*)\]\(([^)]+)\)", re.M)


def parse_requirement_specs(lines):
    return [next(iter(x.items())) for x in parse_prodoc(lines)["requirement_specs"]]


def line_for_heading(path: Path, req_id: str) -> int | None:
    for idx, line in enumerate(read_text(path).splitlines(), start=1):
        if re.match(rf"^##\s+\[{re.escape(req_id)}\]\(", line):
            return idx
    return None


def source_heading_line(source: Path, fragment: str) -> int | None:
    slug = fragment.lower()
    seen: dict[str, int] = {}
    for idx, line in enumerate(read_text(source).splitlines(), start=1):
        if not line.startswith("#"):
            continue
        text = re.sub(r"^#{1,6}\s+", "", line).strip()
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        anchor = text.strip().lower()
        anchor = re.sub(r"[^\w\s-]", "", anchor, flags=re.UNICODE)
        anchor = re.sub(r"\s+", "-", anchor.strip())
        anchor = re.sub(r"-+", "-", anchor)
        count = seen.get(anchor, 0)
        seen[anchor] = count + 1
        candidate = anchor if count == 0 else f"{anchor}-{count}"
        if candidate == slug:
            return idx
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Resolve ProDoc requirement_specs")
    parser.add_argument("document", help="ProDoc markdown document")
    args = parser.parse_args(argv)

    doc = Path(args.document).resolve()
    if not doc.exists():
        print(f"ERROR: document does not exist: {doc}", file=sys.stderr)
        return 2

    try:
        specs = parse_requirement_specs(extract_frontmatter(doc))
    except ProDocError as exc:
        print(f"ERROR: {doc}: {exc}", file=sys.stderr)
        return 1

    print(f"document: {doc}")
    print("requirement_specs:")
    reviews: list[str] = []
    for ref, ids in specs:
        index = resolve_req_index(doc.parent, ref)
        print(f"- ref: {ref}")
        print(f"  index: {index}")
        if not index.is_file():
            print("  status: missing-index")
            reviews.append(f"missing requirement index {ref} -> {index}")
            continue
        entries = dict(INDEX_HEADING_RE.findall(read_text(index)))
        print("  ids:")
        for ident in ids:
            target = entries.get(ident)
            if not target:
                print(f"  - id: {ident}")
                print("    status: missing-id")
                reviews.append(f"requirement ID {ident} not found in {index}")
                continue
            source_ref, fragment = (
                target.split("#", 1) if "#" in target else (target, "")
            )
            source = (index.parent / source_ref).resolve()
            index_line = line_for_heading(index, ident)
            source_line = (
                source_heading_line(source, fragment)
                if source.is_file() and fragment
                else None
            )
            print(f"  - id: {ident}")
            print("    status: ok" if source_line else "    status: unresolved")
            print(f"    index_line: {index_line if index_line else '-'}")
            print(f"    source: {source}")
            print(f"    fragment: {fragment or '-'}")
            print(f"    source_line: {source_line if source_line else '-'}")
            if not source.is_file():
                reviews.append(f"source document missing for {ident}: {source}")
            elif source_line is None:
                reviews.append(f"source fragment not found for {ident}: {fragment}")
    if reviews:
        print("REVIEW:")
        for item in sorted(set(reviews)):
            print(f"- {item}")
    return int(bool(reviews))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
