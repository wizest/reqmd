"""Check the four-section Markdown UpdateContent contract."""

import argparse
import re
from pathlib import Path

from extract_sections import extract, read_text
from validate_prodoc import extract_frontmatter, parse_prodoc

ID = r"[A-Z][A-Z0-9_]*"
FIELDS = {"target", "source", "direction", "input_sections", "change_summary"}


def ids(path):
    return {s["id"] for s in extract(path)} if path else set()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(text, source=None, target=None, inputs=()):
    fields = {}
    parts = re.split(r"(?m)^##[ \t]+([^\n]+)$", text)
    for name, value in zip(parts[1::2], parts[2::2]):
        key = name.strip().lower()
        require(
            key not in fields and value.strip(), f"duplicate or empty section {key}"
        )
        fields[key] = value.strip()
    require(
        set(fields) == {"changed_content", "trace", "review", "next_queue"},
        "expected changed_content, trace, review, next_queue exactly once",
    )
    source_ids = ids(source)
    target_ids = ids(target)
    allowed = set(inputs) or source_ids
    require(not source or allowed <= source_ids, "input section not found in source")
    changed = set()
    if fields["changed_content"].lower() != "none":
        for line in fields["changed_content"].splitlines():
            m = re.fullmatch(rf"- ({ID})(?:\s*:\s*|\s+)\S.*", line.strip())
            require(m and m[1] not in changed, f"expected - ID: summary, got {line}")
            changed.add(m[1])
        require(not target or changed <= target_ids, "changed_content ID not in target")
    if fields["trace"].lower() != "none":
        for line in fields["trace"].splitlines():
            m = re.fullmatch(rf"- ({ID})\s*->\s*({ID})", line.strip())
            require(
                m
                and (not (source or inputs) or m[1] in allowed)
                and (not target or m[2] in target_ids),
                f"invalid input -> output trace: {line}",
            )
    if fields["next_queue"].lower() == "none":
        return
    require(
        changed and fields["review"].lower() == "none",
        "next_queue requires changed_content and review none",
    )
    require(target, "--target required to verify outgoing routes")
    routes = parse_prodoc(extract_frontmatter(target))["propagation_docs"]
    seen = set()
    for block in re.split(r"(?m)^- +", fields["next_queue"]):
        if not block.strip():
            continue
        data = {}
        for line in block.strip().splitlines():
            k, sep, v = line.strip().partition(":")
            require(sep and v.strip() and k not in data, f"invalid queue field {line}")
            data[k] = v.strip()
        require(set(data) == FIELDS, "invalid queue fields")
        require(
            (target.parent / data["source"]).resolve() == target.resolve(),
            "queue source must be current target",
        )
        dest = (target.parent / data["target"]).resolve()
        require(
            dest.is_file()
            and dest not in seen
            and dest
            in {
                (target.parent / p).resolve() for p in routes.get(data["direction"], [])
            },
            "unknown or repeated propagation route",
        )
        seen.add(dest)
        require(
            {x.strip() for x in data["input_sections"].split(",")} <= changed,
            "queue input must be changed output",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--input-section", action="append", default=[])
    args = parser.parse_args()
    try:
        validate(read_text(args.result), args.source, args.target, args.input_section)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"FAILED: {exc}\n")
    print("OK: ProDoc update result contract valid")


if __name__ == "__main__":
    main()
