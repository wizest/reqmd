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

from criteria import resolve
from knowledge import resolve_facts
from diagnostics import issue
from extract_sections import extract, is_prodoc
import argparse
import re
import sys
from pathlib import Path

ID_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class ProDocError(ValueError):
    def __init__(self, rule, actual, row=0):
        self.rule = rule
        self.row = row
        super().__init__(actual)


def extract_frontmatter(path: Path, text=None) -> list[str]:
    if text is None:
        text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ProDocError("fence.open", "첫 줄에 시작 구분자 없음")
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i]
    raise ProDocError("fence.close", f"전체 {len(lines)}행 중 종료 구분자 없음")


def parse_prodoc(lines: list[str], *, rows=None) -> dict:
    if rows is None:
        rows = {}
    lines = [re.sub(r"\s+#.*$", "", line).rstrip() for line in lines]
    roots = [i for i, line in enumerate(lines, 1) if line == "reqmd_prodoc:"]
    if len(roots) != 1:
        raise ProDocError(
            "root.key",
            f"최상위 선언 {len(roots)}개 · 행 {[i + 1 for i in roots]}",
            roots[-1] if roots else 1,
        )
    paths = {}
    knowledge = {}
    id_rows = {}
    data = {"requirement_specs": [], "knowledge_files": [], "propagation_docs": {}}
    section: str | None = None
    direction: str | None = None
    current_req_path: str | None = None

    seen = {}
    active = False
    for row, raw in enumerate(lines, 1):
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
                raise ProDocError("field.unknown", f"{raw!r} · 앞 공백 {indent}칸", row)
            if key in seen:
                raise ProDocError(
                    "field.duplicate", f"{raw!r} · 최초 {seen[key] + 1}행", row
                )
            seen[key] = row
            section = key
            direction = None
            current_req_path = None
            continue

        if section == "requirement_specs":
            if indent == 4 and text.startswith("- ") and text.endswith(":"):
                current_req_path = text[2:-1].strip()
                if not current_req_path:
                    raise ProDocError("spec.path", f"{raw!r} · 앞 공백 {indent}칸", row)
                if current_req_path in paths:
                    raise ProDocError(
                        "entry.duplicate",
                        f"{current_req_path} · 최초 {paths[current_req_path] + 1}행",
                        row,
                    )
                paths[current_req_path] = row
                rows[section, current_req_path] = row
                data["requirement_specs"].append({current_req_path: []})
                continue
            if indent == 6 and text.startswith("- "):
                if not current_req_path or not data["requirement_specs"]:
                    raise ProDocError(
                        "spec.orphan", f"{raw!r} · 앞 공백 {indent}칸", row
                    )
                ident = text[2:].strip()
                if not ID_RE.match(ident):
                    raise ProDocError("spec.id", f"{raw!r} · 앞 공백 {indent}칸", row)
                pair = (current_req_path, ident)
                if pair in id_rows:
                    raise ProDocError(
                        "entry.duplicate", f"{ident} · 최초 {id_rows[pair] + 1}행", row
                    )
                id_rows[pair] = row
                rows[section, current_req_path, ident] = row
                data["requirement_specs"][-1][current_req_path].append(ident)
                continue

        if section == "knowledge_files" and indent == 4 and text.startswith("- "):
            name = text[2:].strip()
            if name in knowledge:
                raise ProDocError(
                    "entry.duplicate", f"{name} · 최초 {knowledge[name] + 1}행", row
                )
            knowledge[name] = row
            rows[section, name] = row
            data["knowledge_files"].append(name)
            continue

        if section == "propagation_docs":
            if indent == 4 and text.endswith(":"):
                direction = text[:-1]
                if direction not in {"lateral", "upstream", "downstream"}:
                    raise ProDocError(
                        "route.direction", f"{raw!r} · 앞 공백 {indent}칸", row
                    )
                if direction in data["propagation_docs"]:
                    raise ProDocError(
                        "field.duplicate",
                        f"{raw!r} · 최초 {rows[section, direction] + 1}행",
                        row,
                    )
                rows[section, direction] = row
                data["propagation_docs"][direction] = []
                continue
            if indent == 6 and text.startswith("- "):
                if not direction:
                    raise ProDocError(
                        "route.orphan", f"{raw!r} · 앞 공백 {indent}칸", row
                    )
                target = text[2:].strip()
                if (section, direction, target) in rows:
                    raise ProDocError(
                        "entry.duplicate",
                        f"{target} · 최초 {rows[section, direction, target] + 1}행",
                        row,
                    )
                rows[section, direction, target] = row
                data["propagation_docs"].setdefault(direction, []).append(
                    text[2:].strip()
                )
                continue

        raise ProDocError("layout", f"{raw!r} · 앞 공백 {indent}칸", row)

    if not data["requirement_specs"]:
        raise ProDocError("spec.required", "적용 기준 경로 0개", roots[0])
    for entry in data["requirement_specs"]:
        for path, ids in entry.items():
            if not ids:
                raise ProDocError("spec.empty", f"{path} · ID 0개", paths[path])
    return data


