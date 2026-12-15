import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / ".codex/skills/reqmd/scripts"


class ReqMdTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for directory in ("sys", "sw"):
            (self.root / directory).mkdir()

    def write(self, path, text):
        (self.root / path).write_text(text, encoding="utf-8")

    def read(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def tool(self, name, *terms, status=0):
        result = subprocess.run([sys.executable, SCRIPTS / (name + ".py"), self.root, *terms],
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        return result.stdout

    def test_path_scoped_links(self):
        self.write("sys/a.md", "## [A](@)\n[signal](=)")
        self.write("sw/a.md", "## [A](@)\n[signal](=) [signal](../sys/=)")
        self.tool("reqmd_fix")
        self.assertIn("[signal](../sys/=#signal)", self.read("sw/@.md"))
        self.assertIn("[A](../sw/@#a)", self.read("sys/=.md"))
        self.assertNotIn("sys/", self.tool("analyze_impact", "sw/=#signal"))
        self.assertIn("No index changes", self.tool("update_index"))
        self.write("sw/@.md", self.read("sw/@.md").replace("- [signal](../sys/=#signal)", ""))
        self.assertIn("missing link", self.tool("validate_reqmd", status=1))
        self.tool("reqmd_fix")

    def test_heading_and_reference_do_not_imply_trace(self):
        self.write("sw/a.md", "## [A](@)\nSee [B](@)\n### Notes\n[ignored](=) [X](@)\n### [B](@)\nText")
        self.tool("reqmd_fix")
        self.assertNotIn("- [", self.read("sw/@.md"))
        self.assertFalse((self.root / "sw/=.md").exists())
        self.write("sw/a.md", "## [A](@)\nSee [B](@)")
        self.assertIn("unknown identifier B", self.tool("validate_reqmd", status=1))

    def test_deletion_preserves_manual_links(self):
        self.write("sw/a.md", "## [A](@)\nText\n## [B](@)\nText")
        self.tool("update_index")
        self.write("sw/@.md", self.read("sw/@.md") + "- [A](@#a)\n")
        self.write("sw/a.md", "## [B](@)\nText")
        self.assertIn("missing source for A", self.tool("reqmd_fix", status=1))
        self.assertIn("- [A](@#a)", self.read("sw/@.md"))

    def test_duplicate_identifier(self):
        for doc in ("sw/a.md", "sw/b.md"):
            self.write(doc, "## [A](@)\nText")
        self.assertIn("duplicate identifier", self.tool("reqmd_fix", status=1))
        self.assertFalse((self.root / "sw/@.md").exists())

    def test_anchor_conflict_before_writes(self):
        self.write("sw/a.md", "## [A](@)\n[=Lamp](=) [=lamp](=)")
        self.assertIn("conflicting anchor", self.tool("update_index", status=1))
        self.assertFalse((self.root / "sw/=.md").exists())

    def test_missing_index(self):
        self.write("sw/a.md", "## [A](@)\nText")
        self.tool("update_index")
        self.write("sw/@.md", self.read("sw/@.md") + "- [B](../sys/@#b)\n")
        self.assertIn("missing target index", self.tool("validate_reqmd", status=1))

    def test_repair_keeps_target_directory(self):
        self.write("sys/a.md", "## [B](@)\nText")
        self.write("sw/a.md", "## [A](@)\nText")
        self.tool("update_index")
        self.write("sw/@.md", self.read("sw/@.md") + "- [B](../sys/@)\n")
        self.tool("reqmd_fix")
        self.assertIn("[B](../sys/@#b)", self.read("sw/@.md"))
        self.assertIn("sw/@.md#a", self.tool("analyze_impact", "sys/@#b"))

    def test_reference_must_resolve_in_target_directory(self):
        self.write("sys/a.md", "## [B](@)\nText")
        self.write("sw/a.md", "## [A](@)\nSee [B](@)")
        self.assertIn("unknown identifier B", self.tool("reqmd_fix", status=1))
        self.write("sw/a.md", "## [A](@)\nSee [B](../sys/@)")
        self.tool("reqmd_fix")
        self.assertNotIn("[B]", self.read("sw/@.md"))
