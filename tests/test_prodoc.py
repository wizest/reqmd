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
