"""Resolve optional versioned facts without accepting proposals or guessing priority."""

import hashlib
import json
import re
from datetime import datetime, timezone

from diagnostics import issue
from extract_sections import visible

ID = r"[A-Z][A-Z0-9_]*"
MARK = re.compile(r"<!-- prodoc-evidence: (" + ID + r") -->")
FIELDS = set("id version status effective scope authority source text".split())


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"중복 키 {key}")
        obj[key] = value
    return obj


def read_ledger(raw, today):
    records = {}
    for n, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        try:
            r = json.loads(line, object_pairs_hook=unique)
            if (
                not isinstance(r, dict)
                or set(r) != FIELDS
                or not all(
                    isinstance(r[k], str) and r[k].strip() for k in FIELDS - {"version"}
                )
            ):
                raise ValueError("필수 필드와 문자열 형식을 확인하세요")
            ident = r["id"]
            if not re.fullmatch(ID, ident) or r["status"] not in (
                "approved",
                "retired",
                "proposed",
            ):
                raise ValueError("ID 또는 상태 오류")
            if type(r["version"]) is not int or r["version"] < 1:
                raise ValueError("version은 양의 정수입니다")
            day = datetime.strptime(r["effective"], "%Y-%m-%d").date()
            if day.isoformat() != r["effective"]:
                raise ValueError("날짜는 YYYY-MM-DD 형식입니다")
            if r["status"] == "proposed":
                continue
            chain = records.setdefault(ident, [])
            if r["version"] != len(chain) + 1 or (
                chain
                and (
                    day < chain[-1]["day"]
                    or any(r[k] != chain[-1][k] for k in ("authority", "scope"))
                )
            ):
                raise ValueError(
                    f"{ident} 승인 이력 충돌 · 다음 순번 {len(chain) + 1}, 동일 권한·범위 및 효력일 순서 확인"
                )
            if r["status"] == "retired" and (
                not chain or chain[-1]["status"] != "approved"
            ):
                raise ValueError(
                    f"{ident} v{r['version']} 폐기 대상 없음 · 직전 확정 버전이 approved인지 확인하세요. 제안은 폐기 대상이 아닙니다."
                )
            chain.append(
                dict(
                    r,
                    line=n,
                    day=day,
                    hash=hashlib.sha256(
                        json.dumps(r, sort_keys=True).encode()
                    ).hexdigest(),
                )
            )
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"{n}행 · {exc}") from exc
    active = {}
    for key, chain in records.items():
        past = [r for r in chain if r["day"] <= today]
        if past:
            latest = past[-1]
            active[key] = {k: latest[k] for k in ("line", "version", "status", "hash")}
    return active, {k: [r["hash"] for r in chain] for k, chain in records.items()}


def resolve_facts(path, lines, sections, data, rows, findings):
    today = datetime.now(timezone.utc).date()
    catalog = {}
    owners = {}
    ledgers = {}
    history = {}
    for ref in data["knowledge_files"]:
        dest = (path.parent / ref).resolve()
        if not ref.endswith(".knowledge.jsonl") or not dest.is_file():
            continue
        try:
            raw = dest.read_bytes()
            active, ids = read_ledger(raw, today)
            duplicate = ids.keys() & owners.keys()
            if duplicate:
                raise ValueError(f"여러 원장에 중복된 ID {sorted(duplicate)}")
            history.update(ids)
            owners.update(dict.fromkeys(ids, ref))
            catalog.update(
                {key: dict(value, file=ref) for key, value in active.items()}
            )
            ledgers[ref] = hashlib.sha256(raw).hexdigest()
        except (ValueError, OSError) as exc:
            findings.append(
                issue(
                    path,
                    lines,
                    rows["knowledge_files", ref],
                    "PD002",
                    "knowledge.ledger",
                    str(exc),
                    str(dest),
                )
            )
    bindings = {s["id"]: [] for s in sections}
    links = []
    first = {}
    for n, line in visible(lines):
        if not re.match(r"^\s*<!--\s*prodoc-evidence", line):
            continue
        match = MARK.fullmatch(line)
        section = next(
            (s["id"] for s in sections if s["start_line"] < n <= s["end_line"]), None
        )
        key = match[1] if match else None
        if not section or key not in catalog or key in bindings[section]:
            original = first.get((section, key))
            reason = (
                "주석 형식 오류"
                if not match
                else "요구사항 섹션 밖의 연결"
                if not section
                else f"{section}에서 {key} 중복 · 최초 {original}행"
                if original
                else f"{section}에서 {key}의 현행 이력 없음"
            )
            findings.append(
                issue(
                    path,
                    lines,
                    n - 1,
                    "PD002",
                    "knowledge.binding",
                    line,
                    reason
                    + " · 현재 승인 ID · "
                    + ", ".join(
                        sorted(
                            k for k, v in catalog.items() if v["status"] == "approved"
                        )
                    ),
                    [(path, original, "이 섹션의 최초 연결")] if original else [],
                )
            )
            continue
        first[section, key] = n
        bindings[section].append(key)
        links.append(dict(id=key, row=n - 1, section=section, **catalog[key]))
    if ledgers:
        for keys in bindings.values():
            if not keys:
                keys.extend(sorted(catalog))
        used = set().union(*bindings.values()) if bindings else set(catalog)
        data["evidence"] = dict(
            ledgers=ledgers,
            history=history,
            owners=owners,
            links=links,
            bindings=bindings,
            facts={k: catalog[k] for k in sorted(used)},
        )
