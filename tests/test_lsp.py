"""Integration checks for ReqMd LSP and its read-only edit plans."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "vscode/server/server.py"


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        shutil.copytree(ROOT / "reqmd/example", self.root, dirs_exist_ok=True)
        self.proc = subprocess.Popen(
            [sys.executable, "-B", SERVER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.addCleanup(self.stop)
        self.counter = 0
        self.messages = []

    def stop(self):
        if self.proc.poll() is None:
            self.call("shutdown")
            self.notify("exit")
            self.proc.wait(timeout=5)
        self.proc.stdin.close()
        self.proc.stdout.close()

    def send(self, msg):
        payload = json.dumps(dict(jsonrpc="2.0", **msg)).encode()
        self.proc.stdin.write(
            f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload
        )
        self.proc.stdin.flush()

    def notify(self, method, **params):
        self.send(dict(method=method, params=params))

    def call(self, method, **params):
        self.counter += 1
        self.send(dict(method=method, params=params, id=self.counter))
        while True:
            header = self.proc.stdout.readline()
            self.assertTrue(header.startswith(b"Content-Length:"), header)
            self.proc.stdout.readline()
            msg = json.loads(self.proc.stdout.read(int(header.split(b":")[1])))
            if msg.get("id") == self.counter:
                if "error" in msg:
                    raise ValueError(msg["error"]["message"])
                return msg["result"]
            self.messages.append(msg)


class Protocol(ServerTest):
    def setUp(self):
        super().setUp()
        result = self.call(
            "initialize",
            rootUri=self.root.as_uri(),
            # Explicit validation must publish even without background diagnostics.
            initializationOptions={"diagnostics": False},
        )
        self.assertTrue(result["capabilities"]["renameProvider"]["prepareProvider"])
        self.notify("initialized")
        self.file = self.root / "sw/SwReq.md"
        self.doc = dict(uri=self.file.as_uri())
        self.text = self.file.read_text(encoding="utf-8-sig")
        self.pos = dict(line=7, character=7)

    def test_navigation_and_rename(self):
        args = dict(textDocument=self.doc, position=self.pos)
        definition = self.call("textDocument/definition", **args)
        self.assertIn("/sw/%40.md", definition["uri"])
        back = self.call(
            "textDocument/definition",
            textDocument=dict(uri=definition["uri"]),
            position=definition["range"]["start"],
        )
        self.assertEqual(back["uri"], self.doc["uri"])
        self.assertIn(
            "Priority", self.call("textDocument/hover", **args)["contents"]["value"]
        )
        self.assertTrue(self.call("textDocument/documentLink", textDocument=self.doc))
        self.assertTrue(self.call("workspace/symbol", query="SW_BLC_CONTROL"))
        changes = self.call("textDocument/rename", newName="SW_ALTERNATE", **args)[
            "changes"
        ]
        self.assertGreaterEqual(len(changes), 3)
        self.assertTrue(
            any("#sw_alternate-" in v[0]["newText"] for v in changes.values())
        )
        self.assertEqual(self.file.read_text(encoding="utf-8-sig"), self.text)
        with self.assertRaises(ValueError):
            self.call("textDocument/rename", newName="SW_BLC_PEDAL_ON", **args)

    def test_overlay_utf16_and_quickfix(self):
        self.notify(
            "textDocument/didOpen",
            textDocument=dict(**self.doc, version=1, text=self.text),
        )
        pos = dict(line=16, character=0)
        self.notify(
            "textDocument/didChange",
            textDocument=dict(**self.doc, version=2),
            contentChanges=[
                dict(range=dict(start=pos, end=pos), text="😀 [fresh](=)\n")
            ],
        )
        self.assertGreater(self.call("reqmd/validate"), 0)
        changes = self.call("reqmd/preview")
        self.assertTrue(any("## fresh" in c["after"] for c in changes))
        self.assertEqual(self.file.read_text(encoding="utf-8-sig"), self.text)
        actions = self.call(
            "textDocument/codeAction",
            textDocument=self.doc,
            context=dict(diagnostics=[dict(source="ReqMd", code="REQMD010")]),
        )
        self.assertEqual(actions[0]["command"]["command"], "reqmd.update")
        self.notify("textDocument/didClose", textDocument=self.doc)
        self.assertEqual(self.call("reqmd/preview"), [])

    def test_graph_edit_and_move_are_previews(self):
        items = self.call("reqmd/nodes")
        one = "sw/@.md#sw_blc_control"
        two = "sys/@.md#sys_blc_control"
        self.assertIn(two, next(x for x in items if x["id"] == one)["neighbors"])
        changes = self.call("reqmd/preview", relation=[one, two], remove=True)
        self.assertEqual(len(changes), 2)
        other = next(
            n
            for n in items
            if n["kind"] == "identifier"
            and n["id"] != one
            and one not in n["neighbors"]
        )
        added = self.call("reqmd/preview", relation=[one, other["id"]], remove=False)
        self.assertEqual(len(added), 1)
        self.assertIn(other["label"], added[0]["after"])
        with self.assertRaises(ValueError):
            self.call("reqmd/preview", relation=[one, one], remove=False)
        moved = self.call("reqmd/preview", selector=one, destination="new/Control.md")
        self.assertTrue(any(c["uri"].endswith("/new/Control.md") for c in moved))
        self.assertFalse((self.root / "new").exists())
        self.assertEqual(self.call("reqmd/preview"), [])

    def test_git_uses_buffer_and_both_graphs(self):
        for args in (
            ["init", "-q"],
            ["add", "."],
            [
                "-c",
                "user.name=test",
                "-c",
                "user.email=test@example.org",
                "commit",
                "-qm",
                "baseline",
            ],
        ):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        self.assertEqual(self.call("reqmd/baseline", revision="HEAD")["changes"], [])
        self.notify(
            "textDocument/didOpen",
            textDocument=dict(
                **self.doc,
                version=1,
                text=self.text.replace("Status: Draft", "Status: Approved", 1),
            ),
        )
        result = self.call("reqmd/baseline", revision="HEAD")
        self.assertEqual(result["impact"]["sw/@.md#sw_blc_control"], 0)
        self.assertEqual(result["impact"]["sys/@.md#sys_blc_control"], 1)
        self.assertTrue(any(d > 1 for d in result["impact"].values()))
        self.assertEqual(result["lost"], [])

    def test_outline_ignores_code_and_old_versions(self):
        text = """## [LOCAL](@)
