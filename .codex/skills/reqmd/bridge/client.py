"""Read-only ReqMd agent queries over a private, persistent stdio LSP session."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

SKILL = Path(__file__).resolve().parents[1]
SERVER = SKILL.parents[2] / "vscode/server/server.py"
sys.path.insert(0, str(SKILL / "scripts"))

from move_requirement import blocks  # noqa: E402
from reqmd_core import traverse, windows_drive_path  # noqa: E402


def receive(stream, replies):
    try:
        while True:
            header = stream.readline()
            if not header:
                break
            size = int(header.split(b":", 1)[1])
            while stream.readline().strip():
                pass
            message = json.loads(stream.read(size))
            if "id" in message:
                replies.put(message)
    finally:
        replies.put(None)


class LanguageServer:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir() or not SERVER.is_file():
            raise ValueError(
                "Expected project directory and repository vscode/server/server.py"
            )
        self.proc = None
        self.number = 0
        self.files = {}
        self.lock = threading.Lock()

    def send(self, method, params, wait=True):
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if wait:
            self.number += 1
            msg["id"] = self.number
        payload = json.dumps(msg).encode()
        self.proc.stdin.write(
            f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload
        )
        self.proc.stdin.flush()
        if not wait:
            return
        try:
            reply = self.replies.get(timeout=60)
        except queue.Empty:
            self.close(force=True)
            raise TimeoutError("ReqMd LSP response timed out")
        if not reply or reply["id"] != self.number:
            raise RuntimeError("ReqMd LSP connection interrupted")
        if "error" in reply:
            raise ValueError(reply["error"]["message"])
        return reply["result"]

    def close(self, force=False):
        proc, self.proc = self.proc, None
        if not proc:
            return
        if force and proc.poll() is None:
            proc.kill()
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()

    def sync(self):
        files = {}
        skip = {
            ".git",
            ".codex",
            ".agents",
            ".venv",
            "node_modules",
            "__pycache__",
            ".vscode-test",
        }
        for base, dirs, names in os.walk(self.root):
            dirs[:] = [
                d for d in dirs if d not in skip and not (Path(base) / d).is_symlink()
            ]
            for name in names:
                path = Path(base) / name
                if name.endswith(".md") and not path.is_symlink():
                    stat = path.stat()
                    files[path] = (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
        if not self.proc or self.proc.poll() is not None:
            self.close()
            self.replies = queue.Queue()
            self.proc = subprocess.Popen(
                [sys.executable, "-B", str(SERVER)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                cwd=SERVER.parent,
            )
            threading.Thread(
                target=receive, args=(self.proc.stdout, self.replies), daemon=True
            ).start()
            self.send(
                "initialize",
                dict(
                    rootUri=self.root.as_uri(),
                    capabilities={},
                    initializationOptions=dict(diagnostics=False, exclude=list(skip)),
                ),
            )
            self.send("initialized", {}, False)
        elif files != self.files:
            changes = [
                dict(
                    uri=p.as_uri(),
                    type=3 if p not in files else 1 if p not in self.files else 2,
                )
                for p in files.keys() | self.files.keys()
                if files.get(p) != self.files.get(p)
            ]
            self.send("workspace/didChangeWatchedFiles", dict(changes=changes), False)
        self.files = files

    def path(self, uri):
        parsed = urlparse(uri)
        if parsed.scheme != "file" or parsed.netloc:
            raise ValueError("Expected local LSP location")
        path = windows_drive_path(parsed.path) if os.name == "nt" else parsed.path
        return Path(url2pathname(path)).resolve().relative_to(self.root)

    def location(self, loc):
        return dict(
            file=self.path(loc["uri"]).as_posix(),
            line=loc["range"]["start"]["line"] + 1,
        )

    def section(self, node):
        loc = self.location(node["location"])
        if node["kind"] == "identifier" and Path(loc["file"]).name == "@.md":
            return None
        text = (self.root / loc["file"]).read_text(encoding="utf-8-sig")
        start = sum(len(s) for s in text.splitlines(True)[: loc["line"] - 1])
        stop = next(
            (a for a, _, kind in blocks(text) if a > start and kind == "heading"),
            len(text),
        )
        return text[start:stop].rstrip()

    def query(
        self,
        tool,
        selector="",
        limit=20,
        offset=0,
        revision="HEAD",
        draft=None,
        file="",
    ):
        with self.lock:
            self.sync()
            if not (1 <= limit <= 100 and offset >= 0):
                raise ValueError("Use limit 1..100 and non-negative offset")

            def page(rows):
                return dict(
                    total=len(rows), offset=offset, items=rows[offset : offset + limit]
                )

            if tool == "task_context":
                return self.send(
                    "reqmd/taskContext", dict(selector=selector, draft=draft, file=file)
                )
            if draft is not None or file:
                raise ValueError("Draft options require task_context")
            if tool == "validate_requirements":
                report = self.send(
                    "workspace/executeCommand",
                    dict(command="reqmd.server.validate", arguments=["summary"]),
                )
                rows = [
                    dict(
                        file=self.path(uri).as_posix(),
                        line=d["range"]["start"]["line"] + 1,
                        severity=d["severity"],
                        **d["data"],
                        code=d["code"],
                        message=d["data"]["evidence"],
                    )
                    for uri, problems in report["diagnostics"].items()
                    for d in problems
                ]
                rows.sort(
                    key=lambda r: (
                        r["priority"],
                        r["file"],
                        r["line"],
                        r["code"],
                        r["message"],
                    )
                )
                return dict(**report["summary"], **page(rows))
            if tool == "preview_indexes":
                edits = self.send("reqmd/preview", {})
                rows = []
                for edit in edits:
                    name = self.path(edit["uri"]).as_posix()
                    diff = "".join(
                        difflib.unified_diff(
                            (edit["before"] or "").splitlines(True),
                            edit["after"].splitlines(True),
                            fromfile=name,
                            tofile=name,
                            n=1,
                        )
                    )
                    rows.append(
                        dict(file=name, diff=diff[:6000], truncated=len(diff) > 6000)
                    )
                return page(rows)
            if tool == "compare_baseline":
                result = self.send("reqmd/baseline", dict(revision=revision))
                result["impact"] = [
                    dict(id=k, depth=d)
                    for k, d in sorted(
                        result["impact"].items(), key=lambda pair: (pair[1], pair[0])
                    )
                ]
                return {k: page(v) for k, v in result.items()}
            nodes = {
                n["id"]: n for n in self.send("reqmd/nodes", {"includeConflicts": True})
            }

            def brief(n):
                return dict(
                    id=n["id"],
                    label=n["label"],
                    title=n["title"],
                    kind=n["kind"],
                    **({"status": "conflict"} if n.get("conflict") else {}),
                    **self.location(n["location"]),
                )

            if tool == "search_symbols":
                return page(
                    [
                        brief(nodes[k])
                        for k in sorted(nodes)
                        if selector.casefold()
                        in (
                            k + " " + nodes[k]["label"] + " " + nodes[k]["title"]
                        ).casefold()
                    ]
                )
            key = selector.replace("/@#", "/@.md#").replace("/=#", "/=.md#")
            if key.startswith(("@#", "=#")):
                key = key[0] + ".md" + key[1:]
            matches = [
                n for n in nodes.values() if n["label"] == selector or key == n["id"]
            ]
            if len(matches) != 1:
                return dict(
                    status="ambiguous" if matches else "not_found",
                    **page([brief(n) for n in matches]),
                )
            node = matches[0]
            if node.get("conflict"):
                return dict(status="conflict", id=node["id"])
            if tool == "get_requirement":
                section = self.section(node)
                if section is None:
                    return dict(status="missing_source", **brief(node))
                return dict(
                    **brief(node),
                    section=section[:16000],
                    truncated=len(section) > 16000,
                    neighbors=page(node["neighbors"]),
                )
            if tool == "find_references":
                loc = node["location"]
                refs = self.send(
                    "textDocument/references",
                    dict(
                        textDocument=dict(uri=loc["uri"]),
                        position=loc["range"]["start"],
                        context=dict(includeDeclaration=True),
                    ),
                )
                return page([self.location(r) for r in refs])
            if tool in ("analyze_impact", "get_related_context"):
                graph = {k: v["neighbors"] for k, v in nodes.items()}
                rows = [
                    dict(**brief(nodes[k]), depth=d, via=previous)
                    for previous, k, d in traverse(graph, [node["id"]])
                ]
                result = page(rows)
                if tool == "get_related_context":
                    for item in result["items"]:
                        section = self.section(nodes[item["id"]])
                        if section is None:
                            item.update(status="missing_source")
                            continue
                        item.update(
                            section=section[:1500], truncated=len(section) > 1500
                        )
                return dict(origin=brief(node), **result)
            raise ValueError("Unknown tool")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("tool")
    parser.add_argument("selector", nargs="?", default="")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument(
        "--draft", action="store_true", help="Read a proposed section from stdin"
    )
    parser.add_argument(
        "--file", default="", help="Project-relative destination for an addition"
    )
    parser.add_argument("--revision", default="HEAD")
    opts = vars(parser.parse_args())
    opts["draft"] = sys.stdin.read() if opts["draft"] else None
    client = LanguageServer(opts.pop("root"))
    try:
        print(
            json.dumps(
                client.query(**opts),
                ensure_ascii=False,
                indent=None if opts["tool"] == "task_context" else 2,
            )
        )
    finally:
        client.close()
