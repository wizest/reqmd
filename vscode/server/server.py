"""ReqMd language server. One process per workspace folder, stdio by default."""

from __future__ import annotations

import argparse
import json
import queue
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

# The VSIX bundles a build-time copy. Development runs directly against the CLI.
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
if not (here / "reqmd_core.py").exists():
    sys.path.insert(0, str(here.parents[1] / ".codex/skills/reqmd/scripts"))

from features import CAPABILITIES, request  # noqa: E402
from model import OutsideScope, Project, local, offset  # noqa: E402


def receive(stream):
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        if not line.strip():
            break
        key, value = line.split(b":", 1)
        if key.lower() == b"content-length":
            length = int(value)
    if length is None:
        raise ValueError("Missing Content-Length")
    return json.loads(stream.read(length))


def serve(reader, writer):
    inbox = queue.Queue()
    cancelled = set()
    generation = 0

    def listen():
        nonlocal generation
        try:
            while True:
                message = receive(reader)
                if not message:
                    break
                method = message.get("method")
                if method == "$/cancelRequest":
                    cancelled.add(message["params"]["id"])
                    continue
                if method in (
                    "textDocument/didChange",
                    "textDocument/didClose",
                    "workspace/didChangeWatchedFiles",
                ):
                    generation += 1
                inbox.put(message)
                if method == "exit":
                    break
        finally:
            inbox.put(None)

    def send(**msg):
        data = json.dumps(dict(jsonrpc="2.0", **msg), ensure_ascii=False).encode()
        writer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
        writer.flush()

    threading.Thread(target=listen, daemon=True).start()
    db = None
    init_error = "ReqMd server has not been initialized"
    published = set()
    deadline = None
    shutting_down = False

    def publish(results):
        nonlocal published
        for path in published | set(results):
            payload = dict(uri=db.uri(path), diagnostics=results.get(path, []))
            if path in db.versions:
                payload["version"] = db.versions[path]
            send(method="textDocument/publishDiagnostics", params=payload)
        published = set(results)

    while True:
        try:
            msg = inbox.get(
                timeout=None
                if deadline is None
                else max(0, deadline - time.monotonic())
            )
        except queue.Empty:
            deadline = None
            version = generation
            try:
                db.build()
                send(method="reqmd/updated", params={})
                if db.options.get("diagnostics", True):
                    results = db.diagnostics()
                    if generation != version:
                        continue
                    publish(results)
            except Exception:
                traceback.print_exc(file=sys.stderr)
            continue
        if not msg or msg.get("method") == "exit":
            break
        method, params = msg.get("method", ""), msg.get("params") or {}
        rid = msg.get("id")
        try:
            result = None
            if shutting_down:
                if rid is not None:
                    send(
                        id=rid, error=dict(code=-32600, message="Server has shut down")
                    )
                continue
            if rid in cancelled:
                cancelled.discard(rid)
                send(id=rid, error=dict(code=-32800, message="Cancelled"))
                continue
            if method == "initialize":
                if db is not None:
                    raise ValueError("Already initialized")
                root_uri = params.get("rootUri")
                if not root_uri:
                    folders = params.get("workspaceFolders")
                    if (
                        isinstance(folders, list)
                        and folders
                        and isinstance(folders[0], dict)
                    ):
                        root_uri = folders[0].get("uri")
                if not isinstance(root_uri, str) or not root_uri:
                    raise ValueError(
                        "Missing rootUri or workspaceFolders[0].uri. Open a project folder."
                    )
                root = local(root_uri)
                if not root.is_dir():
                    raise ValueError(f"Workspace folder not found: {root}")
                options = params.get("initializationOptions") or {}
                if not isinstance(options, dict):
                    raise ValueError("Invalid initializationOptions")
                db = Project(root, options)
                capabilities = CAPABILITIES.copy()
                if db.options.get("clientCommands"):
                    capabilities.pop("executeCommandProvider")
                result = dict(capabilities=capabilities, serverInfo=dict(name="ReqMd"))
            elif method == "shutdown":
                shutting_down = True
                deadline = None
            elif db is None:
                if rid is not None:
                    send(id=rid, error=dict(code=-32002, message=init_error))
                continue
            elif method == "initialized":
                db.load()
                deadline = time.monotonic()
            elif method in (
                "textDocument/didOpen",
                "textDocument/didChange",
                "textDocument/didClose",
            ):
                doc = params["textDocument"]
                path = db.path(doc["uri"])
                if method.endswith("Close"):
                    db.versions.pop(path, None)
                    db.reload(path)
                else:
                    if (
                        method.endswith("Change")
                        and path in db.versions
                        and doc["version"] <= db.versions[path]
                    ):
                        continue
                    text = doc.get("text", db.text.get(path, ""))
                    for change in params.get("contentChanges", []):
                        r = change.get("range")
                        if r:
                            text = (
                                text[: offset(text, r["start"])]
                                + change["text"]
                                + text[offset(text, r["end"]) :]
                            )
                        else:
                            text = change["text"]
                    db.versions[path] = doc["version"]
                    db.put(path, text)
                deadline = time.monotonic() + 0.1
            elif method == "workspace/didChangeWatchedFiles":
                for change in params["changes"]:
                    try:
                        db.reload(db.path(change["uri"]))
                    except ValueError:
                        continue
                deadline = time.monotonic() + 0.15
            elif method == "reqmd/validate":
                results = db.diagnostics()
                publish(results)
                result = (
                    db.summary(results)
                    if params.get("summary")
                    else sum(map(len, results.values()))
                )
            elif rid is not None:
                result = request(db, method, params)
                if (
                    method.startswith("reqmd/")
                    and method != "reqmd/source"
                    and result is None
                ):
                    send(
                        id=rid,
                        error=dict(
                            code=-32601, message=f"Unsupported method: {method}"
                        ),
                    )
                    continue
            if rid is not None:
                if rid in cancelled:
                    cancelled.discard(rid)
                    send(id=rid, error=dict(code=-32800, message="Cancelled"))
                else:
                    send(id=rid, result=result)
        except Exception as exc:
            if not isinstance(exc, ValueError):
                traceback.print_exc(file=sys.stderr)
            if method in ("initialize", "initialized"):
                init_error = f"ReqMd initialization failed: {exc}"
                if method == "initialized" and db is not None:
                    db.temp.cleanup()
                    db = None
                    deadline = None
                if rid is None:
                    send(
                        method="window/logMessage",
                        params=dict(type=1, message=init_error),
                    )
            if rid is not None:
                if isinstance(exc, OutsideScope) and method.startswith("textDocument/"):
                    send(id=rid, result=None)
                else:
                    message = init_error if method == "initialize" else str(exc)
                    send(id=rid, error=dict(code=-32602, message=message))
    if db:
        db.temp.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tcp", type=int, help="Optional loopback port")
    args = parser.parse_args()
    if args.tcp:
        with socket.create_server(("127.0.0.1", args.tcp)) as sock:
            conn, _ = sock.accept()
            with conn:
                serve(conn.makefile("rb"), conn.makefile("wb"))
    else:
        serve(sys.stdin.buffer, sys.stdout.buffer)
