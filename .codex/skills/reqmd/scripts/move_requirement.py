"""Move one explicitly selected ReqMd section and retarget its ReqMd links."""
from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from update_index import (FENCE_RE, HEADING_RE, ID_HEADING_RE, INLINE_CODE, LINK_RE,
                          anchor, ensure_section, index_path, read_text, scan, target_base)
from validate_reqmd import validate


def blocks(text):
    """Yield offsets and types for headings and protected code blocks."""
    offset = 0
    fence = None
    paragraph = False
    for line in text.splitlines(keepends=True):
        end = offset + len(line)
        if fence:
            if fence.fullmatch(line):
                yield start, end, "code"
                fence = None
        elif not paragraph and line.startswith(("    ", "\t")):
            yield offset, end, "code"
        elif match := FENCE_RE.match(line):
            paragraph = False
            start = offset
            marker = match[1]
            fence = re.compile(r"\s*" + marker[0] + "{" + str(len(marker)) + r",}\s*")
        elif HEADING_RE.match(line):
            paragraph = False
            yield offset, end, "heading"
        else:
            paragraph = bool(line.strip())
        offset = end
    if fence:
        yield start, offset, "code"


def extract(path, name):
    text = read_text(path)
    start = None
    for pos, end, kind in blocks(text):
        if kind == "heading":
            if start is not None:
                break
            match = ID_HEADING_RE.match(text[pos:end])
            if match and match[2] == name:
                start = pos
    else:
        pos = len(text)
    if start is None:
        raise ValueError(f"Missing section {name} in {path}")
    path.write_text(text[:start] + text[pos:], encoding="utf-8")
    return text[start:pos]


def rewrite(text, source, dest, old, new, name):
    def link(match):
        label, target = match.groups()
        base = target_base(target)
        if Path(base).name not in ("@", "=", "@.md", "=.md"):
            return match[0]
        index = index_path(source, target)
        if index == old and label == name:
            index = new
        elif source == dest:
            return match[0]
        if not base.endswith(".md"):
            index = index.with_suffix("")
        relative = Path(os.path.relpath(index, dest.parent)).as_posix()
        return match[0].replace("](" + base, "](" + relative, 1)

    def prose(chunk):
        parts = []
        cursor = 0
        for code in INLINE_CODE.finditer(chunk.replace("\n", " ")):
            parts.extend([LINK_RE.sub(link, chunk[cursor:code.start()]), chunk[code.start():code.end()]])
            cursor = code.end()
        return "".join(parts) + LINK_RE.sub(link, chunk[cursor:])

    parts = []
    cursor = 0
    for start, end, kind in blocks(text):
        if kind == "code":
            parts.extend([prose(text[cursor:start]), text[start:end]])
            cursor = end
    return "".join(parts) + prose(text[cursor:])


def check(root):
    errors, _ = validate(root)
    if errors:
        raise ValueError("\n".join(errors))


def move(root, selector, dest):
    check(root)
    base, _, fragment = selector.partition("#")
    old = index_path(root / "query", base)
    new = dest.parent / "@.md"
    requirements = scan(root, [])
    matches = [(name, req) for (index, name), req in requirements.items()
               if index == old and anchor(name) == fragment]
    if len(matches) != 1:
        raise ValueError("Select one source, e.g. sw/@#control")
    name, req = matches[0]
    if dest == req.path or dest.name in ("@.md", "=.md") or dest.suffix != ".md":
        raise ValueError("Choose a different Markdown document")
    if old != new and (new, name) in requirements:
        raise ValueError(f"Duplicate destination identifier {name}")
    doc = extract(req.path, name)
    entry = extract(old, name) if old != new else None
    if entry:
        for path in root.rglob("*.md"):
            text = read_text(path)
            changed = rewrite(text, path, path, old, new, name)
            if changed != text:
                path.write_text(changed, encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    existing = read_text(dest) if dest.exists() else ""
    content = rewrite(doc, req.path, dest, old, new, name)
    dest.write_text((existing.rstrip() + "\n\n" if existing else "") + content, encoding="utf-8")
    if entry:
        existing = read_text(new) if new.exists() else "# Identifier Index"
        content = rewrite(entry, old, new, old, new, name)
        new.write_text(existing.rstrip() + "\n\n" + content, encoding="utf-8")
    errors = []
    moved = scan(root, errors).get((new, name))
    if errors or not moved:
        raise ValueError("Cannot resolve moved requirement: " + " ".join(errors))
    ensure_section(new, "@", name, moved.source)
    check(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("selector", help="Root-relative identifier anchor, e.g. sw/@#control")
    parser.add_argument("destination", type=Path, help="Root-relative .md file")
    parser.add_argument("--apply", action="store_true", help="Write the validated move")
    args = parser.parse_args()
    root = args.root.resolve()
    dest = (root / args.destination).resolve()
    if not root.is_dir() or not dest.is_relative_to(root) or dest == root:
        parser.error("Invalid root or destination")
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        original = {}
        for path in root.rglob("*.md"):
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                parser.error(f"Unsupported symlink: {path}")
            key = path.relative_to(root)
            original[key] = path.read_bytes()
            (stage / key).parent.mkdir(parents=True, exist_ok=True)
            (stage / key).write_bytes(original[key])
        try:
            move(stage, args.selector, stage / dest.relative_to(root))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        changes = {}
        for path in sorted(stage.rglob("*.md")):
            key = path.relative_to(stage)
            data = path.read_bytes()
            if data != original.get(key):
                changes[key] = data
                print("update" if args.apply else "preview", key)
        if args.apply:
            for key in changes:
                path = root / key
                if (path.read_bytes() if path.exists() else None) != original.get(key):
                    parser.error(f"Concurrent modification: {key}")
            for key, data in changes.items():
                (root / key).parent.mkdir(parents=True, exist_ok=True)
                (root / key).write_bytes(data)


if __name__ == "__main__":
    main()
