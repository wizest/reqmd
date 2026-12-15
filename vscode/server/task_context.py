"""Small, read-only task snapshots shared by editor and agent clients."""

import json
from pathlib import Path

from model import Project, keystr
from move_requirement import blocks
from reqmd_core import traverse
from update_index import ID_HEADING_RE, anchor

MAX_BYTES = 4096


def size(data):
    return len(json.dumps(data, ensure_ascii=False).encode())


def bounded(result):
    """Keep counts and exact identifiers. Never cut a path or a JSON token."""
    if size(result) <= MAX_BYTES:
        return result
    result["truncated"] = True
    for field in ("diagnostics", "directIds", "candidates", "indexFiles"):
        rows = result.get(field, [])
        while rows and size(result) > MAX_BYTES:
            rows.pop()
    if size(result) > MAX_BYTES and "section" in result:
        data = result.pop("section").encode()
        result["sectionTruncated"] = True
        result["section"] = ""
        room = max(0, MAX_BYTES - size(result))
        result["section"] = data[:room].decode(errors="ignore")
        while result["section"] and size(result) > MAX_BYTES:
            result["section"] = result["section"][:-32]
    if size(result) > MAX_BYTES:
        return dict(status="oversize", nextAction="inspect_file", truncated=True)
    return result


def check(db):
    results = db.diagnostics()
    summary = db.summary(results)
    rows = sorted(
        (
            d["severity"],
            path.as_posix(),
            d["range"]["start"]["line"] + 1,
            d["code"],
            d["message"],
        )
        for path, items in results.items()
        for d in items
    )
    return dict(
        project=summary,
        diagnostics=[
            dict(file=p, line=n, code=code, message=msg[:200])
            for _, p, n, code, msg in rows[:3]
        ],
        truncated=len(rows) > 3 or any(len(row[-1]) > 200 for row in rows[:3]),
    )


def section_bounds(db, hit):
    text = db.text[hit.path]
    start = sum(len(line) + 1 for line in db.parsed[hit.path][0][: hit.row])
    stop = next(
        (a for a, _, kind in blocks(text) if kind == "heading" and a > start), len(text)
    )
    return start, stop


def draft_check(db, key, file, draft):
    if not draft.strip() or len(draft) > 16000:
        raise ValueError("Supply one complete section of 1..16000 characters")
    draft = draft.replace("\r\n", "\n").rstrip() + "\n"
    headings = [a for a, _, kind in blocks(draft) if kind == "heading"]
    match = ID_HEADING_RE.match(draft)
    if headings != [0] or not match or match[3] != "@":
        raise ValueError("Expected one local requirement heading and its body")
    if key is not None:
        hit = db.sources.get(key)
        if not hit or match[2] != hit.name or len(match[1]) != hit.depth:
            raise ValueError(
                "Keep the identifier and heading level of the selected requirement"
            )
        path = hit.path
        start, end = section_bounds(db, hit)
        text = db.text[path][:start] + draft + "\n" + db.text[path][end:]
    else:
        path = Path(file)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path.suffix != ".md"
            or path.name in ("@.md", "=.md")
            or not db.allowed(path)
            or (db.root / path).resolve() != db.root / path
        ):
            raise ValueError("Use a project-relative requirement Markdown file")
        if path not in db.text and (db.root / path).exists():
            raise ValueError("Destination was not loaded")
        key = (path.parent / "@.md", anchor(match[2]))
        if key in db.sources or key in db.index or key in db.conflicts:
            raise ValueError("Identifier already exists. Use selector for replacement")
        text = db.text.get(path, "").rstrip() + "\n\n" + draft
    # Use the current overlay, including unsaved editor buffers. No edits leave this copy.
    tmp = Project(db.root, db.options)
    try:
        for name, body in db.text.items():
            if name != path:
                tmp.put(name, body)
        tmp.put(path, text)
        tmp.build()
        report = check(tmp)
        if key not in tmp.sources or report["project"]["nextAction"] == "review":
            return dict(status="blocked", nextAction="review", **report)
        edits = tmp.preview({})
        paths = [tmp.path(edit["uri"]) for edit in edits]
        for name, edit in zip(paths, edits):
            tmp.put(name, edit["after"])
        report = check(tmp)
        ok = not report["project"]["errors"] and key in tmp.sources
        return dict(
            status="draft_checked" if ok else "blocked",
            nextAction="review_diff" if ok else "review",
            id=keystr(key),
            file=path.as_posix(),
            indexCount=len(paths),
            indexFiles=[p.as_posix() for p in paths[:5]],
            **{**report, "truncated": report["truncated"] or len(paths) > 5},
        )
    finally:
        tmp.temp.cleanup()


def task_context(db, params):
    selector = params.get("selector", "")
    file = params.get("file", "")
    draft = params.get("draft")
    if not isinstance(selector, str) or not isinstance(file, str):
        raise ValueError("Expected string selector and file")
    if file and draft is None:
        raise ValueError("file is for a new draft only")
    if draft is not None and (
        not isinstance(draft, str) or bool(selector) == bool(file)
    ):
        raise ValueError("For a draft specify either selector (edit) or file (add)")
    key = None
    if selector:
        qualified = selector.replace("@#", "@.md#").replace("=#", "=.md#")
        keys = db.sources.keys() | db.index.keys() | db.conflicts
        matches = sorted(
            k
            for k in keys
            if keystr(k) == qualified or any(h.name == selector for h in db.refs[k])
        )
        if len(matches) != 1:
            return bounded(
                dict(
                    status="ambiguous" if matches else "not_found",
                    nextAction="choose" if matches else "search_symbols",
                    candidateCount=len(matches),
                    candidates=[keystr(k) for k in matches[:5]],
                    truncated=len(matches) > 5,
                )
            )
        key = matches[0]
        if key in db.conflicts:
            return bounded(dict(status="conflict", nextAction="review", **check(db)))
        if key[0].name == "@.md" and key not in db.sources:
            return bounded(
                dict(status="missing_source", nextAction="review", **check(db))
            )
    if draft is not None:
        return bounded(draft_check(db, key, file, draft))
    result = check(db)
    result.update(status="snapshot", nextAction=result["project"]["nextAction"])
    if key is not None:
        hit = db.sources.get(key) or db.index[key]
        start, end = section_bounds(db, hit)
        body = db.text[hit.path][start:end].rstrip()
        direct = sorted(db.graph.get(key, ()))
        indirect = sum(depth > 1 for _, _, depth in traverse(db.graph, [key]))
        result.update(
            id=keystr(key),
            file=hit.path.as_posix(),
            line=hit.row + 1,
            section=body[:1600],
            sectionTruncated=len(body) > 1600,
            occurrences=len(db.refs[key]),
            direct=len(direct),
            indirect=indirect,
            directIds=[keystr(k) for k in direct[:5]],
        )
        result["truncated"] |= len(direct) > 5 or len(body) > 1600
    return bounded(result)