def analyze(path, text):
    lines = text.splitlines()
    findings = []
    rows = {}
    try:
        data = parse_prodoc(extract_frontmatter(path, text), rows=rows)
    except ProDocError as e:
        return None, [], {}, [issue(path, lines, e.row, "PD001", e.rule, str(e))]
    seen = {}
    sections = extract(path, text)
    for section in sections:
        ident = section["id"]
        if ident in seen:
            first = seen[ident]
            findings.append(
                issue(
                    path,
                    lines,
                    section["start_line"] - 1,
                    "PD002",
                    "body.duplicate",
                    ident,
                    f"최초 정의 {first}행",
                    [(path, first, "동일 ID 최초 정의")],
                )
            )
        else:
            seen[ident] = section["start_line"]
    criteria = list(resolve(path.parent, data["requirement_specs"]))
    for c in criteria:
        if not c.error:
            continue
        n = rows.get(
            ("requirement_specs", c.ref)
            if c.rule == "index.read"
            else ("requirement_specs", c.ref, c.ident),
            1,
        )
        refs = []
        if c.index_line:
            refs.append((c.index, c.index_line, "기준 색인 링크"))
        if c.source_line:
            refs.append((c.source, c.source_line, "원문 제목"))
        proof = f"기준 {c.ref} · ID {c.ident} · 색인 {c.index}"
        if c.suggestions:
            proof += " · 유사 ID (확인 필요) " + ", ".join(c.suggestions)
        diag = issue(path, lines, n, c.code, c.rule, c.error, proof, refs)
        diag["data"]["candidates"] = list(c.suggestions)
        findings.append(diag)
    for ref in data["knowledge_files"]:
        dest = (path.parent / ref).resolve()
        if not dest.is_file():
            findings.append(
                issue(
                    path,
                    lines,
                    rows["knowledge_files", ref],
                    "PD002",
                    "knowledge.missing",
                    ref,
                    f"knowledge_files → {dest}",
                )
            )
    resolve_facts(path, lines, sections, data, rows, findings)
    targets = {}
    for direction, refs in data["propagation_docs"].items():
        for ref in refs:
            dest = (path.parent / ref).resolve()
            n = rows["propagation_docs", direction, ref]
            evidence = f"propagation_docs.{direction} → {dest}"
            related = []
            if dest == path:
                key = "route.self"
            elif dest in targets:
                key = "route.duplicate"
                other, first = targets[dest]
                evidence += f" · 최초 {other} {first + 1}행"
                related.append((path, first + 1, "최초 전파 선언"))
            elif not dest.is_file():
                key = "route.missing"
            else:
                try:
                    if is_prodoc(dest.read_text(encoding="utf-8-sig").splitlines()):
                        targets[dest] = (direction, n)
                        continue
                    key = "route.plain"
                except (OSError, UnicodeError) as exc:
                    key = "file.read"
                    evidence += f" · {exc}"
            targets.setdefault(dest, (direction, n))
            findings.append(issue(path, lines, n, "PD002", key, ref, evidence, related))
    findings.sort(key=lambda d: d["range"]["start"]["line"])
    return data, criteria, rows, findings


def validate_doc(path: Path, text=None):
    try:
        if text is None:
            text = path.read_text(encoding="utf-8-sig")
        return [d["message"] for d in analyze(path.resolve(), text)[3]]
    except (OSError, ValueError) as exc:
        return [f"{path}: {exc}"]


def candidate(path, text=None):
    lines = (
        path.read_text(encoding="utf-8-sig") if text is None else text
    ).splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if re.match(r"^reqmd_prodoc(?:\s*:|\s*$)", line):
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
