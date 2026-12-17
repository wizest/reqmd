"""Resolve each declared criterion against one unambiguous source section."""

from dataclasses import dataclass
from pathlib import Path
import re
from difflib import get_close_matches

from extract_sections import extract, frontmatter_end, read_text, visible

INDEX = re.compile(r"^##\s+\[([A-Z][A-Z0-9_]*)\]\(([^)]+)\)")


@dataclass
class Criterion:
    ref: str
    index: Path
    ident: str
    index_line: int = 0
    name: str = ""
    fragment: str = ""
    source_line: int = 0
    content: tuple[str, ...] = ()
    error: str = ""
    rule: str = ""
    suggestions: tuple[str, ...] = ()

    @property
    def source(self):
        return (self.index.parent / self.name).resolve()

    @property
    def code(self):
        return "PD003" if self.index_line else "PD002"


def index_entries(index):
    lines = read_text(index).splitlines()
    entries = {}
    for n, line in visible(lines, frontmatter_end(lines)):
        if m := INDEX.match(line):
            entries.setdefault(m[1], []).append((n, m[2]))
    return entries


def source_data(path):
    text = read_text(path)
    lines = text.splitlines()
    sections = {}
    for section in extract(path, text):
        sections.setdefault(section["id"], []).append(section)
    anchors = {}
    seen = {}
    for n, line in visible(lines, frontmatter_end(lines)):
        if not line.startswith("#"):
            continue
        title = re.sub(r"^#{1,6}\s+", "", line).strip()
        title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", title)
        anchor = re.sub(r"[^\w\s-]", "", title.strip().lower())
        anchor = re.sub(r"-+", "-", re.sub(r"\s+", "-", anchor.strip()))
        count = seen.get(anchor, 0)
        seen[anchor] = count + 1
        anchors[anchor if not count else f"{anchor}-{count}"] = n
    return sections, anchors, lines


def resolve(base, declarations):
    # Only reuse a read within this inspection. A later scan must see edits.
    sources = {}
    for item in declarations:
        ref, ids = next(iter(item.items()))
        index = (base / ref).resolve()
        if index.name != "@.md" or index.is_dir():
            index = index / "@.md"
        try:
            entries = index_entries(index)
        except (OSError, ValueError) as exc:
            yield Criterion(
                ref,
                index,
                ids[0],
                rule="index.read",
                error=f"기준 색인 읽기 실패 · {index} · {exc}",
            )
            continue
        for ident in ids:
            c = Criterion(ref, index, ident)
            matches = entries.get(ident, [])
            if len(matches) != 1:
                c.rule = "index.duplicate" if matches else "index.missing"
                if not matches:
                    c.suggestions = tuple(
                        get_close_matches(
                            ident,
                            [
                                key
                                for key in entries
                                if key.startswith(
                                    ident.rpartition("_")[0]
                                    + ("_" if "_" in ident else "")
                                )
                            ],
                            n=3,
                            cutoff=0.65,
                        )
                    )
                c.error = f"{index}: {ident} 색인 항목이 {len(matches)}개입니다. 실제 링크를 하나만 두세요."
                yield c
                continue
            c.index_line, target = matches[0]
            c.name, _, c.fragment = target.partition("#")
            try:
                src = c.source
                if src not in sources:
                    sources[src] = source_data(src)
                sections, anchors, lines = sources[src]
                hits = sections.get(ident, [])
                if len(hits) != 1:
                    c.rule = "source.definition"
                    c.error = f"{src}: {ident} 원문 제목이 {len(hits)}개입니다. 원문 ID를 한 번만 선언하세요."
                elif anchors.get(c.fragment.lower()) != hits[0]["start_line"]:
                    c.rule = "source.anchor"
                    c.source_line = hits[0]["start_line"]
                    c.error = f"{index}:{c.index_line}의 #{c.fragment}가 {src}의 {ident} 제목과 일치하지 않습니다."
                else:
                    c.source_line = hits[0]["start_line"]
                    c.content = tuple(lines[c.source_line - 1 : hits[0]["end_line"]])
            except (OSError, ValueError) as exc:
                c.rule = "source.read"
                c.error = f"{ident} 원문 {target} 읽기 실패 · {exc}"
            yield c
