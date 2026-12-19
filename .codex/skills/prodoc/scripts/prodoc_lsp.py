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
    analyze,
)
from diagnostics import failure, render, issue, span, units
import workflow

HELP = {
    "requirement_specs": "작성 기준입니다. 색인 경로 아래에 문서가 충족할 실제 요구사항 ID를 나열하세요.",
    "evidence": "지식 ID · F12로 최신 승인 또는 폐기 이력을 확인하세요. 폐기된 사실로 요구사항을 정당화할 수 없습니다.",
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

    data, criteria, rows, info["diagnostics"] = analyze(path, text)
    if not data:
        return info

    def link(kind, label, target, n, dest=0):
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

    indexes = set()
    for c in criteria:
        if c.ref not in indexes:
            link("requirement_specs", c.ref, c.index, rows["requirement_specs", c.ref])
            indexes.add(c.ref)
        if not c.error:
            link(
                "criterion",
                c.ident,
                c.source,
                rows["requirement_specs", c.ref, c.ident],
                c.source_line - 1,
            )
    for ref in data["knowledge_files"]:
        link(
            "knowledge_files",
            ref,
            (path.parent / ref).resolve(),
            rows["knowledge_files", ref],
        )
    if "evidence" in data:
        info["evidence"] = data["evidence"]
        for fact in data["evidence"]["links"]:
            link(
                "evidence",
                fact["id"],
                (path.parent / fact["file"]).resolve(),
                fact["row"],
                fact["line"] - 1,
            )
            info["links"][-1].update(
                status=fact["status"], version=fact["version"], section=fact["section"]
            )
    for kind, refs in data["propagation_docs"].items():
        for ref in refs:
            link(
                kind,
                ref,
                (path.parent / ref).resolve(),
                rows["propagation_docs", kind, ref],
            )
    info["sections"] = [
        {k: s[k] for k in ("id", "title", "start_line", "end_line")}
        for s in extract(path, text)
    ]
    return info


def edit_feature(method, info, text, pos):
    n = pos.get("line", 0)
    lines = text.splitlines()
    if method == "textDocument/hover":
        messages = [
            d["message"]
            for d in info["diagnostics"]
            if d["range"]["start"]["line"] == n
        ]
        if messages:
            return {"contents": {"kind": "plaintext", "value": "\n\n".join(messages)}}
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
        or (
            n >= (frontmatter_end(lines) or len(lines))
            and not any(
                entry["kind"] == "evidence" and entry["range"]["start"]["line"] == n
                for entry in info["links"]
            )
        )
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
        if link and link["kind"] == "evidence":
            tip += f" · {link['section']} → {link['label']} · {link['status']} v{link['version']} · {link['line'] + 1}행"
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
        args.replace = params.get("replace", [])
        args.confirm_replacement = params.get("confirmReplacement", False)
        args.trace = params.get("trace", [])
        args.cite = params.get("cite", [])
    result = workflow.run(args)
    if op == "next" and result["task"]:
        for peer in result["task"]["related_inputs"]:
            if peer["status"] == "current":
                peer["uri"] = (root / peer["source"]).as_uri()
    return result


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
                issue(local(uri), text.splitlines(), 0, "PD002", "file.read", str(exc))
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
            detail = failure(exc, root, p.get("command", method))
            if "id" in msg:
                send(
                    id=msg["id"],
                    error=dict(
                        code=-32601 if isinstance(exc, NotImplementedError) else -32602,
                        message=render(detail),
                        data=detail,
                    ),
                )
            else:
                send(
                    method="window/logMessage",
                    params=dict(type=1, message=render(detail)),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect", type=Path)
    mode.add_argument(
        "--diagnose",
        type=Path,
        help="Return only the first blocking issue and the issue count",
    )
    args = parser.parse_args()
    if args.inspect or args.diagnose:
        sys.stdout.reconfigure(encoding="utf-8")
        path = (args.inspect or args.diagnose).resolve()
        try:
            result = inspect(path, read_text(path))
        except (OSError, ValueError) as exc:
            result = dict(
                prodoc=None,
                uri=path.as_uri(),
                links=[],
                sections=[],
                diagnostics=[issue(path, [], 0, "PD002", "file.read", str(exc))],
            )
        problems = result["diagnostics"]
        if args.diagnose:
            result = dict(
                prodoc=result["prodoc"],
                count=len(problems),
                first=problems[0]["data"] if problems else None,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(int(bool(problems)))
    serve()
