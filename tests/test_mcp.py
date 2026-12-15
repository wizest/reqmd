"""Exercise the real ReqMd MCP and LSP processes against an isolated project."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / ".codex/skills/reqmd/bridge"
TARGET = "sw/@#sw_blc_control"


class MCPTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "docs"
        shutil.copytree(ROOT / "reqmd/example", self.root)
        self.source = self.root / "sw/SwReq.md"
        self.proc = subprocess.Popen(
            [sys.executable, "-B", str(BRIDGE / "server.py"), str(self.root)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
        )
        self.addCleanup(self.stop)
        self.number = 0
        reply = self.request(
            "initialize", protocolVersion="2025-06-18", capabilities={}
        )
        self.assertEqual(reply["protocolVersion"], "2025-06-18")
        self.proc.stdin.write(
            '{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
        )

    def stop(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.assertEqual(self.proc.wait(timeout=10), 0)

    def request(self, method, **params):
        self.number += 1
        message = dict(jsonrpc="2.0", method=method, params=params, id=self.number)
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()
        reply = json.loads(self.proc.stdout.readline())
        self.assertEqual(reply["id"], self.number)
        return reply["result"]

    def call(self, name, **args):
        data = self.request("tools/call", name=name, arguments=args)
        self.assertFalse(data.get("isError"), data)
        result = data["structuredContent"]
        self.assertEqual(result, json.loads(data["content"][0]["text"]))
        return result

    def test_read_only_navigation(self):
        tools = self.request("tools/list")["tools"]
        self.assertEqual(len(tools), 8)
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        node = self.call("search_symbols", query="sw_blc_control")["items"][0]
        self.assertEqual(node["id"], "sw/@.md#sw_blc_control")
        req = self.call("get_requirement", selector=node["id"])
        self.assertIn("Status: Draft", req["section"])
        self.assertNotIn("## [SW_BLC_PEDAL_ON]", req["section"])
        refs = self.call("find_references", selector=TARGET)
        self.assertIn(dict(file="sw/SwReq.md", line=8), refs["items"])
        impact = self.call("analyze_impact", selector=TARGET)
        self.assertEqual(impact["items"][0]["depth"], 1)
        context = self.call("get_related_context", selector=TARGET, offset=1)
        self.assertEqual(len(context["items"]), 5)
        self.assertEqual(context["items"][0]["id"], impact["items"][1]["id"])
        self.assertIn("section", context["items"][0])

    def test_saved_changes_and_preview(self):
        for args in [
            ["init", "-q"],
            ["add", "."],
            [
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "commit",
                "-qm",
                "baseline",
            ],
        ]:
            subprocess.run(["git", *args], cwd=self.root, check=True)
        self.assertEqual(self.call("validate_requirements")["errors"], 0)
        text = self.source.read_text(encoding="utf8").replace(
            "Status: Draft", "Status: Approved", 1
        )
        self.source.write_text(text + "\n## [NEW_ITEM](@) New\n", encoding="utf8")
        self.assertIn(
            "Status: Approved", self.call("get_requirement", selector=TARGET)["section"]
        )

        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*.md")}

        before = snapshot()
        self.assertGreater(self.call("validate_requirements")["errors"], 0)
        preview = self.call("preview_indexes")
        self.assertIn("NEW_ITEM", str(preview["items"]))
        changes = self.call("compare_baseline")["changes"]
        self.assertEqual(changes["items"], [dict(path="sw/SwReq.md", kind="modified")])
        self.assertEqual(before, snapshot())

    def test_ambiguous_and_deleted_sources(self):
        name = "SW_BLC_CONTROL"
        self.assertEqual(
            self.call("get_requirement", selector=name)["file"], "sw/SwReq.md"
        )
        other = self.root / "Other.md"
        other.write_text("## [SW_BLC_CONTROL](@) Other\n", encoding="utf8")
        self.assertEqual(
            self.call("get_requirement", selector=name)["status"], "ambiguous"
        )
        self.assertEqual(
            self.call("get_requirement", selector=TARGET)["file"], "sw/SwReq.md"
        )
        self.source.unlink()
        self.assertEqual(
            self.call("get_requirement", selector=TARGET)["status"], "missing_source"
        )
        other.unlink()
        self.assertEqual(
            self.call("get_requirement", selector="@#sw_blc_control")["status"],
            "not_found",
        )

    def test_bad_arguments_and_cli(self):
        for args in [
            {},
            {"selector": "x", "limit": True},
            {"selector": "x", "limit": 101},
            {"selector": "x", "offset": -1},
            {"selector": "x", "apply": True},
        ]:
            self.assertTrue(
                self.request("tools/call", name="get_requirement", arguments=args)[
                    "isError"
                ]
            )
        output = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(BRIDGE / "client.py"),
                str(self.root),
                "get_requirement",
                TARGET,
            ]
        )
        self.assertEqual(
            json.loads(output), self.call("get_requirement", selector=TARGET)
        )

    def test_duplicate_in_same_path_never_selects_a_source(self):
        (self.root / "sw/Other.md").write_text(
            "## [SW_BLC_CONTROL](@) Duplicate\n", encoding="utf8"
        )
        for tool in [
            "get_requirement",
            "analyze_impact",
            "find_references",
            "get_related_context",
        ]:
            self.assertEqual(self.call(tool, selector=TARGET)["status"], "conflict")

    def test_summary_counts_across_pages_with_both_indexes_missing(self):
        fresh = self.root / "fresh"
        fresh.mkdir()
        (fresh / "New.md").write_text("## [FIRST](@)\n[signal](=)\n", encoding="utf8")
        report = self.call("validate_requirements", limit=1)
        self.assertEqual(len(report["items"]), 1)
        self.assertEqual(report["errors"], 3)
        self.assertEqual(report["repairable"], 3)
        self.assertEqual(report["nextAction"], "preview_indexes")
        self.assertEqual(report["semanticReview"], "not_assessed")
        self.assertEqual(report["items"][0]["file"], "fresh/New.md")
        self.assertEqual(self.call("preview_indexes")["total"], 2)
        (fresh / "New.md").write_text("## [FIRST](@)\n[UNKNOWN](@)\n", encoding="utf8")
        self.assertEqual(
            self.call("validate_requirements", limit=1)["nextAction"], "review"
        )

    def test_empty_scope_is_not_a_pass(self):
        for path in self.root.rglob("*.md"):
            path.write_text("", encoding="utf8")
        report = self.call("validate_requirements")
        self.assertEqual(report["errors"], 0)
        self.assertGreater(report["documents"], 0)
        self.assertEqual(report["requirements"], 0)
        self.assertEqual(report["nextAction"], "check_scope")
