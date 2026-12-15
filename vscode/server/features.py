import re

from model import full, keystr, offset, span
from task_context import task_context
from update_index import LINK_RE, anchor, heading_text, link_target
from validate_reqmd import HELPER_RE, ID_RE

CAPABILITIES = {
    "textDocumentSync": {"openClose": True, "change": 2, "save": True},
    "definitionProvider": True,
    "referencesProvider": True,
    "hoverProvider": True,
    "documentSymbolProvider": True,
    "workspaceSymbolProvider": True,
    "documentLinkProvider": {},
    "renameProvider": {"prepareProvider": True},
    "completionProvider": {"triggerCharacters": ["[", "(", "#", ":", "/"]},
    "codeLensProvider": {},
    "codeActionProvider": True,
    "executeCommandProvider": {
        "commands": ["reqmd.server.validate", "reqmd.server.preview"]
    },
}


def symbol(db, h):
    return dict(
        name=h.name,
        kind=13 if h.key[0].name == "=.md" else 12,
        containerName=h.path.as_posix(),
        location=db.location(h),
    )


def target(db, hit):
    if hit.role == "index":
        return db.sources.get(hit.key)
    return db.index.get(hit.key) or db.sources.get(hit.key)


def hover(db, h):
    source = db.sources.get(h.key)
    lines = ["**" + h.name + "**", keystr(h.key)]
    if source:
        lines += [db.title(source), db.uri(source.path)]
        body = db.parsed[source.path][0]
        attrs = False
        for text in body[source.row + 1 :]:
            if text.startswith("#"):
                break
            if text.strip().startswith(("```", "~~~")):
                attrs = not attrs
            elif attrs:
                if re.match(r"(Type|Priority|Status|Verification):", text):
                    lines.append(text)
            elif text.strip():
                lines.append(LINK_RE.sub(r"\1", text.strip()))
                break
    else:
        lines.append("Implementation helper" if h.name.startswith("=") else "Helper")
        lines.append(db.uri(h.key[0]))
    lines += [
        f"{len(db.refs[h.key])} occurrences · {len(db.graph.get(h.key, []))} connections"
    ]
    lines.extend(keystr(k) for k in sorted(db.graph.get(h.key, []))[:8])
    return dict(
        contents=dict(kind="markdown", value="  \n".join(lines)),
        range=db.location(h)["range"],
    )


def complete(db, path, pos):
    text = db.parsed[path][0][pos["line"]]
    col = offset(text, dict(line=0, character=pos["character"]))
    prefix = text[:col]
    result = []

    def add(label, value, start, stop, detail="", snippet=False):
        result.append(
            dict(
                label=label,
                detail=detail,
                kind=15 if snippet else 6,
                insertTextFormat=2 if snippet else 1,
                filterText=label,
                textEdit=dict(
                    range=span(pos["line"], text, start, stop), newText=value
                ),
            )
        )

    part = re.search(r"\[([^\]]*)\]\(([^)]*)$", prefix)
    name = re.search(r"\[([^\]]*)$", prefix)
    if not part and not name:
        if re.match(r"^\s*\w*$", prefix):
            for key in [
                "Type",
                "Status",
                "Priority",
                "Verification",
                "Source",
                "Variant",
                "Owner",
            ]:
                add(key, key + ": ", 0, col)
            add(
                "ReqMd requirement",
                "## [${1:REQ_ID}](@) ${2:Title}\n\n```yaml\nStatus: Draft\n```\n\n- ${3:When ...}\n",
                0,
                col,
                snippet=True,
            )
            add(
                "EARS",
                "When ${1:event}, ${2:system} shall ${3:response}.",
                0,
                col,
                snippet=True,
            )
        elif ":" in prefix:
            key = prefix.split(":")[0].strip()
            for v in {
                "Status": ["Draft", "Approved", "Obsolete"],
                "Priority": ["Must", "Should", "Could"],
                "Verification": ["Test", "Analysis", "Inspection", "Demonstration"],
                "Type": ["Functional", "NonFunctional", "Interface"],
            }.get(key, []):
                add(v, " " + v, prefix.index(":") + 1, col)
        return result
    heading = bool(re.match(r"^#{1,6}\s+\[", text))
    indexed = path.name in ("@.md", "=.md")
    if part and heading and not indexed:
        add("@", "@", part.start(2), col)
        return result
    if name and heading and not indexed:
        add(
            "REQ_ID",
            "${1:REQ_ID}](@) ${2:Title}",
            name.start(1),
            col + int(text[col:].startswith("]")),
            snippet=True,
        )
        return result
    for key, h in (db.index | db.sources).items():
        if part and h.name != part[1]:
            continue
        dest = link_target(db.stage / path, db.stage / key[0], h.name)
        if not indexed:
            dest = dest.split("#")[0]
        if heading and indexed:
            if h.role != "source" or h.path.parent != path.parent:
                continue
            dest = h.path.name + "#" + anchor(heading_text(db.parsed[h.path][0][h.row]))
        detail = key[0].as_posix() + " · " + db.title(h)
        if name:
            suffix = re.match(r"[^\]\s]*\](?:\([^)]*\))?", text[col:])
            add(
                h.name,
                h.name + "](" + dest + ")",
                name.start(1),
                col + (suffix.end() if suffix else 0),
                detail,
            )
        else:
            stop = text.find(")", col)
            add(
                dest,
                dest if stop >= 0 else dest + ")",
                part.start(2),
                stop if stop >= 0 else col,
                detail,
            )
    return result


