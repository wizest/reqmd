"""Resumable ProDoc review. Writes only the local .prodoc database."""

import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

from extract_sections import extract, frontmatter_end, read_text, visible
from diagnostics import Blocked, failure, render
from validate_prodoc import analyze, candidate
from knowledge import MARK

GUIDE = {
    "self": "최신 근거와 현재 본문을 대조하세요. 적용 범위와 효력을 확인하고 충돌·근거 부족은 review에 남기세요.",
    "upstream": "추상화하세요. 여러 입력의 의도·외부 제약·예외·안전 조건을 보존하고 구현 세부사항은 제외하세요. 입력 간 충돌이나 정책 변경은 review에 남기세요.",
    "downstream": "구체화하세요. 상위 의도를 보존하고 대상 책임에 맞게 조건·행동·검증 기준으로 나누세요. 근거 없는 수치는 추가하지 마세요.",
    "lateral": "같은 수준에서 용어·인터페이스·제약을 맞추세요. 상위 정책이나 하위 구현으로 범위를 넓히지 마세요.",
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def body(path):
    lines = read_text(path).splitlines()
    sections = {}
    offset = frontmatter_end(lines)
    # A lone trailing space in ordinary prose is not a Markdown hard break.
    for n, line in visible(lines, offset):
        if MARK.fullmatch(line):
            lines[n - 1] = None
            continue
        if (
            line.endswith(" ")
            and not line.endswith(("  ", "\\ ", "\t "))
            and not line.startswith((" ", "\t", ">"))
        ):
            lines[n - 1] = line[:-1]
    rest = lines[offset:]
    for s in extract(path):
        start, end = s["start_line"] - 1, s["end_line"]
        sections[s["id"]] = digest([x for x in lines[start:end] if x is not None])
        rest[start - offset : end - offset] = [None] * (end - start)
    return {"sections": sections, "outside": digest([x for x in rest if x is not None])}


def context(path):
    data, criteria, _, findings = analyze(path, read_text(path))
    if findings:
        raise Blocked(findings[0]["data"])
    facts = {}
    for name in data["knowledge_files"]:
        check(name not in facts, f"duplicate knowledge file {name}")
        raw = (path.parent / name).read_bytes()
        try:
            lines = [digest(line) for line in raw.decode("utf-8-sig").splitlines()]
        except UnicodeDecodeError:
            lines = None
        facts[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "lines": lines}
    if "evidence" in data:
        for ref, sha in data["evidence"]["ledgers"].items():
            check(
                sha == facts[ref]["sha256"],
                "files changed while reading evidence. Run next",
            )
            facts[ref]["records"] = {
                key: value
                for key, value in data["evidence"]["facts"].items()
                if value["file"] == ref
            }
    specs = {
        c.ref + "#" + c.ident: [c.name, c.source_line, digest(c.content)]
        for c in criteria
    }
    result = {"knowledge": facts, "specs": specs, "routes": data["propagation_docs"]}
    if "evidence" in data:
        result["history_owners"] = data["evidence"]["owners"]
        result["history_hashes"] = data["evidence"]["history"]
        result["bindings"] = data["evidence"]["bindings"]
    return result


def effective_records(ctx):
    return {
        k: v
        for f in ctx.get("knowledge", {}).values()
        for k, v in f.get("records", {}).items()
    }


def binding_changes(old, ctx):
    before = old.get("bindings", {})
    after = ctx.get("bindings", {})
    return {
        section: {
            "before": sorted(before.get(section, [])),
            "after": sorted(after.get(section, [])),
        }
        for section in sorted(before.keys() | after.keys())
        if set(before.get(section, [])) != set(after.get(section, []))
    }


def basis(ctx):
    # Ignore unrelated ledger edits for scheduling, but pin raw files in task tokens.
    if "bindings" not in ctx:
        return ctx
    return dict(
        {k: v for k, v in ctx.items() if k not in ("history_hashes", "history_owners")},
        bindings={k: sorted(v) for k, v in ctx["bindings"].items()},
        knowledge={
            ref: {k: v["hash"] for k, v in f["records"].items()}
            if "records" in f
            else f
            for ref, f in ctx["knowledge"].items()
        },
    )


def changes(old, new):
    out = {}
    for name in sorted(set(old) | set(new)):
        before, after = old.get(name, {}), new.get(name, {})
        if before == after:
            continue
        entry = {"before": before.get("sha256"), "after": after.get("sha256")}
        if "records" in before and "records" in after:
            a, b = before["records"], after["records"]
            ids = [
                k
                for k in sorted(set(a) | set(b))
                if a.get(k, {}).get("hash") != b.get(k, {}).get("hash")
            ]
            if not ids:
                continue
            entry["ids"] = ids
        if before.get("lines", []) is not None and after.get("lines", []) is not None:
            matcher = SequenceMatcher(
                None, before.get("lines", []), after.get("lines", []), autojunk=False
            )
            entry["ranges"] = [
                (tag, i + 1, j - i, k + 1, end - k)
                for tag, i, j, k, end in matcher.get_opcodes()
                if tag != "equal"
            ]
        out[name] = entry
    return out


def documents(root, errors=None):
    for p in sorted(root.rglob("*.md")):
        if ".prodoc" in p.parts:
            continue
        try:
            include = candidate(p)
        except (OSError, UnicodeError):
            if errors is None:
                raise
            errors[p.relative_to(root).as_posix()] = ValueError(
                f"cannot read Markdown: {p}"
            )
            continue
        if include:
            yield p.resolve().relative_to(root).as_posix()


def log(state, event, **data):
    state["history"].append(
        dict(time=datetime.now(timezone.utc).isoformat(), event=event, **data)
    )


def enqueue(state, target, summary, parent=None, direction="self", inputs=None):
    source = parent["target"] if parent else None
    path = parent["path"] if parent else []
    if target in path:
        log(state, "cycle", path=path + [target])
        return
    seq = state["serial"] + 1
    run = parent["run"] if parent else seq
    key = digest([run, path, target, source, direction, inputs, summary])
    if key in state["seen"]:
        log(state, "repeated", target=target, run=run)
        return
    state["seen"].append(key)
    state["serial"] = seq
    state["queue"].append(
        dict(
            id=seq,
            run=run,
            target=target,
            path=path + [target],
            source=source,
            source_context=parent["source_context"] if parent else None,
            direction=direction,
            inputs=inputs or {},
            summary=summary,
        )
    )


def dependencies(item):
    return {item["target"], item["source"]} - {None}


def retained_history(base, ctx):
    """Keep confirmed prefixes across moves and temporary ledger detachment."""
    old = base.get("context", {})
    current = ctx.get("history_hashes", {})
    previous = old.get("history_hashes", {})
    owners = old.get("history_owners", {})
    legacy = effective_records(old)
    removed = {
        ref
        for ref, f in old.get("knowledge", {}).items()
        if "records" in f and ref not in ctx["knowledge"]
    }
    detached = {}
    for key, chain in (base.get("detached", {}) | previous).items():
        ref = owners.get(key) or legacy.get(key, {}).get("file")
        if key not in current and (
            key not in previous or ref in removed or (not ref and removed)
        ):
            detached[key] = chain
            continue
        actual = current.get(key, [])
        if actual[: len(chain)] != chain:
            version = next(
                i
                for i, h in enumerate(chain, 1)
                if i > len(actual) or actual[i - 1] != h
            )
            location = ctx.get("history_owners", {}).get(key) or ref or "기존 원장"
            reason = "누락" if version > len(actual) else "내용 변경"
            raise ValueError(
                f"승인 이력 불일치 · {location} · {key} v{version} {reason} · 기존 v1~v{len(chain)} 복구 후 v{len(chain) + 1}부터 추가하세요."
            )
    return detached


def scan(root, state, initial=False):
    affected, errors = {}, {}
    drafts = state["drafts"] = {}
    last = state.setdefault("last_opened", {})
    found = set(documents(root, errors))
    for name in sorted(set(state["base"]) - found):
        errors.setdefault(
            name, ValueError(f"restore missing ProDoc or its frontmatter: {name}")
        )
    for name in sorted(found):
        file = root / name
        try:
            ctx = context(file)
            retained_history(state["base"].get(name, {}), ctx)
            current = body(file)
            for targets in ctx["routes"].values():
                for dest in targets:
                    check(
                        (file.parent / dest).resolve().relative_to(root).as_posix()
                        in found,
                        f"target outside project: {dest}",
                    )
        except (OSError, ValueError) as exc:
            errors[name] = exc
            continue
        base = state["base"].setdefault(
            name, dict(context=ctx if initial else {}, body=current)
        )
        old = base["context"]
        items = [q for q in state["queue"] + state["held"] if q["target"] == name]
        own = next((q for q in items if not q["source"]), None)
        edited = current != base["body"]
        if edited and items:
            owner = next((i for i in items if i["id"] == last.get(name)), None)
            if not owner:
                opened = [i for i in items if i.get("opened")]
                owner = opened[0] if len(opened) == 1 else own
            if not owner and len(items) == 1 and not items[0].get("prior_edit"):
                owner = items[0]
            if not owner:
                # Multiple unissued incoming tasks cannot establish authorship.
                enqueue(
                    state, name, "입력 경로가 확정되지 않은 편집을 직접 검토하세요."
                )
                owner = own = state["queue"][-1]
                owner["automatic"] = True
            drafts[name] = {k: owner[k] for k in ("id", "source", "direction")}
        if not edited:
            for pending in items:
                pending.pop("prior_edit", None)
        applicable = effective_records(ctx)
        unresolved = "bindings" in ctx and (
            not applicable or any(r["status"] == "retired" for r in applicable.values())
        )
        revised = unresolved or basis(old) != basis(ctx)
        if revised or edited:
            affected[name] = changes(old.get("knowledge", {}), ctx["knowledge"])
            if not own and (
                revised or not items or any(q.get("prior_edit") for q in items)
            ):
                enqueue(
                    state,
                    name,
                    "선행 본문 편집 검토"
                    if edited
                    else "근거 또는 선언 갱신에 따른 영향 검토",
                )
                state["queue"][-1]["automatic"] = True
        elif (
            own
            and own in state["queue"]
            and own.get("automatic")
            and not own.get("opened")
        ):
            state["queue"].remove(own)
            log(state, "reverted", item=own)
    if initial and errors:
        raise next(iter(errors.values()))
    state["issues"] = {name: failure(exc, root, "scan") for name, exc in errors.items()}
    return affected, errors


def source_status(root, state, item):
    if not item["source"]:
        return True, None, False, None
    src = root / item["source"]
    ctx = context(src)
    retained_history(state["base"][item["source"]], ctx)
    routes = ctx["routes"].get(item["direction"], [])
    current = body(src)["sections"]
    same_inputs = root / item["target"] in [
        (src.parent / p).resolve() for p in routes
    ] and all(current.get(k) == v for k, v in item["inputs"].items())
    reviewed = basis(state["base"][item["source"]]["context"]) == basis(ctx)
    return (
        same_inputs and reviewed and digest(basis(ctx)) == item["source_context"],
        digest(basis(ctx)),
        same_inputs,
        digest({k: current.get(k) for k in item["inputs"]}),
    )


def related_inputs(root, state, item):
    result = []
    for q in state["queue"] + state["held"]:
        if q["target"] != item["target"] or not q["source"] or q["id"] == item["id"]:
            continue
        entry = {k: q[k] for k in ("id", "source", "direction", "path", "summary")}
        entry["input_sections"] = list(q["inputs"])
        try:
            valid, revision, same_inputs, content = source_status(root, state, q)
            entry["status"] = "current" if valid else "stale"
            entry["reason"] = (
                "현행 입력 · 별도 경로로 검토"
                if valid
                else "근거 또는 기준 변경"
                if same_inputs
                else "입력 섹션 또는 전파 경로 변경"
            )
            entry["revision"] = digest([revision, content])
            if valid:
                entry["source_lines"] = {
                    sec["id"]: [sec["start_line"], sec["end_line"]]
                    for sec in extract(root / q["source"])
                    if sec["id"] in q["inputs"]
                }
        except (OSError, ValueError) as exc:
            error = failure(exc, root, "next")
            entry.update(
                status="blocked",
                reason=error["title"],
                rule=error["rule"],
                revision=digest(error),
            )
        result.append(entry)
    return sorted(result, key=lambda x: x["id"])


def finish_requirements(view, ctx):
    """Expose structural constraints without choosing evidence or inventing a trace."""
    modes = ["review"]
    if (not view["removed"] or view["replacement_ready"]) and not view[
        "outside_changed"
    ]:
        if view["source_current"]:
            modes.insert(0, "changed" if view["changed"] else "unchanged")
        elif not view["changed"]:
            modes.append("superseded")
    files = ctx["knowledge"]
    required = sorted(set(view["knowledge_delta"]) & set(files))
    allowed = {
        ref: {str(v["line"]): k for k, v in f["records"].items()}
        for ref, f in files.items()
        if "records" in f
    }
    required_ids = set(view["fact_delta"])
    for ident in set(view["changed"]) | view["binding_delta"].keys():
        required_ids.update(ctx.get("bindings", {}).get(ident, []))
    mandatory = [
        f"{ref}#{n}"
        for ref, lines in allowed.items()
        for n, k in lines.items()
        if k in required_ids
    ]
    required = sorted(set(required) | {v.rpartition("#")[0] for v in mandatory})
    required = [ref for ref in required if ref not in allowed or allowed[ref]]
    if view["retired_ids"] or (allowed and not any(allowed.values())):
        modes = ["review"]
    return dict(
        evidence_lines=allowed,
        required_citations=mandatory,
        modes=modes,
        required_files=required,
        min_citations=max(
            len(mandatory) + sum(ref not in allowed for ref in required),
            int(bool(files))
            if not view["source"] or view["changed"] or view["knowledge_delta"]
            else 0,
        ),
        citation_lines={
            key: [1, len(value["lines"])] if value["lines"] else [0, 0]
            for key, value in files.items()
            if key not in allowed or allowed[key]
        },
        trace_outputs=view["changed"] if view["source"] else [],
    )


def task(root, state, item):
    name = item["target"]
    path = root / name
    ctx = context(path)
    base = state["base"][name]
    old = base["context"]
    retained_history(base, ctx)
    current = body(path)
    before = base["body"]["sections"]
    changed = {k: v for k, v in current["sections"].items() if before.get(k) != v}
    removed = sorted(set(before) - set(current["sections"]))
    valid, revision, same_inputs, source_content = source_status(root, state, item)
    peers = related_inputs(root, state, item)
    snapshot = digest([ctx, base, valid, revision, current, *peers])
    proposal = item.get("replacement", {})
    ready = bool(removed and valid and proposal.get("snapshot") == snapshot)
    token = digest([item, snapshot, source_content])[:24]
    detail = dict(
        item,
        token=token,
        guide=GUIDE[item["direction"]],
        source_current=valid,
        source_revision=revision,
        same_inputs=same_inputs,
        source_lines={
            s["id"]: [s["start_line"], s["end_line"]]
            for s in extract(root / item["source"])
            if s["id"] in item["inputs"]
        }
        if item["source"]
        else {},
        input_sections=list(item["inputs"]),
        sections=list(current["sections"]),
        changed=list(changed),
        removed=removed,
        replacement_ready=ready,
        replacement_pairs=proposal.get("pairs", []),
        source_replacements=item.get("source_replacements", []),
        outside_changed=current["outside"] != base["body"]["outside"],
        knowledge={k: v["sha256"] for k, v in ctx["knowledge"].items()},
        knowledge_delta=changes(old.get("knowledge", {}), ctx["knowledge"]),
        requirement_specs=list(ctx["specs"]),
        specs_changed=old.get("specs") != ctx["specs"],
        routes=ctx["routes"],
        route_delta={
            direction: {
                "added": sorted(
                    set(ctx["routes"].get(direction, []))
                    - set(old.get("routes", {}).get(direction, []))
                ),
                "removed": sorted(
                    set(old.get("routes", {}).get(direction, []))
                    - set(ctx["routes"].get(direction, []))
                ),
            }
            for direction in sorted(set(ctx["routes"]) | set(old.get("routes", {})))
            if old.get("routes", {}).get(direction) != ctx["routes"].get(direction)
        },
        added=sorted(set(current["sections"]) - set(before)),
        related_inputs=peers,
    )
    if peers:
        detail["guide"] += (
            " 같은 대상의 related_inputs에서 current만 비교하세요. stale·blocked는 근거로 쓰지 말고 현재 경로의 input_sections만 추적하세요. 충돌은 보류하세요."
        )

    past, now = effective_records(old), effective_records(ctx)
    detail["fact_delta"] = {
        key: {"before": past.get(key), "after": now.get(key)}
        for key in sorted(set(past) | set(now))
        if past.get(key, {}).get("hash") != now.get(key, {}).get("hash")
    }
    detail["binding_delta"] = binding_changes(old, ctx)
    detail["affected_sections"] = sorted(
        set(detail["binding_delta"])
        | {
            ident
            for ident, keys in ctx.get("bindings", {}).items()
            if set(keys) & detail["fact_delta"].keys()
        }
    )
    detail["retired_ids"] = [
        key for key, record in now.items() if record["status"] == "retired"
    ]
    detail["bindings"] = ctx.get("bindings", {})
    detail.pop("replacement", None)
    detail["finish_requirements"] = finish_requirements(detail, ctx)
    if detail["binding_delta"]:
        detail["guide"] += (
            " 섹션별 binding_delta의 이전·현재 근거를 대조하고 연결을 바꾼 이유를 남기세요. 본문이 같아도 required_citations의 현재 줄을 모두 확인하세요."
        )
    if "bindings" in ctx and not now:
        detail["guide"] += (
            " 현재 효력이 있는 지식이 없습니다. 승인 여부와 효력일을 확인한 뒤 보류하세요."
        )
    if detail["retired_ids"]:
        detail["guide"] += (
            " 폐기된 ID "
            + ", ".join(detail["retired_ids"])
            + "의 의존 섹션을 다시 검토하세요. 자동 삭제하지 말고 승인된 대체 근거를 확인할 때까지 보류하세요."
        )
    if detail["outside_changed"]:
        detail["guide"] += " 섹션 밖 편집을 분리한 뒤 다시 검토하세요."
    elif removed:
        if ready:
            detail["guide"] += (
                " 보류한 이전ID=현재ID 대응을 재검토하세요. 제약·색인·추적과 승인 근거를 확인한 경우에만 --changed --confirm-replacement로 확정하세요."
            )
        else:
            if proposal:
                detail["guide"] += (
                    " 이전 대응안은 본문·근거 또는 입력 변경으로 만료됐습니다."
                )
            detail["guide"] += (
                " 삭제된 모든 ID와 실제 변경 ID 사이의 대응을 확인하세요. --review에 --replace 이전ID=현재ID를 관계마다 반복하고 resume 후 next로 재검토하세요. 대응 없는 삭제는 보류하세요."
            )
    if detail["source_replacements"]:
        detail["guide"] += (
            " 이전 문서의 source_replacements를 대조해 기존 참조를 확인하고 --trace에는 현재 입력 ID만 사용하세요."
        )
    del detail["inputs"]
    return detail, ctx, current, changed


def validate_replacements(view, pairs):
    check(
        isinstance(pairs, list) and all(isinstance(pair, str) for pair in pairs),
        "replacement: 문자열 배열이 필요합니다.",
    )
    check(
        not view["outside_changed"] and view["source_current"],
        "replacement: 섹션 밖 변경 또는 만료된 입력을 먼저 해결하세요.",
    )
    seen = set()
    for pair in pairs:
        old, _, new = pair.partition("=")
        check(
            old in view["removed"] and new in view["changed"],
            f"replacement: {pair} · 이전 ID {view['removed']} · 현재 변경 ID {view['changed']}",
        )
        check(pair not in seen, f"replacement: 중복 대응 {pair}")
        seen.add(pair)
    missing = set(view["removed"]) - {pair.partition("=")[0] for pair in pairs}
    check(not missing, f"replacement: 대응이 누락된 이전 ID {sorted(missing)}")


def finish(root, state, item, args):
    view, ctx, current, changed = task(root, state, item)
    check(
        args.token == view["token"] and args.token == state.get("issued"),
        "stale task or evidence. Run next and review current inputs again",
    )
    check(args.summary.strip(), "provide a rationale with --summary")
    name = item["target"]
    check(
        not args.replace or args.review,
        "replacement: 대응안은 --review에서만 등록합니다.",
    )
    check(
        args.confirm_replacement is (args.changed and view["replacement_ready"]),
        "replacement: 재개 후 유효한 대응안을 확인하고 --changed와 --confirm-replacement를 함께 사용하세요.",
    )
    if args.review:
        item.pop("replacement", None)
        if args.replace:
            validate_replacements(view, args.replace)
            snapshot = digest(
                [
                    ctx,
                    state["base"][name],
                    view["source_current"],
                    view["source_revision"],
                    current,
                    *view["related_inputs"],
                ]
            )
            item["replacement"] = dict(snapshot=snapshot, pairs=args.replace)
        state["queue"].pop(0)
        state["held"].append(item)
        item["review"] = args.summary
        log(state, "review", item=item.copy(), token=args.token)
        return {"blocked": name, "reason": args.summary}
    rules = view["finish_requirements"]
    mode = (
        "superseded" if args.superseded else "changed" if args.changed else "unchanged"
    )
    check(
        mode in rules["modes"],
        f"{name}: --{mode} unavailable. Choose {rules['modes']}. Run next and check source_current, changed, removed and outside_changed.",
    )
    if args.superseded:
        state["queue"].pop(0)
        log(state, "superseded", item=item, summary=args.summary)
        src = item["source"]
        if not any(
            q["target"] == src and not q["source"]
            for q in state["queue"] + state["held"]
        ):
            enqueue(state, src, "이전 전파 근거가 변경됨. 영향 재검토")
        # A refreshed knowledge base alone must not erase an outstanding body change.
        if view["same_inputs"]:
            item = dict(item, source_context=view["source_revision"])
            state["queue"].append(item)
        return {"retired": item["id"], "recheck": src, "requeued": view["same_inputs"]}
    ranges = rules["citation_lines"]
    for cite in args.cite:
        key, _, line = cite.rpartition("#")
        check(
            key in ranges,
            f"unknown evidence {cite}. Use --cite path#line with a declared path from {list(ranges)}",
        )
        lo, hi = ranges[key]
        check(
            line.isdecimal() and len(line) <= 18 and lo <= int(line) <= hi,
            f"invalid citation {cite}. Read {key} and use --cite path#line within {lo}..{hi}. Use --review for insufficient evidence.",
        )
        if key in rules["evidence_lines"]:
            check(
                line in rules["evidence_lines"][key],
                f"invalid citation {cite}. Cite an effective bound ID from {rules['evidence_lines'][key]}",
            )
    absent = set(rules["required_citations"]) - set(args.cite)
    if absent:
        missing_ids = {
            cite: rules["evidence_lines"][cite.rpartition("#")[0]][
                cite.rpartition("#")[2]
            ]
            for cite in sorted(absent)
        }
        raise ValueError(
            f"repeat --cite · 누락된 현재 근거(경로#줄 → ID) {missing_ids}. binding_delta와 fact_delta를 확인하세요."
        )
    cited = {c.rpartition("#")[0] for c in args.cite}
    missing = set(rules["required_files"]) - cited
    check(
        not missing,
        f"repeat --cite path#line for missing revised evidence: {sorted(missing)}. Check finish_requirements.citation_lines.",
    )
    check(
        len(args.cite) >= rules["min_citations"],
        f"cite current evidence with --cite path#line. Valid ranges: {ranges}",
    )
    check(
        not ranges or args.cite or args.trace,
        "cite current evidence or record a verified --trace for unchanged input",
    )
    outputs = set()
    for trace in args.trace:
        source, _, target = trace.partition("=")
        check(
            source in item["inputs"] and target in current["sections"],
            f"invalid --trace {trace}. Use inputID=targetID. Inputs: {view['input_sections']}, targets: {view['sections']}",
        )
        outputs.add(target)
    unmapped = set(rules["trace_outputs"]) - outputs
    check(
        not unmapped,
        f"missing --trace inputID=targetID for {sorted(unmapped)}. Verify source sections {view['input_sections']} before mapping.",
    )
    check(
        current == body(root / name)
        and ctx == context(root / name)
        and source_status(root, state, item)[0]
        and related_inputs(root, state, item) == view["related_inputs"],
        "files changed during review. Run next",
    )
    base = state["base"][name]
    base["body"] = current
    if not item["source"]:
        base["detached"] = retained_history(base, ctx)
        base["context"] = ctx
    state["queue"].pop(0)
    log(
        state,
        "changed" if changed else "unchanged",
        item=item,
        outputs=changed,
        related_inputs=view["related_inputs"],
        replacements=view["replacement_pairs"] if view["replacement_ready"] else [],
        summary=args.summary,
        knowledge=view["knowledge"],
        delta=view["knowledge_delta"],
        fact_delta=view["fact_delta"],
        binding_delta=view["binding_delta"],
        bindings=ctx.get("bindings", {}),
        route_delta=view["route_delta"],
        specs=ctx["specs"],
        cite=args.cite,
        trace=args.trace,
    )
    if not item["source"]:
        for q in state["queue"] + state["held"]:
            if q["target"] == name:
                q.pop("prior_edit", None)
    events = len(state["history"])
    if changed:
        for direction, targets in ctx["routes"].items():
            for target in targets:
                dest = (
                    ((root / name).parent / target)
                    .resolve()
                    .relative_to(root)
                    .as_posix()
                )
                serial = state["serial"]
                enqueue(
                    state,
                    dest,
                    args.summary,
                    dict(item, source_context=digest(basis(ctx))),
                    direction,
                    changed,
                )
                if state["serial"] != serial:
                    if view["replacement_ready"]:
                        state["queue"][-1]["source_replacements"] = view[
                            "replacement_pairs"
                        ]
                    try:
                        prior = (
                            dest not in state["base"]
                            or body(root / dest) != state["base"][dest]["body"]
                        )
                    except (OSError, ValueError):
                        prior = True
                    if prior:
                        state["queue"][-1]["prior_edit"] = True
    return {"changed": list(changed), "stopped": state["history"][events:]}


def execute(root, state, args):
    op = args.command
    if state:
        check(
            state.get("version", 1) == 1,
            "unsupported workflow state version. Preserve the database and use a matching tool",
        )
        state.setdefault("held", [])
        state["version"] = 1
    if op == "history" and state:
        return state["history"]
    if op == "init":
        check(not state, "already initialized. Use scan")
        state.update(
            version=1, serial=0, base={}, queue=[], held=[], history=[], seen=[]
        )
        scan(root, state, True)
        check(state["base"], "no ProDoc documents found")
        log(state, "init", documents=sorted(state["base"]))
        return {"initialized": len(state["base"])}
    check(state.get("base"), "run init before editing")
    if op in ("scan", "next", "start"):
        delta, errors = scan(root, state)
    if op == "resume":
        item = next((q for q in state["held"] if q["id"] == args.id), None)
        check(item, "no matching held item")
        # Verify dependencies before releasing the hold in this transaction.
        _, errors = scan(root, state)
        for name in dependencies(item):
            if name in errors:
                raise errors[name]
        state["held"].remove(item)
        state["queue"].insert(0, item)
        state.pop("issued", None)
        log(state, "resume", id=args.id)
    if op == "start":
        name = (root / args.document).resolve().relative_to(root).as_posix()
        if name in errors:
            raise errors[name]
        check(
            name in state["base"] and args.summary.strip(),
            "specify a ProDoc and change summary",
        )
        check(
            not any(
                x["target"] == name and not x["source"]
                for x in state["queue"] + state["held"]
            ),
            "self review already queued. Run next",
        )
        enqueue(state, name, args.summary)
    q = state["queue"]
    blocked = {i["target"] for i in state["held"]}
    if op == "next":

        def available(i):
            return (
                not (dependencies(i) & errors.keys())
                and i["target"] not in blocked
                and state["drafts"].get(i["target"], {}).get("id", i["id"]) == i["id"]
                and not i.get("prior_edit")
            )

        ready = next((i for i in q if available(i)), None)
        if ready:
            q.remove(ready)
            q.insert(0, ready)
            ready["opened"] = True
            state["last_opened"][ready["target"]] = ready["id"]
        elif errors:
            raise next(iter(errors.values()))
    if op == "finish":
        check(q, "no pending work")
        active = q[0]
        result = finish(root, state, active, args)
        if not args.review:
            state.get("last_opened", {}).pop(active["target"], None)
            state.get("drafts", {}).pop(active["target"], None)
        state.pop("issued", None)
    elif op == "next":
        view = task(root, state, ready)[0] if ready else None
        state["issued"] = view["token"] if view else None
        result = dict(task=view)
    elif op == "resume":
        result = {"resumed": args.id}
    else:
        result = {"affected": delta}
    return dict(
        result,
        issues=state.get("issues", {}),
        drafts=state.get("drafts", {}),
        pending=len(q),
        held=[{k: i[k] for k in ("id", "target", "review")} for i in state["held"]],
    )


def run(args):
    root = args.root.resolve()
    check(root.is_dir(), "provide the project directory")
    folder = root / ".prodoc"
    check(not folder.is_symlink(), "expected a local .prodoc directory")
    if args.command != "init":
        check((folder / "workflow.sqlite").is_file(), "run init before editing")
    folder.mkdir(exist_ok=True)
    with closing(sqlite3.connect(folder / "workflow.sqlite")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS workflow (id INTEGER PRIMARY KEY, data TEXT)"
        )
        row = db.execute("SELECT data FROM workflow WHERE id=1").fetchone()
        state = json.loads(row[0]) if row else {}
        result = execute(root, state, args)
        db.execute("INSERT OR REPLACE INTO workflow VALUES(1,?)", (json.dumps(state),))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-errors", action="store_true")
    parser.add_argument("root", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "scan", "next", "history"):
        sub.add_parser(name)
    sub.add_parser("resume").add_argument("id", type=int)
    start = sub.add_parser("start")
    start.add_argument("document")
    start.add_argument("--summary", required=True)
    done = sub.add_parser("finish")
    done.add_argument("token")
    done.add_argument("--summary", required=True)
    mode = done.add_mutually_exclusive_group(required=True)
    for name in ("changed", "unchanged", "review", "superseded"):
        mode.add_argument("--" + name, action="store_true")
    done.add_argument("--replace", action="append", default=[])
    done.add_argument("--confirm-replacement", action="store_true")
    done.add_argument("--trace", action="append", default=[])
    done.add_argument("--cite", action="append", default=[])
    args = parser.parse_args()
    try:
        result = run(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, sqlite3.Error) as exc:
        data = failure(exc, args.root, args.command)
        if args.json_errors:
            print(json.dumps({"ok": False, "error": data}, ensure_ascii=False))
            raise SystemExit(1)
        parser.exit(1, f"REVIEW: {render(data)}\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
