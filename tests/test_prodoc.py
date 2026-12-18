import shutil
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / ".codex/skills/prodoc/scripts"
EX = ROOT / "reqmd/example-project"


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.put("@.md", "## [DOC](criteria.md#doc-title)")
        self.put("criteria.md", "## [DOC](@) Title\nState the limits.")
        self.put("facts.md", "limit 10\n")
        self.doc("A", "downstream", "B")
        self.doc("B", "upstream", "A")

    def put(self, name, body):
        (self.root / name).write_text(body, encoding="utf-8")

    def doc(self, name, direction, dest):
        self.put(
            name + ".md",
            f"""---
reqmd_prodoc:
  requirement_specs:
    - .:
      - DOC
  knowledge_files:
    - facts.md
  propagation_docs:
    {direction}:
      - {dest}.md
---
## [{name}_ID](@) Title
limit 10
""",
        )

    def cli(self, tool, *args, ok=True):
        p = subprocess.run(
            [sys.executable, "-B", str(S / (tool + ".py")), *map(str, args)],
            cwd=self.root,
            capture_output=True,
            encoding="utf8",
        )
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p.stdout + p.stderr

    def test_examples(self):
        self.assertIn("10 ProDoc", self.cli("validate_prodoc", EX))
        for f in EX.glob("*.md"):
            if "reqmd_prodoc:" in f.read_text(encoding="utf-8-sig").splitlines():
                self.cli("resolve_specs", f)

    def test_fence_and_specs(self):
        doc = (self.root / "A.md").read_text()
        for bad in [
            doc.replace("---\n##", "##"),
            doc.replace("      - DOC", ""),
            doc.replace("    downstream:", "    other:"),
        ]:
            self.put("A.md", bad)
            self.cli("validate_prodoc", ".", ok=False)
        self.put("A.md", doc + "\n~~~\n## [FAKE](@) Title\n~~~")
        self.assertNotIn("FAKE", self.cli("extract_sections", "A.md"))
        self.put("criteria.md", "missing heading")
        self.cli("resolve_specs", "A.md", ok=False)

    def test_preview(self):
        self.cli("plan_propagation", ".", "A.md", "--input-section", "BAD", ok=False)
        out = self.cli(
            "plan_propagation", ".", "A.md", "--input-section", "A_ID", "--max-depth", 3
        )
        self.assertIn("cycle skipped", out)
        self.assertEqual(out.count("- depth:"), 2)

    def test_report(self):
        valid = """## changed_content
- B_ID: adjust API
## trace
- A_ID -> B_ID
## review
none
## next_queue
- target: A.md
  source: B.md
  direction: upstream
  input_sections: B_ID
  change_summary: adjust
"""
        for old, new in [
            ("", ""),
            ("- B_ID: adjust API", "none"),
            ("none", "conflict"),
            ("upstream", "downstream"),
            ("A_ID -> B_ID", "B_ID -> A_ID"),
            ("input_sections: B_ID", "input_sections: A_ID"),
        ]:
            self.put("report.md", valid.replace(old, new))
            self.cli(
                "validate_update_result",
                "report.md",
                "--source",
                "A.md",
                "--target",
                "B.md",
                ok=not old,
            )

    def flow(self, *args):
        return json.loads(self.cli("workflow", ".", *args))

    def amend(self, name):
        path = self.root / name
        self.put(name, path.read_text().replace("limit 10", "limit 15"))

    def complete(self, mode, *flags):
        task = self.flow("next")["task"]
        return self.flow(
            "finish",
            task["token"],
            "--" + mode,
            "--summary",
            "limit assessment",
            *flags,
        )

    def test_knowledge_revisions(self):
        self.assertEqual(self.flow("init")["initialized"], 2)
        self.cli("workflow", ".", "init", ok=False)
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.amend("facts.md")
        scan = self.flow("scan")
        self.assertEqual(set(scan["affected"]), {"A.md", "B.md"})
        self.assertEqual(
            scan["affected"]["A.md"]["facts.md"]["ranges"], [["replace", 1, 1, 1, 1]]
        )
        task = self.flow("next")["task"]
        self.assertEqual(task, self.flow("next")["task"])
        self.put("facts.md", "limit 20")
        err = self.cli(
            "workflow",
            ".",
            "finish",
            task["token"],
            "--unchanged",
            "--summary",
            "old",
            ok=False,
        )
        self.assertIn("stale", err)
        self.assertEqual(
            self.complete("unchanged", "--cite", "facts.md#1")["pending"], 1
        )
        self.assertEqual(list(self.flow("scan")["affected"]), ["B.md"])
        self.complete("unchanged", "--cite", "facts.md#1")
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.amend("A.md")
        self.put("facts.md", "limit 10\n")
        self.assertEqual(self.flow("scan")["pending"], 2)

    def test_review_and_resume(self):
        self.flow("init")
        self.amend("facts.md")
        held = self.complete("review")
        self.assertEqual(held["pending"], 1)
        self.assertEqual(self.flow("next")["task"]["target"], "B.md")
        self.complete("unchanged", "--cite", "facts.md#1")
        self.assertIsNone(self.flow("next")["task"])
        self.flow("resume", held["held"][0]["id"])
        self.assertEqual(self.flow("next")["task"]["target"], "A.md")
        self.complete("unchanged", "--cite", "facts.md#1")
        self.assertEqual(self.flow("next")["pending"], 0)

    def test_propagation(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "apply limit")
        self.amend("A.md")
        token = self.flow("next")["task"]["token"]
        for flags in [
            ["--unchanged"],
            ["--changed"],
            ["--changed", "--cite", "facts.md#99"],
        ]:
            self.cli(
                "workflow", ".", "finish", token, "--summary", "bad", *flags, ok=False
            )
        self.complete("changed", "--cite", "facts.md#1")
        self.assertEqual(self.flow("next")["task"]["direction"], "downstream")
        self.amend("B.md")
        task = self.flow("next")["task"]
        self.assertEqual(task["input_sections"], ["A_ID"])
        self.assertEqual(task["finish_requirements"]["trace_outputs"], ["B_ID"])
        self.assertEqual(task["finish_requirements"]["min_citations"], 1)
        self.cli(
            "workflow",
            ".",
            "finish",
            task["token"],
            "--changed",
            "--cite",
            "facts.md#1",
            "--summary",
            "missing trace",
            ok=False,
        )
        result = self.complete(
            "changed", "--cite", "facts.md#1", "--trace", "A_ID=B_ID"
        )
        self.assertEqual(result["stopped"][0]["path"], ["A.md", "B.md", "A.md"])
        self.assertEqual(self.flow("next")["pending"], 0)

    def test_stale_source(self):
        self.flow("init")
        self.flow("start", "B.md", "--summary", "abstract")
        self.amend("B.md")
        self.complete("changed", "--cite", "facts.md#1")
        item = self.flow("next")["task"]
        self.assertEqual(item["direction"], "upstream")
        self.doc("B", "upstream", "A")
        self.assertFalse(self.flow("next")["task"]["source_current"])
        self.assertEqual(self.complete("superseded")["recheck"], "B.md")
        self.assertEqual(self.flow("next")["task"]["target"], "B.md")

    def test_multihop_lateral_and_recovery(self):
        self.doc("B", "lateral", "C")
        self.doc("C", "upstream", "A")
        self.flow("init")
        self.flow("start", "A.md", "--summary", "update")
        self.amend("A.md")
        self.complete("changed", "--cite", "facts.md#1")
        self.amend("B.md")
        self.complete("changed", "--cite", "facts.md#1", "--trace", "A_ID=B_ID")
        item = self.flow("next")["task"]
        self.assertEqual(item["path"], ["A.md", "B.md", "C.md"])
        self.assertEqual(item["direction"], "lateral")
        self.assertEqual(item["input_sections"], ["B_ID"])
        self.assertIn("B_ID", item["source_lines"])
        self.complete("unchanged", "--trace", "B_ID=C_ID")
        self.assertEqual(self.flow("history")[-1]["trace"], ["B_ID=C_ID"])
        self.assertEqual(self.flow("next")["pending"], 0)

    def test_knowledge_update_during_propagation(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "update")
        self.amend("A.md")
        self.complete("changed", "--cite", "facts.md#1")
        self.amend("facts.md")
        self.assertTrue(self.complete("superseded")["requeued"])
        for target in ("A.md", "B.md"):
            self.assertEqual(self.flow("next")["task"]["target"], target)
            self.complete("unchanged", "--cite", "facts.md#1")
        task = self.flow("next")["task"]
        self.assertTrue(task["source_current"])
        self.assertEqual(task["input_sections"], ["A_ID"])

    def test_protect_unmapped_changes(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "delete")
        self.put("A.md", (self.root / "A.md").read_text().split("##")[0])
        item = self.flow("next")["task"]
        self.assertEqual(item["removed"], ["A_ID"])
        self.cli(
            "workflow",
            ".",
            "finish",
            item["token"],
            "--unchanged",
            "--summary",
            "bad",
            ok=False,
        )
        self.assertEqual(self.flow("next")["pending"], 1)

    def test_example_knowledge_to_configured_routes(self):
        # Exercise the actual ten-document graph without modifying the checkout.
        demo = self.root / "demo"
        shutil.copytree(EX, demo, ignore=shutil.ignore_patterns(".prodoc"))
        shutil.copytree(
            EX.parent / "example-aspice",
            self.root / "example-aspice",
            ignore=shutil.ignore_patterns("*.pdf"),
        )
        self.root = demo
        system = demo / "System_Requirements.md"
        self.put(
            system.name,
            system.read_text(encoding="utf-8").replace(
                "    - Project_Knowledge.md",
                "    - Project_Knowledge.md\n    - Decision.md",
            ),
        )
        self.put("Decision.md", "Draft. Await confirmation.\n")
        self.assertEqual(self.flow("init")["initialized"], 10)
        self.put(
            "Decision.md",
            "Approved in test fixture. During self-test preserve normal braking.\n",
        )
        self.assertEqual(list(self.flow("scan")["affected"]), [system.name])
        self.put(
            system.name,
            system.read_text(encoding="utf-8").replace(
                "support is unavailable,",
                "support is unavailable, including during self-test,",
            ),
        )
        result = self.complete("changed", "--cite", "Decision.md#1")
        self.assertEqual(result["changed"], ["SYS_REQ_NORMAL_BRAKING_PRESERVATION"])
        self.assertEqual(result["pending"], 6)
        task = self.flow("next")["task"]
        self.assertEqual(task["direction"], "upstream")
        self.assertEqual(task["target"], "Stakeholder_Requirements.md")
        self.assertNotIn("Decision.md", task["knowledge"])
        self.complete(
            "unchanged",
            "--trace",
            "SYS_REQ_NORMAL_BRAKING_PRESERVATION=STK_REQ_BRAKE_ASSIST",
        )
        self.assertEqual(self.flow("next")["task"]["direction"], "downstream")
        self.put(
            "Project_Knowledge.md",
            (demo / "Project_Knowledge.md").read_text(encoding="utf-8")
            + "\nNew evidence\n",
        )
        self.assertEqual(len(self.flow("scan")["affected"]), 10)

    def test_criterion_requires_unique_local_definition(self):
        for text in (
            "## [DOC](@) Title\n## [DOC](@) Duplicate",
            "## [DOC](other.md) Title",
            "## [OTHER](@) Title\n## [DOC](@) Actual",
            "~~~md\n## [DOC](@) Title\n~~~",
        ):
            with self.subTest(text=text):
                self.put("criteria.md", text)
                self.cli("validate_prodoc", "A.md", ok=False)
                self.cli("resolve_specs", "A.md", ok=False)
                data = json.loads(self.cli("prodoc_lsp", "--inspect", "A.md", ok=False))
                self.assertEqual([d["code"] for d in data["diagnostics"]], ["PD003"])
                self.assertFalse(any(lk["kind"] == "criterion" for lk in data["links"]))
                self.cli("workflow", ".", "init", ok=False)

    def test_fenced_index_and_comments(self):
        link = "## [DOC](criteria.md#doc-title)"
        self.put("@.md", "~~~md\n" + link + "\n~~~")
        self.cli("validate_prodoc", "A.md", ok=False)
        self.put("@.md", link + "\n" + link)
        self.cli("resolve_specs", "A.md", ok=False)
        self.put("@.md", "~~~md\n" + link + "\n~~~\n" + link)
        self.put("criteria.md", "~~~\n## [DOC](@) Title\n~~~\n## [DOC](@) Title")
        doc = (
            (self.root / "A.md")
            .read_text()
            .replace("reqmd_prodoc:", "reqmd_prodoc: # header")
        )
        self.put("A.md", doc)
        self.cli("validate_prodoc", ".")
        self.assertIn("source_line: 4", self.cli("resolve_specs", "A.md"))
        self.assertEqual(self.flow("init")["initialized"], 2)
        self.put("A.md", doc.replace("reqmd_prodoc:", "reqmd_prodoc:\nreqmd_prodoc:"))
        self.cli("validate_prodoc", "A.md", ok=False)

    def test_criterion_repair_during_review(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "verify")
        task = self.flow("next")["task"]
        self.put("criteria.md", "## [DOC](@) Title\n## [DOC](@) Duplicate")
        self.cli(
            "workflow",
            ".",
            "finish",
            task["token"],
            "--unchanged",
            "--summary",
            "reject",
            ok=False,
        )
        self.put("criteria.md", "## [DOC](@) Title\nThe limit must be measurable.")
        refreshed = self.flow("next")["task"]
        self.assertTrue(refreshed["specs_changed"])
        self.assertNotEqual(refreshed["token"], task["token"])
        self.assertEqual(refreshed["id"], task["id"])

    def test_resume_refreshes_knowledge_and_preserves_hold_on_failure(self):
        self.flow("init")
        self.amend("facts.md")
        first = self.flow("next")["task"]
        held = self.complete("review")
        item = held["held"][0]["id"]
        (self.root / "facts.md").unlink()
        self.cli("workflow", ".", "resume", item, ok=False)
        self.put("facts.md", "new decision\nlimit 17")
        resumed = self.flow("resume", item)
        self.assertEqual(resumed["pending"], 2)
        self.assertEqual(resumed["held"], [])
        task = self.flow("next")["task"]
        self.assertEqual(task["id"], first["id"])
        self.assertNotEqual(task["token"], first["token"])
        self.assertNotEqual(task["knowledge"], first["knowledge"])
        self.cli(
            "workflow",
            ".",
            "finish",
            first["token"],
            "--unchanged",
            "--summary",
            "old",
            "--cite",
            "facts.md#1",
            ok=False,
        )
        self.complete("unchanged", "--cite", "facts.md#2")

    def test_finish_guidance_and_retry(self):
        self.flow("init")
        self.put("facts.md", "first\nsecond\n")
        task = self.flow("next")["task"]
        params = [
            "workflow",
            ".",
            "finish",
            task["token"],
            "--unchanged",
            "--summary",
            "reviewed",
        ]
        err = self.cli(*params, "--cite", "facts.md#3", ok=False)
        self.assertIn("1..2", err)
        guide = task["finish_requirements"]
        self.assertEqual(guide["required_files"], ["facts.md"])
        self.assertEqual(guide["citation_lines"]["facts.md"], [1, 2])
        self.assertEqual(guide["modes"], ["unchanged", "review"])
        self.cli(*params, "--cite", "facts.md#2")
        self.put("facts.md", "")
        task = self.flow("next")["task"]
        self.assertEqual(
            task["finish_requirements"]["citation_lines"]["facts.md"], [0, 0]
        )

    def test_unmapped_edits_only_allow_review(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "check")
        self.put("A.md", (self.root / "A.md").read_text() + "\n# General\nneeds review")
        task = self.flow("next")["task"]
        self.assertEqual(task["finish_requirements"]["modes"], ["review"])

    def test_diagnostic_locations_and_recovery(self):
        original = (self.root / "A.md").read_text()
        for old, new, rule, row in [
            ("reqmd_prodoc:", "reqmd_prodoc", "root.key", 2),
            ("knowledge_files:", "knowledge_file:", "field.unknown", 6),
            (
                "knowledge_files:",
                "knowledge_files:\n  knowledge_files:",
                "field.duplicate",
                7,
            ),
            ("- DOC", "- doc", "spec.id", 5),
            ("- DOC", "- DOC\n      - DOC", "entry.duplicate", 6),
            ("- DOC", "- DOCX", "index.missing", 5),
            ("facts.md", "missing.md", "knowledge.missing", 7),
            ("downstream:", "dowstream:", "route.direction", 9),
            ("B.md", "A.md", "route.self", 10),
            ("B.md", "facts.md", "route.plain", 10),
            ("B.md", "B.md\n    lateral:\n      - B.md", "route.duplicate", 12),
        ]:
            with self.subTest(rule=rule):
                self.put("A.md", original.replace(old, new))
                first = json.loads(
                    self.cli("prodoc_lsp", "--diagnose", "A.md", ok=False)
                )["first"]
                self.assertEqual(first["rule"], rule)
                self.assertEqual(first["line"], row)
                self.assertTrue(first["blocking"])
                self.assertTrue(
                    first["actual"]
                    and first["expected"]
                    and first["verify"]
                    and first["stopIf"]
                )
                self.assertGreaterEqual(len(first["steps"]), 2)
                self.assertEqual(
                    first,
                    json.loads(self.cli("prodoc_lsp", "--inspect", "A.md", ok=False))[
                        "diagnostics"
                    ][0]["data"],
                )
                if rule == "index.missing":
                    self.assertIn("DOC", first["candidates"])
        self.put("A.md", original)
        self.assertEqual(
            json.loads(self.cli("prodoc_lsp", "--diagnose", "A.md"))["count"], 0
        )

    def test_structured_workflow_errors(self):
        def attempt(*args):
            return json.loads(
                self.cli("workflow", "--json-errors", ".", *args, ok=False)
            )["error"]

        self.assertEqual(attempt("next")["rule"], "workflow.baseline")
        self.flow("init")
        self.amend("facts.md")
        task = self.flow("next")["task"]
        flags = [
            "finish",
            task["token"],
            "--summary",
            "updated",
            "--unchanged",
            "--cite",
            "facts.md#8",
        ]
        problem = attempt(*flags)
        self.assertEqual(problem["rule"], "workflow.citation")
        self.assertIn("1..1", problem["actual"])
        self.assertNotIn(task["token"], str(problem))
        self.put("facts.md", "newer revision")
        self.assertEqual(attempt(*flags)["rule"], "workflow.stale")
        (self.root / "facts.md").unlink()
        self.assertEqual(attempt("next")["rule"], "knowledge.missing")
        self.put("facts.md", "recovered")
        self.assertEqual(self.flow("next")["task"]["id"], task["id"])

    def test_diagnostics_related_body_and_index(self):
        self.put(
            "A.md", (self.root / "A.md").read_text() + "\n## [A_ID](@) duplicate\n"
        )
        self.put("@.md", "## [DOC](criteria.md#wrong-anchor)")
        diagnostics = json.loads(self.cli("prodoc_lsp", "--inspect", "A.md", ok=False))[
            "diagnostics"
        ]
        self.assertEqual(
            [d["data"]["rule"] for d in diagnostics],
            ["source.anchor", "body.duplicate"],
        )
        self.assertEqual(len(diagnostics[0]["relatedInformation"]), 2)
        self.assertEqual(
            diagnostics[1]["relatedInformation"][0]["location"]["range"]["start"][
                "line"
            ],
            11,
        )

    def test_external_edit_and_markdown_spacing(self):
        self.flow("init")
        doc = (self.root / "A.md").read_text().rstrip()
        self.put("A.md", doc + " \n")
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.put("A.md", doc + "  \n")
        self.assertEqual(self.flow("next")["task"]["changed"], ["A_ID"])
        self.put("A.md", doc + "\n~~~\nx\n~~~")
        self.complete("changed", "--cite", "facts.md#1")
        self.put("A.md", doc + "\n~~~\nx \n~~~")
        self.assertIn("A.md", self.flow("scan")["affected"])

    def test_preexisting_edit_is_not_incoming(self):
        self.flow("init")
        self.flow("start", "A.md", "--summary", "request")
        self.amend("B.md")
        self.amend("A.md")
        self.complete("changed", "--cite", "facts.md#1")
        task = self.flow("next")["task"]
        self.assertEqual((task["target"], task["direction"]), ("B.md", "self"))
        self.assertEqual(task["related_inputs"][0]["source"], "A.md")
        self.complete("changed", "--cite", "facts.md#1")
        incoming = self.flow("next")["task"]
        self.assertEqual(incoming["changed"], [])
        self.assertEqual(incoming["direction"], "downstream")

    def test_independent_errors_and_recovery(self):
        self.doc("C", "downstream", "D")
        self.doc("D", "upstream", "C")
        self.flow("init")
        self.flow("start", "A.md", "--summary", "request")
        self.amend("C.md")
        self.put("B.md", "ordinary")
        result = self.flow("next")
        self.assertEqual(result["task"]["target"], "C.md")
        self.assertEqual(set(result["issues"]), {"A.md", "B.md"})
        self.complete("changed", "--cite", "facts.md#1")
        self.doc("B", "upstream", "A")
        result = self.flow("next")
        self.assertEqual(result["issues"], {})
        self.assertEqual(result["task"]["target"], "A.md")

    def test_only_unopened_automatic_tasks_retire(self):
        self.flow("init")
        self.amend("facts.md")
        self.assertEqual(self.flow("scan")["pending"], 2)
        self.put("facts.md", "limit 10\n")
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.flow("start", "B.md", "--summary", "explicit")
        self.amend("facts.md")
        self.complete("review")
        self.flow("next")
        self.put("facts.md", "limit 10\n")
        result = self.flow("scan")
        self.assertEqual((len(result["held"]), result["pending"]), (1, 1))

    def test_route_diff_and_unchanged_evidence(self):
        self.flow("init")
        self.doc("A", "lateral", "B")
        item = self.flow("next")["task"]
        self.assertEqual(item["route_delta"]["downstream"]["removed"], ["B.md"])
        self.assertEqual(item["route_delta"]["lateral"]["added"], ["B.md"])
        self.cli(
            "workflow",
            ".",
            "finish",
            item["token"],
            "--unchanged",
            "--summary",
            "ok",
            ok=False,
        )
        self.complete("unchanged", "--cite", "facts.md#1")

    def ledger(self, *rows):
        self.put(
            "facts.knowledge.jsonl",
            "".join(
                json.dumps(
                    dict(
                        scope="brakes",
                        authority="owner",
                        source="signed",
                        effective="2020-01-01",
                        status="approved",
                        version=1,
                        text="limit",
                    )
                    | r
                )
                + "\n"
                for r in rows
            ),
        )

    def bind(self):
        for name, key in (("A.md", "K1"), ("B.md", "K2")):
            self.put(
                name,
                (self.root / name)
                .read_text()
                .replace("facts.md", "facts.knowledge.jsonl")
                + f"<!-- prodoc-evidence: {key} -->\n",
            )
        self.ledger(dict(id="K1"), dict(id="K2"))
        self.flow("init")

    def test_ledger_effective_subset_and_citations(self):
        self.bind()
        base = [dict(id="K1"), dict(id="K2")]
        self.ledger(
            *base,
            dict(id="K1", version=2, status="proposed"),
            dict(id="K2", version=2, effective="2999-01-01"),
        )
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.ledger(*base, dict(id="K1", version=2, text="updated"))
        item = self.flow("next")
        self.assertEqual(item["pending"], 1)
        task = item["task"]
        self.assertEqual(task["affected_sections"], ["A_ID"])
        self.assertEqual(task["fact_delta"]["K1"]["after"]["version"], 2)
        self.assertEqual(
            task["finish_requirements"]["required_citations"],
            ["facts.knowledge.jsonl#3"],
        )
        for n in [1, 2]:
            self.cli(
                "workflow",
                ".",
                "finish",
                task["token"],
                "--unchanged",
                "--summary",
                "reason",
                "--cite",
                f"facts.knowledge.jsonl#{n}",
                ok=False,
            )
        self.complete("unchanged", "--cite", "facts.knowledge.jsonl#3")
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.ledger(*base)
        self.assertIn("A.md", self.flow("scan")["issues"])

    def test_ledger_conflict_retirement_and_diagnostic(self):
        self.bind()
        base = [dict(id="K1"), dict(id="K2")]
        self.ledger(*base, dict(id="K1", version=2, authority="other"))
        result = json.loads(self.cli("prodoc_lsp", "--diagnose", "A.md", ok=False))
        self.assertEqual(result["first"]["rule"], "knowledge.ledger")
        self.ledger(*base, dict(id="K1", version=2, status="retired"))
        task = self.flow("next")["task"]
        self.assertEqual(task["retired_ids"], ["K1"])
        self.assertEqual(task["finish_requirements"]["modes"], ["review"])
        self.assertEqual(self.complete("review")["held"][0]["target"], "A.md")
        self.put("A.md", (self.root / "A.md").read_text().replace("K1", "K3"))
        result = json.loads(self.cli("prodoc_lsp", "--diagnose", "A.md", ok=False))
        self.assertEqual(result["first"]["rule"], "knowledge.binding")
        self.cli("validate_prodoc", "A.md", ok=False)

    def test_binding_only_change_does_not_propagate(self):
        self.bind()
        doc = (self.root / "A.md").read_text()
        self.put("A.md", doc.replace("K1", "K2"))
        task = self.flow("next")["task"]
        self.assertEqual(task["changed"], [])
        self.assertEqual(task["bindings"], {"A_ID": ["K2"]})
        self.assertEqual(
            self.complete("unchanged", "--cite", "facts.knowledge.jsonl#2")["pending"],
            0,
        )

    def test_retired_at_init_requires_review(self):
        self.ledger(dict(id="K1"), dict(id="K1", status="retired", version=2))
        self.put(
            "A.md",
            (self.root / "A.md")
            .read_text()
            .replace("facts.md", "facts.knowledge.jsonl"),
        )
        self.flow("init")
        task = self.flow("next")["task"]
        self.assertEqual(task["retired_ids"], ["K1"])
        self.assertEqual(task["finish_requirements"]["modes"], ["review"])

    def test_swap_section_evidence_requires_both_current_lines(self):
        self.ledger(dict(id="K1"), dict(id="K2"))
        doc = (
            (self.root / "A.md")
            .read_text()
            .replace("facts.md", "facts.knowledge.jsonl")
            + "<!-- prodoc-evidence: K1 -->\n## [ALT](@) Other\n<!-- prodoc-evidence: K2 -->\n"
        )
        self.put("A.md", doc)
        self.flow("init")
        self.put(
            "A.md", doc.replace("K1", "TMP").replace("K2", "K1").replace("TMP", "K2")
        )
        t = self.flow("next")["task"]
        self.assertEqual(t["fact_delta"], {})
        self.assertEqual(set(t["affected_sections"]), {"A_ID", "ALT"})
        self.assertEqual(t["binding_delta"]["ALT"], {"before": ["K2"], "after": ["K1"]})
        self.assertEqual(t["finish_requirements"]["min_citations"], 2)
        error = self.cli(
            "workflow",
            ".",
            "finish",
            t["token"],
            "--unchanged",
            "--cite",
            "facts.knowledge.jsonl#1",
            "--summary",
            "partial",
            ok=False,
        )
        self.assertIn("facts.knowledge.jsonl#2", error)
        self.assertIn("K2", error)
        self.assertEqual(
            self.complete(
                "unchanged",
                "--cite",
                "facts.knowledge.jsonl#1",
                "--cite",
                "facts.knowledge.jsonl#2",
            )["pending"],
            0,
        )
        self.assertEqual(self.flow("history")[-1]["binding_delta"], t["binding_delta"])

    def test_binding_order_and_duplicate(self):
        self.ledger(dict(id="K1"), dict(id="K2"))
        doc = (
            (self.root / "A.md")
            .read_text()
            .replace("facts.md", "facts.knowledge.jsonl")
        )
        a, b = ["<!-- prodoc-evidence: " + k + " -->\n" for k in ("K1", "K2")]
        self.put("A.md", doc + a + b)
        self.flow("init")
        self.put("A.md", doc + b + a)
        self.assertEqual(self.flow("scan")["pending"], 0)
        self.put("A.md", doc + b + a + b)
        problem = json.loads(self.cli("prodoc_lsp", "--inspect", "A.md", ok=False))[
            "diagnostics"
        ][0]
        self.assertIn("K2 중복", problem["message"])
        self.assertEqual(
            problem["relatedInformation"][0]["location"]["range"]["start"]["line"],
            len(doc.splitlines()),
        )

    def test_partial_detach_preserves_other_ledger_and_reconnection(self):
        self.ledger(dict(id="K2"))
        (self.root / "facts.knowledge.jsonl").rename(
            self.root / "extra.knowledge.jsonl"
        )
        self.ledger(dict(id="K1"))
        doc = (
            (self.root / "A.md")
            .read_text()
            .replace("facts.md", "facts.knowledge.jsonl")
        )
        both = doc.replace(
            "facts.knowledge.jsonl",
            "facts.knowledge.jsonl\n    - extra.knowledge.jsonl",
        )
        self.put("A.md", both)
        self.flow("init")
        self.put("A.md", doc)
        self.ledger(dict(id="K1", text="overwritten"))
        issue = self.flow("scan")["issues"]["A.md"]
        self.assertEqual(issue["rule"], "workflow.history")
        self.assertIn("K1 v1", issue["actual"])
        self.ledger(dict(id="K1"))
        self.complete("unchanged", "--cite", "facts.knowledge.jsonl#1")
        other = self.root / "extra.knowledge.jsonl"
        original = other.read_text()
        self.put("A.md", both)
        self.put(other.name, original.replace("limit", "overwrite"))
        self.assertIn("K2 v1", self.flow("scan")["issues"]["A.md"]["actual"])
        self.put(other.name, original)
        self.complete(
            "unchanged",
            "--cite",
            "extra.knowledge.jsonl#1",
            "--cite",
            "facts.knowledge.jsonl#1",
        )
        self.assertEqual(self.flow("scan")["pending"], 0)

    def test_retire_requires_live_predecessor(self):
        self.put(
            "A.md",
            (self.root / "A.md")
            .read_text()
            .replace("facts.md", "facts.knowledge.jsonl"),
        )
        approved = dict(id="K1")
        retired = dict(id="K1", status="retired", version=2)
        for prefix in [[], [dict(id="K1", status="proposed")], [approved, retired]]:
            version = 3 if len(prefix) == 2 else 1
            self.ledger(*prefix, dict(retired, version=version))
            self.cli("validate_prodoc", "A.md", ok=False)
            first = json.loads(self.cli("prodoc_lsp", "--diagnose", "A.md", ok=False))[
                "first"
            ]
            self.assertEqual(first["rule"], "knowledge.ledger")
            self.assertIn("폐기 대상 없음", first["actual"])
        self.ledger(approved, retired, dict(approved, version=3))
        self.cli("validate_prodoc", "A.md")

    def test_source_history_blocks_incoming_until_repaired(self):
        self.bind()
        self.amend("A.md")
        self.complete("changed", "--cite", "facts.knowledge.jsonl#1")
        task = self.flow("next")["task"]
        self.assertEqual(task["source"], "A.md")
        self.ledger(dict(id="K1", text="rewritten"), dict(id="K2"))
        error = json.loads(
            self.cli(
                "workflow",
                "--json-errors",
                ".",
                "finish",
                task["token"],
                "--unchanged",
                "--summary",
                "check",
                "--trace",
                "A_ID=B_ID",
                ok=False,
            )
        )
        self.assertEqual(error["error"]["rule"], "workflow.history")
        self.ledger(dict(id="K1"), dict(id="K2"))
        self.assertEqual(self.flow("next")["task"]["id"], task["id"])
        self.assertEqual(
            self.complete("unchanged", "--trace", "A_ID=B_ID")["pending"], 0
        )

    def test_split_resume_confirm_and_propagate(self):
        self.flow("init")
        self.put(
            "A.md",
            (self.root / "A.md").read_text().replace("A_ID", "LEFT")
            + "## [RIGHT](@) Other\n",
        )
        pairs = ["A_ID=LEFT", "A_ID=RIGHT"]
        held = self.complete("review", "--replace", pairs[0], "--replace", pairs[1])
        self.flow("resume", held["held"][0]["id"])
        t = self.flow("next")["task"]
        self.assertTrue(t["replacement_ready"])
        self.assertEqual(t["replacement_pairs"], pairs)
        bad = json.loads(
            self.cli(
                "workflow",
                "--json-errors",
                ".",
                "finish",
                t["token"],
                "--changed",
                "--summary",
                "missing approval",
                "--cite",
                "facts.md#1",
                ok=False,
            )
        )
        self.assertEqual(bad["error"]["rule"], "workflow.replacement")
        self.complete("changed", "--confirm-replacement", "--cite", "facts.md#1")
        self.assertEqual(self.flow("history")[-1]["replacements"], pairs)
        child = self.flow("next")["task"]
        self.assertEqual(child["source_replacements"], pairs)
        self.assertEqual(child["input_sections"], ["LEFT", "RIGHT"])
        self.amend("B.md")
        self.complete(
            "changed",
            "--trace",
            "LEFT=B_ID",
            "--trace",
            "RIGHT=B_ID",
            "--cite",
            "facts.md#1",
        )
        self.assertIsNone(self.flow("next")["task"])

    def test_merge_incomplete_duplicate_and_stale(self):
        doc = (self.root / "A.md").read_text()
        self.put("A.md", doc + "## [ALT](@) Other\n")
        self.flow("init")
        self.put("A.md", doc.replace("A_ID", "COMBINED"))
        t = self.flow("next")["task"]
        first = "A_ID=COMBINED"
        for pairs in [
            [first],
            [first, first],
            [first, "ALT=GHOST"],
            ["OTHER=COMBINED"],
        ]:
            flags = [v for pair in pairs for v in ("--replace", pair)]
            err = self.cli(
                "workflow",
                ".",
                "finish",
                t["token"],
                "--review",
                "--summary",
                "bad",
                *flags,
                ok=False,
            )
            self.assertIn("workflow.replacement", err)
        pairs = ["--replace", first, "--replace", "ALT=COMBINED"]
        self.complete("review", *pairs)
        self.amend("facts.md")
        self.flow("resume", t["id"])
        stale = self.flow("next")["task"]
        self.assertFalse(stale["replacement_ready"])
        self.assertEqual(stale["finish_requirements"]["modes"], ["review"])
        self.complete("review", *pairs)
        self.flow("resume", t["id"])
        self.complete("changed", "--confirm-replacement", "--cite", "facts.md#1")
        self.assertEqual(
            self.flow("history")[-1]["replacements"], [first, "ALT=COMBINED"]
        )

    def test_old_id_cannot_map_to_unchanged_or_missing(self):
        doc = (self.root / "A.md").read_text()
        self.put("A.md", doc + "## [ALT](@) Other\n")
        self.flow("init")
        self.put("A.md", doc)
        t = self.flow("next")["task"]
        self.cli(
            "workflow",
            ".",
            "finish",
            t["token"],
            "--review",
            "--replace",
            "ALT=A_ID",
            "--summary",
            "bad",
            ok=False,
        )
        self.complete("review")
        self.flow("resume", t["id"])
        self.assertEqual(
            self.flow("next")["task"]["finish_requirements"]["modes"], ["review"]
        )

    def overlapping_inputs(self):
        self.doc("C", "downstream", "B")
        self.doc("D", "lateral", "C")
        self.flow("init")
        self.amend("A.md")
        self.amend("C.md")
        for _ in range(2):
            self.complete("changed", "--cite", "facts.md#1")

    def test_draft_cannot_switch_to_other_source(self):
        self.overlapping_inputs()
        first = self.flow("next")["task"]
        self.assertEqual(first["source"], "A.md")
        self.amend("B.md")
        original = (self.root / "A.md").read_text()
        self.put("A.md", original.replace("facts.md", "missing.md"))
        scan = self.flow("scan")
        self.assertEqual(scan["drafts"]["B.md"]["id"], first["id"])
        self.cli("workflow", ".", "next", ok=False)
        self.flow("start", "D.md", "--summary", "independent")
        self.assertEqual(self.flow("next")["task"]["target"], "D.md")
        self.complete("unchanged", "--cite", "facts.md#1")
        self.put("A.md", original)
        self.assertEqual(self.flow("next")["task"]["id"], first["id"])
        self.complete("changed", "--cite", "facts.md#1", "--trace", "A_ID=B_ID")
        second = self.flow("next")["task"]
        self.assertEqual(second["source"], "C.md")
        self.assertEqual(second["changed"], [])

    def test_related_revision_expires_decision(self):
        self.overlapping_inputs()
        t = self.flow("next")["task"]
        self.assertEqual(t["related_inputs"][0]["status"], "current")
        original = (self.root / "C.md").read_text()
        for content, status in [
            (original.replace("limit 15", "limit 19"), "stale"),
            (original.replace("limit 15", "limit 21"), "stale"),
            (original.replace("facts.md", "broken.md"), "blocked"),
            (original, "current"),
        ]:
            self.put("C.md", content)
            err = self.cli(
                "workflow",
                ".",
                "finish",
                t["token"],
                "--unchanged",
                "--summary",
                "old",
                "--trace",
                "A_ID=B_ID",
                ok=False,
            )
            self.assertIn("workflow.stale", err)
            t = self.flow("next")["task"]
            self.assertEqual(t["related_inputs"][0]["status"], status)
        self.complete("unchanged", "--trace", "A_ID=B_ID")
        self.assertEqual(
            self.flow("history")[-1]["related_inputs"], t["related_inputs"]
        )

    def test_unassigned_multi_source_edit_needs_self_review(self):
        self.overlapping_inputs()
        self.amend("B.md")
        current = self.flow("next")
        task = current["task"]
        self.assertEqual(task["direction"], "self")
        self.assertEqual(current["drafts"]["B.md"]["id"], task["id"])
        self.assertEqual(len(task["related_inputs"]), 2)
        held = self.complete("review")
        self.flow("resume", held["held"][0]["id"])
        self.assertEqual(self.flow("next")["task"]["id"], task["id"])
        self.complete("changed", "--cite", "facts.md#1")
        self.assertEqual(self.flow("next")["task"]["changed"], [])
