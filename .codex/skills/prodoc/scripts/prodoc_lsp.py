"""ProDoc LSP over stdio, or one-shot JSON inspection for the Codex skill."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import url2pathname

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_sections import extract, read_text, frontmatter_end
from criteria import resolve
from validate_prodoc import (
    candidate,
    extract_frontmatter,
    parse_prodoc,
    validate_doc,
)
import workflow

HELP = {
    "requirement_specs": "작성 기준입니다. 색인 경로 아래에 문서가 충족할 실제 요구사항 ID를 나열하세요.",
    "knowledge_files": "현재 유효한 지식의 출처입니다. 변경 후 scan으로 영향받는 문서를 확인하세요.",
    "propagation_docs": "본문 섹션이 바뀔 때만 방향별로 다음 검토 대상을 등록합니다.",
    **workflow.GUIDE,
}
CAPS = {
    "textDocumentSync": {"openClose": True, "change": 1, "save": {"includeText": True}},
    "hoverProvider": True,
    "definitionProvider": True,
    "documentSymbolProvider": True,
    "completionProvider": {"triggerCharacters": [":", "-"]},
    "documentLinkProvider": {},
}


def local(uri):
    parsed = urlsplit(uri)
    if parsed.scheme != "file" or parsed.netloc not in ("", "localhost"):
        raise ValueError("로컬 파일만 지원합니다.")
    path = parsed.path
    if os.name == "nt":
        path = re.sub(r"^(/?[a-zA-Z])%3[aA](?=/|$)", r"\1:", path)
    return Path(url2pathname(path)).resolve()


def span(line, start=0, end=0):
    return {
        "start": {"line": line, "character": start},
        "end": {"line": line, "character": end},
    }


def units(text):
    return len(text.encode("utf-16-le")) // 2


def inspect(path, text):
    text = text.removeprefix("\ufeff")
    lines = text.splitlines()
    info = dict(
        prodoc=candidate(path, text),
        uri=path.as_uri(),
        diagnostics=[],
        links=[],
        sections=[],
    )
    if not info["prodoc"]:
        return info

    def row(value, after=0):
        return next(
            (
                i
                for i, line in enumerate(lines[: frontmatter_end(lines) or len(lines)])
                if i > after
                and re.sub(r"\s+#.*", "", line.strip()).removeprefix("- ").rstrip(":")
                == value
            ),
            1,
        )

    def problem(code, why, fix, n=1):
        info["diagnostics"].append(
            dict(
                range=span(n, 0, units(lines[n])),
                severity=1,
                source="ProDoc",
                code=code,
                message=f"{why}\n수정 방법 · {fix}",
            )
        )

    def link(kind, label, target, dest=0, after=0):
        n = row(label, after)
        start = units(lines[n].split(label, 1)[0])
        info["links"].append(
            dict(
                kind=kind,
                label=label,
                range=span(n, start, start + units(label)),
                uri=target.as_uri(),
                line=dest,
            )
        )

    try:
        data = parse_prodoc(extract_frontmatter(path, text))
    except ValueError as exc:
        why = str(exc)
        n = next(
            (
                i
                for i, entry in enumerate(lines)
                if entry.strip() and why.endswith(entry.strip())
            ),
            1,
        )
        fix = (
            "첫 줄과 머리말 끝을 각각 --- 로 닫으세요."
            if "unterminated" in why
            else "필수 requirement_specs의 경로와 ID, 두 칸 들여쓰기, 중복 키와 방향(lateral, upstream, downstream)을 확인하세요."
        )
        problem("PD001", why, fix, n)
        return info
    for error in validate_doc(path, text, criteria=()):
        msg = error.removeprefix(str(path) + ": ")
        value = msg.split(" -> ")[0].split(" in ")[0]
        key = next(
            (
                s
                for s in sorted(
                    [
                        entry.strip()[2:].rstrip(":")
                        for entry in lines[: frontmatter_end(lines)]
                        if entry.strip().startswith("- ")
                    ],
                    key=len,
                    reverse=True,
                )
                if s and s in value
            ),
            "reqmd_prodoc",
        )
        problem(
            "PD002",
            msg,
            "문서 기준 상대 경로와 대상 파일, 색인 및 섹션 ID의 존재와 중복을 확인하세요.",
            row(key),
        )
    indexes = set()
    for c in resolve(path.parent, data["requirement_specs"]):
        if c.ref not in indexes:
            link("requirement_specs", c.ref, c.index)
            indexes.add(c.ref)
        if c.error:
            problem(
                c.code,
                c.error,
                "색인과 원문을 대조하고 해당 ID와 앵커를 수정한 뒤 다시 검사하세요.",
                row(c.ident, row(c.ref))
                if c.index_line or c.index.is_file()
                else row(c.ref),
            )
        else:
            link("criterion", c.ident, c.source, c.source_line - 1, row(c.ref))
    for kind, refs in [
        ("knowledge_files", data["knowledge_files"]),
        *data["propagation_docs"].items(),
    ]:
        for ref in refs:
            link(kind, ref, (path.parent / ref).resolve())
    info["sections"] = [
        {k: s[k] for k in ("id", "title", "start_line", "end_line")}
        for s in extract(path, text)
    ]
    return info


def edit_feature(method, info, text, pos):
    n = pos.get("line", 0)
    lines = text.splitlines()
    if method == "textDocument/documentSymbol":
        return [
            dict(
                name=s["id"],
                detail=s["title"],
                kind=5,
                range=span(s["start_line"] - 1),
                selectionRange=span(s["start_line"] - 1),
            )
            for s in info["sections"]
        ]
    if method == "textDocument/documentLink":
        return [
            dict(range=entry["range"], target=entry["uri"])
            for entry in info["links"]
            if entry["kind"] != "criterion"
        ]
    if (
        not info["prodoc"]
        or n >= len(lines)
        or n >= (frontmatter_end(lines) or len(lines))
    ):
        return None
    link = next(
        (entry for entry in info["links"] if entry["range"]["start"]["line"] == n), None
    )
    if method == "textDocument/definition":
        return {"uri": link["uri"], "range": span(link["line"])} if link else None
    if method == "textDocument/completion":
        indent = len(lines[n]) - len(lines[n].lstrip())
        keys = (
            ["lateral", "upstream", "downstream"]
            if indent == 4
            else ["requirement_specs", "knowledge_files", "propagation_docs"]
        )
        return (
            [dict(label=k, insertText=k + ":", detail=HELP[k], kind=10) for k in keys]
            if indent in (2, 4)
            else []
        )
    if method == "textDocument/hover":
        tip = HELP.get(lines[n].strip().rstrip(":"))
        if link:
            tip = HELP.get(link["kind"], "산출물 기준 원문") + "\n" + link["uri"]
        return {"contents": {"kind": "plaintext", "value": tip}} if tip else None
    raise KeyError(method)


def unsaved_dependency(root, dirty_paths):
    """Check other folders only for inputs actually declared by this project."""
    if not dirty_paths:
        return None
    for path in dirty_paths:
        if path.is_relative_to(root):
            return path
    for name in workflow.documents(root):
        doc = root / name
        data = parse_prodoc(extract_frontmatter(doc))
        for ref in data["knowledge_files"]:
            path = (doc.parent / ref).resolve()
            if path in dirty_paths:
                return path
        for criterion in resolve(doc.parent, data["requirement_specs"]):
            if criterion.index.resolve() in dirty_paths:
                return criterion.index
            if criterion.name and criterion.source in dirty_paths:
                return criterion.source
    return None


def differs(path, text):
    return not path.is_file() or text.removeprefix("\ufeff").replace(
        "\r\n", "\n"
    ) != read_text(path)


def workflow_request(root, params):
    op = params["command"]
    if op not in ("init", "scan", "next", "start", "resume", "history", "finish"):
        raise ValueError("unsupported workflow command")
    args = argparse.Namespace(root=root, command=op)
    if op == "start":
        args.document = params["document"]
        args.summary = params["summary"]
    if op == "resume":
        args.id = int(params["id"])
    if op == "finish":
        modes = ("changed", "unchanged", "review", "superseded")
        if params.get("mode") not in modes:
            raise ValueError("choose a finish mode")
        for mode in modes:
            setattr(args, mode, params["mode"] == mode)
        args.token = params["token"]
        args.summary = params["summary"]
        args.trace = params.get("trace", [])
        args.cite = params.get("cite", [])
    return workflow.run(args)


def receive():
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if not line.strip():
            break
        key, value = line.split(b":", 1)
        headers[key.lower()] = int(value) if key.lower() == b"content-length" else value
    return json.loads(sys.stdin.buffer.read(headers[b"content-length"]))


def send(**msg):
    raw = json.dumps(dict(jsonrpc="2.0", **msg)).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
    sys.stdout.buffer.flush()


def serve():
    root = None
    docs = {}
    opened = {}
    dirty = set()

    def publish(uri):
        text = docs[uri]
        try:
            issues = inspect(local(uri), text)["diagnostics"]
        except (OSError, ValueError) as exc:
            issues = [
                dict(range=span(0), source="ProDoc", severity=1, message=str(exc))
            ]
        send(
            method="textDocument/publishDiagnostics",
            params=dict(uri=uri, diagnostics=issues),
        )

    while (msg := receive()) is not None:
        method = msg.get("method")
        p = msg.get("params") or {}
        result = None
        try:
            if method == "exit":
                break
            if method == "initialize":
                folders = p.get("workspaceFolders") or []
                base = p.get("rootUri") or (folders[0]["uri"] if folders else None)
                if not base or not local(base).is_dir():
                    raise ValueError("ProDoc 프로젝트 폴더를 열어 주세요.")
                root = local(base)
                result = dict(capabilities=CAPS)
            elif method in ("initialized", "shutdown", "$/cancelRequest", "$/setTrace"):
                pass
            elif not root:
                raise ValueError("initialize required")
            elif method == "prodoc/workflow":
                if p.get("command") != "history":
                    paths = {local(u) for u in p.get("dirtyUris", [])}
                    # Undo may restore the saved buffer without a didSave event.
                    paths.update(local(u) for u in dirty if differs(local(u), docs[u]))
                    conflict = unsaved_dependency(root, paths)
                    if conflict:
                        raise ValueError(
                            f"검토에 사용하는 파일을 먼저 저장하거나 변경을 취소하세요. {conflict}"
                        )
                result = workflow_request(root, p)
            elif method == "workspace/didChangeWatchedFiles":
                for uri in docs:
                    publish(uri)
            elif method and (
                method.startswith("textDocument/") or method == "prodoc/inspect"
            ):
                doc = p["textDocument"]
                uri = doc["uri"]
                path = local(uri)
                if not path.is_relative_to(root):
                    raise ValueError("문서가 프로젝트 밖에 있습니다.")
                # File URI escaping and Windows drive case may vary across requests.
                # Keep the original URI for publishDiagnostics and its matching clear.
                uri = opened.get(path, uri)
                if method == "textDocument/didClose":
                    opened.pop(path, None)
                    docs.pop(uri, None)
                    dirty.discard(uri)
                    send(
                        method="textDocument/publishDiagnostics",
                        params=dict(uri=uri, diagnostics=[]),
                    )
                elif method in (
                    "textDocument/didOpen",
                    "textDocument/didSave",
                    "textDocument/didChange",
                ):
                    if method.endswith("didChange"):
                        docs[uri] = p["contentChanges"][-1]["text"]
                        dirty.add(uri)
                    else:
                        docs[uri] = (
                            doc["text"]
                            if "text" in doc
                            else p["text"]
                            if "text" in p
                            else read_text(path)
                        )
                        if method.endswith("didOpen") and differs(path, docs[uri]):
                            dirty.add(uri)
                        else:
                            dirty.discard(uri)
                    opened[path] = uri
                    publish(uri)
                else:
                    text = docs[uri] if uri in docs else read_text(path)
                    info = inspect(path, text)
                    result = (
                        info
                        if method == "prodoc/inspect"
                        else edit_feature(method, info, text, p.get("position", {}))
                    )
            else:
                raise NotImplementedError(method)
            if "id" in msg:
                send(id=msg["id"], result=result)
        except Exception as exc:
            if "id" in msg:
                send(
                    id=msg["id"],
                    error=dict(
                        code=-32601 if isinstance(exc, NotImplementedError) else -32602,
                        message=str(exc),
                    ),
                )
            else:
                send(method="window/logMessage", params=dict(type=1, message=str(exc)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect", type=Path)
    args = parser.parse_args()
    if args.inspect:
        result = inspect(args.inspect.resolve(), read_text(args.inspect))
        print(json.dumps(result, ensure_ascii=True, indent=2))
        sys.exit(int(bool(result["diagnostics"])))
    serve()
