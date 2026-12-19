"""Exercise the real isolated stdio endpoint and skill JSON mode."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / ".codex/skills/prodoc/scripts/prodoc_lsp.py"


class Protocol(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "한글 %20"
        for src, dest in [
            ("example-project", self.root),
            ("example-aspice", self.root.parent / "example-aspice"),
        ]:
            shutil.copytree(
                ROOT / "reqmd" / src,
                dest,
                ignore=shutil.ignore_patterns("*.pdf", ".prodoc"),
            )
        self.file = self.root / "System_Requirements.md"
        self.text = self.file.read_text(encoding="utf-8-sig")
        self.doc = {"uri": self.file.as_uri()}
        self.init = (
            "initialize",
            dict(rootUri=None, workspaceFolders=[{"uri": self.root.as_uri()}]),
        )
        self.open = (
            "textDocument/didOpen",
            dict(textDocument=dict(self.doc, text=self.text)),
        )

    def exchange(self, *requests):
        data = b""
        for idx, (method, params) in enumerate([*requests, ("exit", {})]):
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if "/did" not in method and method != "exit":
                msg["id"] = idx
            b = json.dumps(msg).encode()
            data += f"Content-Length: {len(b)}\r\n\r\n".encode() + b
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SERVER)],
            input=data,
            capture_output=True,
            timeout=30,
            check=True,
        )
        self.assertFalse(result.stderr, result.stderr)
        out = result.stdout
        responses = []
        while out:
            header, out = out.split(b"\r\n\r\n", 1)
            length = int(header.split(b":")[1])
            responses.append(json.loads(out[:length]))
            out = out[length:]
        return responses

    def test_editor_and_skill_agree(self):
        at = dict(textDocument=self.doc, position=dict(line=4, character=7))
        result = self.exchange(
            self.init,
            self.open,
            ("prodoc/inspect", at),
            ("textDocument/definition", at),
            ("textDocument/hover", at),
            ("textDocument/documentSymbol", at),
            ("textDocument/completion", dict(at, position={"line": 15})),
        )
        self.assertEqual(result[1]["params"]["diagnostics"], [])
        skill = subprocess.check_output(
            [sys.executable, "-I", "-B", str(SERVER), "--inspect", str(self.file)]
        )
        self.assertEqual(result[2]["result"], json.loads(skill))
        self.assertIn("SYS_2", result[3]["result"]["uri"])
        self.assertIn("원문", result[4]["result"]["contents"]["value"])
        self.assertEqual(len(result[5]["result"]), 5)
        self.assertIn("upstream", [x["label"] for x in result[6]["result"]])
        self.assertFalse((self.root / ".prodoc").exists())

    def test_unsaved_and_recovery(self):
        result = self.exchange(
            self.init,
            self.open,
            (
                "textDocument/didChange",
                dict(
                    textDocument=self.doc,
                    contentChanges=[
                        {"text": self.text.replace("SYS_2_BP_1", "UNKNOWN")}
                    ],
                ),
            ),
            ("prodoc/workflow", {"command": "init"}),
            ("textDocument/didSave", dict(textDocument=self.doc, text=self.text)),
            ("prodoc/workflow", {"command": "init"}),
            ("prodoc/workflow", {"command": "next"}),
        )
        self.assertEqual(
            result[2]["params"]["diagnostics"][0]["range"]["start"]["line"], 4
        )
        self.assertIn("저장", result[3]["error"]["message"])
        self.assertEqual(result[4]["params"]["diagnostics"], [])
        self.assertEqual(result[5]["result"]["initialized"], 10)
        self.assertEqual(result[6]["result"]["pending"], 0)

    def test_invalid_and_plain(self):
        plain = {"uri": (self.root / "README.md").as_uri()}
        r = self.exchange(
            ("initialize", {}),
            self.init,
            ("prodoc/inspect", dict(textDocument=plain)),
            ("prodoc/workflow", {"command": "scan"}),
            ("prodoc/unknown", {}),
        )
        self.assertIn("폴더", r[0]["error"]["message"])
        self.assertFalse(r[2]["result"]["prodoc"])
        self.assertIn("init", r[3]["error"]["message"])
        self.assertEqual(r[4]["error"]["code"], -32601)

    def test_dirty_files_respect_external_dependencies(self):
        facts = self.root.parent / "shared %20.txt"
        facts.write_text("evidence", encoding="utf8")
        self.file.write_text(
            self.text.replace("Project_Knowledge.md", "../shared %20.txt"),
            encoding="utf8",
        )
        external = self.root.parent / "example-aspice"
        shared = [facts, external / "@.md", next(external.glob("SYS_2_*.md"))]

        def request(path):
            return ("prodoc/workflow", dict(command="scan", dirtyUris=[path.as_uri()]))

        result = self.exchange(
            self.init,
            ("prodoc/workflow", {"command": "init"}),
            request(self.root.parent / "unrelated.md"),
            *(request(path) for path in shared),
        )
        self.assertEqual(result[2]["result"]["pending"], 0)
        for path, answer in zip(shared, result[3:], strict=True):
            self.assertIn(path.name, answer["error"]["message"])

    def test_undo_and_dirty_open(self):
        change = (
            "textDocument/didChange",
            dict(
                textDocument=self.doc,
                contentChanges=[{"text": self.text.replace("\n", "\r\n")}],
            ),
        )
        result = self.exchange(
            self.init,
            ("prodoc/workflow", {"command": "init"}),
            (
                "textDocument/didOpen",
                dict(textDocument=dict(self.doc, text=self.text + "draft")),
            ),
            ("prodoc/workflow", {"command": "scan"}),
            ("prodoc/workflow", {"command": "history"}),
            change,
            ("prodoc/workflow", {"command": "scan"}),
        )
        self.assertIn("저장", result[3]["error"]["message"])
        self.assertEqual(result[4]["result"][0]["event"], "init")
        self.assertEqual(result[-1]["result"]["pending"], 0)

    def test_uri_alias_reuses_buffer_and_closes_dirty_document(self):
        alias = {"uri": self.doc["uri"].replace("System", "%53ystem")}
        draft = self.text.replace("SYS_2_BP_1", "UNKNOWN")
        result = self.exchange(
            self.init,
            self.open,
            (
                "textDocument/didChange",
                dict(textDocument=self.doc, contentChanges=[{"text": draft}]),
            ),
            ("prodoc/inspect", dict(textDocument=alias)),
            ("textDocument/didClose", dict(textDocument=alias)),
            ("prodoc/workflow", {"command": "init"}),
        )
        self.assertEqual(
            result[3]["result"]["diagnostics"], result[2]["params"]["diagnostics"]
        )
        self.assertEqual(result[4]["params"]["uri"], self.doc["uri"])
        self.assertEqual(result[5]["result"]["initialized"], 10)

    def test_windows_uri_decodes_once(self):
        script = r"""
