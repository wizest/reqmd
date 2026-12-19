"""Resolve ProDoc requirement_specs to ReqMd index entries and source files."""

import argparse
from pathlib import Path
import sys

from criteria import resolve
from validate_prodoc import extract_frontmatter, parse_prodoc


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    doc = parser.parse_args(argv).document.resolve()
    try:
        specs = parse_prodoc(extract_frontmatter(doc))["requirement_specs"]
    except (OSError, ValueError) as exc:
        parser.exit(1, f"ERROR: {doc}: {exc}\n")
    print(f"document: {doc}\nrequirement_specs:")
    reviews = []
    previous = None
    for c in resolve(doc.parent, specs):
        if c.ref != previous:
            print(f"- ref: {c.ref}\n  index: {c.index}\n  ids:")
            previous = c.ref
        print(f"  - id: {c.ident}")
        if c.error:
            print("    status: unresolved")
            reviews.append(f"{c.code} {c.error}")
        else:
            print(
                f"    status: ok\n    index_line: {c.index_line}\n    source: {c.source}\n    fragment: {c.fragment}\n    source_line: {c.source_line}"
            )
    if reviews:
        print("REVIEW:")
        for error in reviews:
            print(f"- {error}")
    return int(bool(reviews))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