def rename(db, hit, new):
    helper = hit.key[0].name == "=.md"
    implementation = hit.name.startswith("=")
    if implementation and not db.options.get("allowImplementationRename"):
        raise ValueError("Implementation helper rename is disabled")
    if new is None:
        return dict(range=db.location(hit)["range"], placeholder=hit.name)
    valid = (
        re.fullmatch(r"=[^\s\[\]()]+", new)
        if implementation
        else (HELPER_RE if helper else ID_RE).fullmatch(new)
    )
    if not valid or not anchor(new):
        raise ValueError("Invalid ReqMd name")
    new_key = (hit.key[0], anchor(new))
    if new_key != hit.key and new_key in db.refs:
        raise ValueError("Name or anchor collision")
    if any(h.name != hit.name for h in db.refs[hit.key]):
        raise ValueError("Resolve conflicting names first")
    edited = {}
    for h in db.refs[hit.key]:
        if h.path not in edited:
            edited[h.path] = db.parsed[h.path][0].copy()
    source = db.sources.get(hit.key)
    source_anchor = None
    if source:
        line = edited[source.path][source.row]
        source_anchor = anchor(
            heading_text(line[: source.start] + new + line[source.end :])
        )
    for h in reversed(db.refs[hit.key]):
        lines = edited[h.path]
        line = lines[h.row]
        if h.role != "source":
            match = LINK_RE.search(line, h.first)
            if match and "#" in match[2]:
                fragment = source_anchor if h.role == "index" else anchor(new)
                if fragment:
                    line = (
                        line[: match.start(2) + match[2].index("#") + 1]
                        + fragment
                        + line[match.end(2) :]
                    )
        lines[h.row] = line[: h.start] + new + line[h.end :]
    return dict(
        changes={
            db.uri(p): [dict(range=full(db.text[p]), newText="\n".join(lines))]
            for p, lines in edited.items()
        }
    )