import sys, nturl2path
from pathlib import PureWindowsPath
from types import SimpleNamespace
sys.path.insert(0,sys.argv[1])
import prodoc_lsp as lsp
class Windows(PureWindowsPath):
    def resolve(self):return self
lsp.os=SimpleNamespace(name="nt")
lsp.Path=Windows
lsp.url2pathname=nturl2path.url2pathname
for drive in ("C:","c%3A","C%3a"):
    uri="file:///"+drive+"/Work/%ED%95%9C%EA%B8%80%20%2520%25%23.md"
    assert lsp.local(uri)==Windows("C:/Work/한글 %20%#.md")
"""
        subprocess.run(
            [sys.executable, "-I", "-B", "-c", script, str(SERVER.parent)], check=True
        )

    def test_repair_steps_are_consistent(self):
        bad = self.text.replace("SYS_2_BP_1", "SYS_2_BP_11")
        r = self.exchange(
            self.init,
            ("textDocument/didOpen", dict(textDocument=dict(self.doc, text=bad))),
            (
                "textDocument/hover",
                dict(textDocument=self.doc, position={"line": 4, "character": 9}),
            ),
            ("prodoc/workflow", {"command": "init"}),
        )
        d = r[1]["params"]["diagnostics"][0]
        self.assertEqual(d["message"], r[2]["result"]["contents"]["value"])
        for label in (
            "검사 기준",
            "확인된 값",
            "위치",
            "수정 순서",
            "중단 조건",
            "재검증",
        ):
            self.assertIn(label, d["message"])
        self.assertEqual(d["data"]["line"], 5)
        self.assertIn("SYS_2_BP_1", d["data"]["candidates"])
        self.assertEqual(r[3]["error"]["data"]["rule"], "workflow.unsaved")

    def test_ledger_definition_and_hover(self):
        ledger = self.root / "facts.knowledge.jsonl"
        row = dict(
            id="K1",
            version=1,
            scope="car",
            authority="team",
            source="decision",
            text="limit",
            status="approved",
            effective="2020-01-01",
        )
        ledger.write_text(json.dumps(row) + "\n" + json.dumps(dict(row, version=2)))
        text = self.text.replace(
            "    - Project_Knowledge.md", "    - facts.knowledge.jsonl"
        )
        text = text.replace(
            "support is unavailable,",
            "support is unavailable,\n<!-- prodoc-evidence: K1 -->\n",
        )
        at = dict(
            textDocument=self.doc,
            position=dict(
                line=text.splitlines().index("<!-- prodoc-evidence: K1 -->"),
                character=23,
            ),
        )
        result = self.exchange(
            self.init,
            ("textDocument/didOpen", dict(textDocument=dict(self.doc, text=text))),
            ("textDocument/definition", at),
            ("textDocument/hover", at),
        )
        self.assertEqual(result[2]["result"]["uri"], ledger.as_uri())
        self.assertEqual(result[2]["result"]["range"]["start"]["line"], 1)
        self.assertIn("approved v2", result[3]["result"]["contents"]["value"])

    def test_same_target_current_and_expired_links(self):
        def request(command, **kwargs):
            return self.exchange(
                self.init, ("prodoc/workflow", dict(command=command, **kwargs))
            )[1]["result"]

        header = (
            self.text.split("  propagation_docs:")[0]
            + "  propagation_docs:\n    downstream:\n      - System_Requirements.md\n---\n"
        )
        for key in ("A", "C"):
            (self.root / f"{key}.md").write_text(
                header + f"## [{key}_ID](@) Test\n", encoding="utf8"
            )
        request("init")
        for key in ("A", "C"):
            with (self.root / f"{key}.md").open("a", encoding="utf8") as f:
                f.write("New requirement\n")
        for key in ("A", "C"):
            task = request("next")["task"]
            self.assertEqual(task["target"], key + ".md")
            request(
                "finish",
                token=task["token"],
                mode="changed",
                summary="review",
                cite=["Project_Knowledge.md#1"],
            )
        peer = request("next")["task"]["related_inputs"][0]
        self.assertEqual(peer["uri"], (self.root / "C.md").as_uri())
        self.assertEqual(peer["source_lines"]["C_ID"][0], len(header.splitlines()) + 1)
        with (self.root / "C.md").open("a", encoding="utf8") as f:
            f.write("More edits\n")
        stale = request("next")["task"]["related_inputs"][0]
        self.assertEqual(stale["status"], "stale")
        self.assertNotIn("uri", stale)
        self.assertNotIn("source_lines", stale)
