"""Small, read-only task snapshots shared by editor and agent clients."""

import json
from pathlib import Path

from model import Project, keystr
from move_requirement import blocks
from reqmd_core import traverse
from update_index import ID_HEADING_RE, anchor, collect_requirements

MAX_BYTES = 4096


def size(data):
    return len(json.dumps(data, ensure_ascii=False).encode())


def bounded(result):
    """Keep counts and exact identifiers. Never cut a path or a JSON token."""
    if size(result) <= MAX_BYTES:
        return result
    result["truncated"] = True
    for field in ("diagnostics", "directIds", "candidates", "indexFiles", "removals"):
        rows = result.get(field, [])
        keep = 1 if field == "diagnostics" else 0
        while len(rows) > keep and size(result) > MAX_BYTES:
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
    rows = []
    for path, items in results.items():
        for d in items:
            info = d["data"]
            rows.append(
                dict(
                    file=path.as_posix(),
                    line=d["range"]["start"]["line"] + 1,
                    code=d["code"],
                    category=info["category"],
                    priority=info["priority"],
                    verify=info["verify"],
                    rule=info["rule"],
                    message=info["evidence"],
                    cause=info["cause"],
                    fix=info["fix"],
                    nextAction=info["nextAction"],
                    example=info["example"],
                )
            )
    rows.sort(
        key=lambda r: (
            r["priority"],
            r["file"],
            r["line"],
            r["code"],
            r["message"],
        )
    )
    truncated = len(rows) > 3
    for item in rows[:3]:
        for field in ("message", "example"):
            if len(item[field]) > 200:
                item[field] = item[field][:199] + "…"
                truncated = True
    return dict(project=summary, diagnostics=rows[:3], truncated=truncated)


def section_bounds(db, hit):
    text = db.text[hit.path]
    start = sum(len(line) + 1 for line in db.parsed[hit.path][0][: hit.row])
    stop = next(
        (a for a, _, kind in blocks(text) if kind == "heading" and a > start), len(text)
    )
    return start, stop


def section_fields(db, path, name):
    """Use the indexer's parser, including its table and code exclusions."""
    entries = collect_requirements(db.stage / path, [])
    req = next((item for item in entries if item.req_id == name), None)
    if req is None:
        return set()
    fields = {("attribute", label, "") for label in req.attribute_keys}
    for index, label in req.helpers | req.references:
        kind = "helper" if index.name == "=.md" else "reference"
        location = (
            index.relative_to(db.stage).as_posix()
            if index.is_relative_to(db.stage)
            else "outside-root"
        )
        fields.add((kind, label, location))
    return fields


def draft_review(db, tmp, hit, draft):
    """The old links may disappear cleanly from both indexes after syncing."""
    before = section_fields(db, hit.path, hit.name)
    after = section_fields(tmp, hit.path, hit.name)
    removed = sorted(before - after)
    start, end = section_bounds(db, hit)
    original = db.text[hit.path][start:end].rstrip()
    shortened = len(draft.rstrip()) < len(original)
    # Use the actual serialized snapshot: non-ASCII or escaped characters
    # may exhaust its byte budget before the section character cap.
    incomplete = shortened and snapshot(db, hit.key).get("sectionTruncated", True)
    if not removed and not incomplete:
        return {}
    return dict(
        removalCount=len(removed),
        removals=[dict(kind=k, name=n, index=i) for k, n, i in removed[:5]],
        shortenedTruncatedSection=incomplete,
    )


def draft_check(db, key, file, draft):
    if not draft.strip() or len(draft) > 16000:
        raise ValueError("Supply one complete section of 1..16000 characters")
    draft = draft.replace("\r\n", "\n").rstrip() + "\n"
    headings = [a for a, _, kind in blocks(draft) if kind == "heading"]
    match = ID_HEADING_RE.match(draft)
    if headings != [0] or not match or match[3] != "@":
        raise ValueError("Expected one local requirement heading and its body")
    hit = None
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
        review = draft_review(db, tmp, hit, draft) if hit else {}
        edits = tmp.preview({})
        paths = [tmp.path(edit["uri"]) for edit in edits]
        for name, edit in zip(paths, edits):
            tmp.put(name, edit["after"])
        report = check(tmp)
        ok = not report["project"]["errors"] and key in tmp.sources
        status, action = "draft_checked", "review_diff"
        if not ok:
            status, action = "blocked", "review"
        elif review:
            status, action = "review_required", "compare_source"
        report["truncated"] |= len(paths) > 5 or review.get("removalCount", 0) > 5
        return dict(
            status=status,
            nextAction=action,
            id=keystr(key),
            file=path.as_posix(),
            indexCount=len(paths),
            indexFiles=[p.as_posix() for p in paths[:5]],
            **review,
            **report,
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
    return snapshot(db, key)


def snapshot(db, key):
    result = check(db)
    result.update(status="snapshot", nextAction=result["project"]["nextAction"])
    hit = None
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