`start
[not_a_helper](=)` [visible](=)
### Notes
[general](=)
~~~md
## [FAKE](@)
"""
        self.notify(
            "textDocument/didOpen", textDocument=dict(**self.doc, version=3, text=text)
        )
        self.notify(
            "textDocument/didChange",
            textDocument=dict(**self.doc, version=2),
            contentChanges=[dict(text="")],
        )
        outline = self.call("textDocument/documentSymbol", textDocument=self.doc)
        self.assertEqual([s["name"] for s in outline], ["LOCAL"])
        self.assertEqual([s["name"] for s in outline[0]["children"]], ["visible"])
        diagnostics = self.call(
            "workspace/executeCommand", command="reqmd.server.validate"
        )
        self.assertIn("REQMD009", {d["code"] for d in diagnostics[self.doc["uri"]]})

    def test_duplicate_blocks_navigation_and_rename(self):
        self.notify(
            "textDocument/didOpen",
            textDocument=dict(
                **self.doc,
                version=1,
                text=self.text + "\n## [SW_BLC_CONTROL](@) duplicate\n",
            ),
        )
        args = dict(textDocument=self.doc, position=self.pos)
        self.assertIsNone(self.call("textDocument/definition", **args))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.call("textDocument/rename", newName="OTHER", **args)
        self.assertFalse(self.call("workspace/symbol", query="SW_BLC_CONTROL"))
        self.assertGreater(self.call("reqmd/validate"), 0)
        self.assertTrue(
            any(
                d["code"] == "REQMD008"
                for m in self.messages
                for d in m["params"].get("diagnostics", [])
            )
        )

    def test_anchor_conflict_visible_without_index(self):
        uri = (self.root / "New.md").as_uri()
        self.notify(
            "textDocument/didOpen",
            textDocument=dict(
                uri=uri, version=1, text="## [NEW](@)\n[=Lamp](=) [=lamp](=)"
            ),
        )
        report = self.call("workspace/executeCommand", command="reqmd.server.validate")
        self.assertIn("REQMD007", {d["code"] for d in report[uri]})
        with self.assertRaisesRegex(ValueError, "conflicting anchor"):
            self.call("reqmd/preview")

    def test_separate_workspace_does_not_leak_into_scope(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other).resolve() / "External.md"
            self.notify(
                "textDocument/didOpen",
                textDocument=dict(
                    uri=outside.as_uri(), version=1, text="## [EXTERNAL](@)\n"
                ),
            )
            self.assertFalse(self.call("workspace/symbol", query="EXTERNAL"))
            self.assertIsNone(
                self.call(
                    "textDocument/documentSymbol",
                    textDocument=dict(uri=outside.as_uri()),
                )
            )
            self.assertEqual(self.call("reqmd/preview"), [])
            self.assertFalse(outside.exists())

    def test_context_uses_unsaved_overlay(self):
        self.notify(
            "textDocument/didOpen",
            textDocument=dict(
                **self.doc,
                version=1,
                text=self.text.replace("Status: Draft", "Status: Pending", 1),
            ),
        )
        value = self.call("reqmd/taskContext", selector="sw/@#sw_blc_control")
        self.assertIn("Status: Pending", value["section"])
        self.assertNotIn("Status: Pending", self.file.read_text(encoding="utf-8"))
        self.assertGreater(value["direct"], 0)

    def test_diagnostic_guides_are_specific_and_positioned(self):
        uri = (self.root / "Guide.md").as_uri()
        text = """## [GUIDE](@)
