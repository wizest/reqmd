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
        self.assertEqual(len(tools), 9)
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
        comparison = self.call("compare_baseline", limit=100)
        impact = comparison["impact"]["items"]
        self.assertGreater(len(impact), 2)
        self.assertEqual(
            impact, sorted(impact, key=lambda row: (row["depth"], row["id"]))
        )
        self.assertEqual(
            self.call("compare_baseline", limit=2)["impact"]["items"], impact[:2]
        )
        changes = comparison["changes"]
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

    def test_task_context_summary_and_exact_counts(self):
        value = self.call("task_context", selector=TARGET)
        self.assertEqual(value["status"], "snapshot")
        self.assertIn("Status: Draft", value["section"])
        self.assertEqual(value["project"]["errors"], 0)
        self.assertEqual(
            value["occurrences"], self.call("find_references", selector=TARGET)["total"]
        )
        impact = self.call("analyze_impact", selector=TARGET, limit=100)
        self.assertEqual(value["direct"], sum(i["depth"] == 1 for i in impact["items"]))
        self.assertEqual(value["direct"] + value["indirect"], impact["total"])
        self.assertLessEqual(len(value["directIds"]), 5)
        self.assertEqual(self.call("task_context")["project"], value["project"])

    def test_task_context_limits_utf8_and_blocks_ambiguous_edits(self):
        file = self.root / "other.md"
        file.write_text(
            "## [SW_BLC_CONTROL](@) Other\n" + "한글😀" * 3000, encoding="utf8"
        )
        result = self.call(
            "task_context",
            selector="SW_BLC_CONTROL",
            draft="## [SW_BLC_CONTROL](@)\nChanged",
        )
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(result["candidateCount"], 2)
        result = self.call("task_context", selector="@#sw_blc_control")
        self.assertTrue(result["sectionTruncated"])
        self.assertTrue(result["truncated"])
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), 4096)
        self.assertNotIn("�", result["section"])
        self.assertEqual(
            self.call("task_context", selector="GONE")["status"], "not_found"
        )

    def test_draft_check_never_writes_or_mutates_session(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        current = self.call("task_context", selector=TARGET)
        draft = (
            current["section"].replace("Status: Draft", "Status: Approved")
            + "\n[additional](=)"
        )
        edit = self.call("task_context", selector=TARGET, draft=draft)
        self.assertEqual(edit["status"], "draft_checked")
        self.assertEqual(edit["project"]["errors"], 0)
        self.assertEqual(set(edit["indexFiles"]), {"sw/@.md", "sw/=.md"})
        added = self.call(
            "task_context",
            file="new/Test.md",
            draft="## [NEW_ITEM](@) Title\n[value](=)",
        )
        self.assertEqual(added["status"], "draft_checked")
        self.assertEqual(added["indexCount"], 2)
        failed = self.call(
            "task_context", file="new/Test.md", draft="## [NEW_ITEM](@)\n[MISSING](@)"
        )
        self.assertEqual(failed["status"], "blocked")
        self.assertGreater(failed["project"]["errors"], 0)
        self.assertEqual(self.call("task_context", selector=TARGET), current)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.md")})

    def test_draft_rejects_wrong_target_or_scope(self):
        draft = "## [SW_BLC_CONTROL](@)\nText"
        for args in [
            dict(file="sw/SwReq.md"),
            dict(file="../outside.md"),
            dict(file="sw/@.md"),
            dict(selector=TARGET, file="Doc.md"),
            dict(selector=TARGET, draft="## [OTHER](@)"),
            dict(selector=TARGET, draft=draft + "\n## More"),
        ]:
            args.setdefault("draft", draft)
            reply = self.request("tools/call", name="task_context", arguments=args)
            self.assertTrue(reply["isError"], args)

    def test_draft_detects_silent_losses_even_when_indexes_would_validate(self):
        original = self.call("task_context", selector=TARGET)
        draft = original["section"].splitlines()[0] + "\n\nOnly plain text."
        result = self.call("task_context", selector=TARGET, draft=draft)
        self.assertEqual(result["project"]["errors"], 0)
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["nextAction"], "compare_source")
        self.assertEqual(result["removalCount"], 10)
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["removals"]), 5)
        self.assertEqual(self.call("task_context", selector=TARGET), original)

    def test_review_tracks_paths_and_ignores_code_and_nested_sections(self):
        doc = self.root / "sw/Other.md"
        heading = "## [ANOTHER](@) Title"
        doc.write_text(
            heading
            + "\n[SW_BLC_CONTROL](@)\n| [signal](=) | `[ignored](=)` |\n### Notes\n[extra](=)\n",
            encoding="utf8",
        )
        result = self.call(
            "task_context", selector="ANOTHER", draft=heading + "\n[signal](../sys/=)"
        )
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(
            result["removals"],
            [
                {"kind": "helper", "name": "signal", "index": "sw/=.md"},
                {"kind": "reference", "name": "SW_BLC_CONTROL", "index": "sw/@.md"},
            ],
        )

    def test_shortening_partial_snapshot_requires_review(self):
        doc = self.root / "Long.md"
        doc.write_text("## [LONG_TEXT](@) Test\n" + "한" * 1500 + "끝", encoding="utf8")
        snapshot = self.call("task_context", selector="LONG_TEXT")
        self.assertTrue(snapshot["sectionTruncated"])
        edit = self.call(
            "task_context", selector="LONG_TEXT", draft=snapshot["section"]
        )
        self.assertTrue(edit["shortenedTruncatedSection"])
        self.assertEqual(edit["status"], "review_required")
        self.assertEqual(edit["removalCount"], 0)
        complete = self.call("get_requirement", selector="LONG_TEXT")["section"]
        self.assertTrue(complete.endswith("끝"))
        result = self.call(
            "task_context", selector="LONG_TEXT", draft=complete + " 추가"
        )
        self.assertEqual(result["status"], "draft_checked")

    def test_guidance_prioritizes_source_errors_and_preserves_budget(self):
        (self.root / "Guide.md").write_text(
            "## [GUIDE](@)\n[signal](=#wrong)\n" + "[Bad](=)\n" * 20, encoding="utf8"
        )
        result = self.call("task_context", selector=TARGET)
        self.assertTrue(result["truncated"])
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), 4096)
        item = result["diagnostics"][0]
        self.assertEqual(item["rule"], "label_fragment")
        self.assertEqual(item["priority"], 1)
        self.assertEqual(item["line"], 2)
        self.assertEqual(item["example"], "[signal](=#signal)")
        detail = self.call("validate_requirements", limit=1)["items"][0]
        for field in ("rule", "fix", "example", "verify", "nextAction"):
            self.assertEqual(item[field], detail[field])
        self.assertTrue(detail["evidence"])
        self.assertEqual(
            self.call("validate_requirements", limit=1, offset=1)["items"][0]["rule"],
            "helper_name",
        )