def request(db, method, params):
    db.build()
    if method == "reqmd/taskContext":
        return task_context(db, params)
    if method == "reqmd/nodes":
        return db.nodes(params.get("includeConflicts", False))
    if method == "reqmd/preview":
        return db.preview(params)
    if method == "reqmd/baseline":
        return db.baseline(params["revision"])
    if method == "workspace/symbol":
        return [
            symbol(db, h)
            for h in (db.index | db.sources).values()
            if params["query"].lower() in h.name.lower()
        ]
    if method == "workspace/executeCommand":
        if params["command"] == "reqmd.server.preview":
            return db.preview({})
        if params["command"] != "reqmd.server.validate":
            raise ValueError("Unknown ReqMd command")
        results = db.diagnostics()
        report = {db.uri(p): v for p, v in results.items()}
        if params.get("arguments") == ["summary"]:
            return dict(summary=db.summary(results), diagnostics=report)
        return report
    if method == "reqmd/source":
        path = db.path(params["textDocument"]["uri"])
        hit = db.at(path, params["position"]) if path in db.parsed else None
        if hit and hit.key in db.sources:
            return dict(location=db.location(db.sources[hit.key]))
        return None
    if not method.startswith("textDocument/"):
        return None
    doc = params["textDocument"]
    path = db.path(doc["uri"])
    if path not in db.parsed:
        return None
    lines, hits, _ = db.parsed[path]
    op = method.split("/")[1]
    pos = params.get("position")
    h = db.at(path, pos) if pos else None
    if op == "completion":
        return complete(db, path, pos)
    if h and h.key in db.conflicts:
        if op in ("prepareRename", "rename"):
            raise ValueError(
                "Resolve duplicate definitions or conflicting anchors first"
            )
        if op in ("definition", "hover", "references"):
            return None
    if op == "hover" and h:
        return hover(db, h)
    if op == "definition" and h:
        other = target(db, h)
        return db.location(other) if other else None
    if op == "references" and h:
        return [
            db.location(t)
            for t in db.refs[h.key]
            if params["context"]["includeDeclaration"] or t.role == "link"
        ]
    if op in ("prepareRename", "rename") and h:
        return rename(db, h, params.get("newName"))
    if op == "documentLink":
        links = []
        for t in hits:
            other = target(db, t)
            if other and other != t:
                links.append(
                    dict(
                        range=db.location(t)["range"],
                        target=db.uri(other.path) + f"#L{other.row + 1}",
                    )
                )
        return links
    if op == "documentSymbol":
        roots, stack = [], []
        end = full(db.text[path])["end"]
        for t in hits:
            if t.role == "link":
                if (
                    stack
                    and t.key[0].name == "=.md"
                    and path.name not in ("@.md", "=.md")
                ):
                    loc = db.location(t)["range"]
                    stack[-1][1]["children"].append(
                        dict(name=t.name, kind=13, range=loc, selectionRange=loc)
                    )
                continue
            loc = db.location(t)["range"]
            item = dict(
                name=t.name,
                detail=db.title(t),
                kind=symbol(db, t)["kind"],
                range=dict(start=loc["start"], end=end),
                selectionRange=loc,
                children=[],
            )
            while stack and stack[-1][0] >= t.depth:
                stack.pop()[1]["range"]["end"] = span(t.row, "", 0, 0)["start"]
            (stack[-1][1]["children"] if stack else roots).append(item)
            stack.append((t.depth, item))
        return roots
    if op == "codeLens":
        return [
            dict(
                range=db.location(t)["range"],
                command=dict(
                    command="reqmd.graph",
                    title=f"{len(db.refs[t.key])} references · {len(db.graph.get(t.key, []))} connections · Impact",
                    arguments=[db.uri(path), keystr(t.key)],
                ),
            )
            for t in hits
            if t.role != "link" and t.key not in db.conflicts
        ]
    if op == "codeAction":
        actions = []
        for diag in params["context"]["diagnostics"]:
            if diag.get("source") != "ReqMd":
                continue
            if diag.get("code") == "REQMD006":
                for m in re.finditer(
                    r"(?ims)^([~`]{3,})\s*ya?ml[ \t]*\n.*?^\1[ \t]*$", db.text[path]
                ):
                    a = db.text[path].count("\n", 0, m.start())
                    if diag.get("range", {}).get("start", {}).get("line", a) != a:
                        continue
                    b = a + m[0].count("\n")
                    actions.append(
                        dict(
                            title="원문으로 속성 이전 후 색인 YAML 제거",
                            kind="quickfix",
                            edit=dict(
                                changes={
                                    doc["uri"]: [
                                        dict(
                                            range=dict(
                                                start=span(a, "")["start"],
                                                end=span(b, lines[b])["end"],
                                            ),
                                            newText="",
                                        )
                                    ]
                                }
                            ),
                        )
                    )
            elif diag.get("code") in ("REQMD001", "REQMD002"):
                actions.append(
                    dict(
                        title="참조 확인 후 이름 변경",
                        kind="quickfix",
                        command=dict(command="editor.action.rename", title="Rename"),
                    )
                )
        if any(
            d.get("source") == "ReqMd"
            and (
                (d.get("data") or {}).get("category") == "REPAIRABLE"
                or d.get("code") in ("REQMD004", "REQMD010")
            )
            for d in params["context"]["diagnostics"]
        ):
            actions.append(
                dict(
                    title="ReqMd: 색인 변경 미리보기",
                    kind="quickfix",
                    command=dict(
                        command="reqmd.update", title="Preview", arguments=[doc["uri"]]
                    ),
                )
            )
        return actions
    return None