```yaml
Priority: Must
Priority: Should
```
`ignore
[bad](=#no)`
[signal](=#wrong)
[YAML](@)
## [OTHER](../sys/@) Other
"""
        self.notify(
            "textDocument/didOpen", textDocument=dict(uri=uri, version=1, text=text)
        )
        report = self.call("workspace/executeCommand", command="reqmd.server.validate")
        rules = {d["data"]["rule"]: d for d in report[uri]}
        for rule, code, line in [
            ("duplicate_yaml_key", "REQMD009", 2),
            ("label_fragment", "REQMD005", 8),
            ("unknown_identifier", "REQMD005", 9),
            ("local_definition", "REQMD003", 10),
        ]:
            d = rules[rule]
            self.assertEqual(d["code"], code)
            self.assertEqual(d["range"]["start"]["line"], line - 1)
            self.assertEqual(d["data"]["nextAction"], "review")
            for field in ("cause", "evidence", "fix", "verify"):
                self.assertIn(d["data"][field], d["message"])
        self.assertEqual(
            rules["label_fragment"]["data"]["example"], "[signal](=#signal)"
        )
        self.assertEqual(
            rules["local_definition"]["data"]["example"], "## [OTHER](@) Other"
        )
        self.assertEqual(
            self.call(
                "textDocument/codeAction",
                textDocument=dict(uri=uri),
                context=dict(diagnostics=[rules["unknown_identifier"]]),
            ),
            [],
        )

    def test_bare_link_guide_keeps_relative_path(self):
        uri = (self.root / "sw/@.md").as_uri()
        text = (
            (self.root / "sw/@.md")
            .read_text(encoding="utf-8-sig")
            .replace("../sys/@#sys_blc_control", "../sys/@")
        )
        self.notify(
            "textDocument/didOpen", textDocument=dict(uri=uri, version=1, text=text)
        )
        report = self.call("workspace/executeCommand", command="reqmd.server.validate")
        guide = next(d["data"] for d in report[uri] if d["code"] == "REQMD004")
        self.assertEqual(
            guide["example"], "[SYS_BLC_CONTROL](../sys/@#sys_blc_control)"
        )
        self.assertEqual(guide["nextAction"], "preview_indexes")


class Initialization(ServerTest):
    def test_no_root_then_recover_with_workspace_folder(self):
        for params in [
            {},
            {"rootUri": None, "workspaceFolders": []},
            {"rootUri": (self.root / "missing").as_uri()},
        ]:
            with self.assertRaisesRegex(ValueError, "initialization failed"):
                self.call("initialize", **params)
            with self.assertRaisesRegex(ValueError, "initialization failed"):
                self.call("reqmd/nodes")
        self.call(
            "initialize",
            rootUri=None,
            workspaceFolders=[{"uri": self.root.as_uri(), "name": "sample"}],
        )
        self.notify("initialized")
        self.assertTrue(self.call("reqmd/nodes"))
        with self.assertRaisesRegex(ValueError, "outside ReqMd scope"):
            self.call(
                "reqmd/source",
                textDocument={"uri": (self.root.parent / "outside.md").as_uri()},
                position={"line": 0, "character": 0},
            )

    def test_root_precedence_and_valid_empty_list(self):
        folder = self.root / "한글 %20 Folder"
        folder.mkdir()
        self.call(
            "initialize",
            rootUri=folder.as_uri(),
            workspaceFolders=[{"uri": self.root.as_uri()}],
        )
        self.notify("initialized")
        self.assertEqual(self.call("reqmd/nodes"), [])


class WindowsPaths(unittest.TestCase):
    def test_drive_and_single_decoding(self):
        import nturl2path
        from urllib.parse import urlparse
        from pathlib import PureWindowsPath

        sys.path.insert(0, str(ROOT / ".codex/skills/reqmd/scripts"))
        try:
            from reqmd_core import windows_drive_path
        finally:
            sys.path.pop(0)
        for drive in ("c%3A", "C%3a", "C:"):
            path = urlparse(
                f"file:///{drive}/Work/Space%20%ED%95%9C%EA%B8%80/100%25/%2520%253A.md"
            ).path
            normalized = windows_drive_path(path)
            self.assertEqual(
                normalized[2:], ":/Work/Space%20%ED%95%9C%EA%B8%80/100%25/%2520%253A.md"
            )
            self.assertEqual(
                PureWindowsPath(nturl2path.url2pathname(normalized)),
                PureWindowsPath("C:/Work/Space 한글/100%/%20%3A.md"),
            )
        self.assertEqual(windows_drive_path("/data/c%3A/a%20b"), "/data/c%3A/a%20b")
