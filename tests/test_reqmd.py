import re
import shutil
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
        report = self.tool("analyze_impact", "sw/=#signal")
        self.assertIn("confirmed direct depth=1: sw/@.md#a", report)
        self.assertIn("confirmed indirect depth=2: sys/=.md#signal", report)
        self.assertNotIn("direct depth=1: sys/", report)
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

    def test_invalid_body_links_block_index_writes(self):
        for link, error in [("[Bad](=)", "invalid helper"), ("[signal](=#wrong)", "disagrees"), ("[A](@#wrong)", "disagrees")]:
            self.write("sw/a.md", "## [A](@)\n" + link)
            self.assertIn(error, self.tool("reqmd_fix", status=1))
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

    def test_only_local_definitions(self):
        for target in ("../sys/@", "@.md#req", "@#req"):
            with self.subTest(target=target):
                self.write("sw/a.md", f"## [REQ]({target})\nText")
                self.assertIn("must use local", self.tool("update_index", status=1))

    def test_prune_usage_only_for_surviving_requirements(self):
        self.write("sys/b.md", "## [B](@)\n[other](=)")
        self.write("sw/a.md", "## [A](@)\n[signal](../sys/=)")
        self.tool("reqmd_fix")
        self.write("sw/@.md", self.read("sw/@.md") + "- [B](../sys/@#b)\n")
        self.write("sys/=.md", self.read("sys/=.md").replace(
            "## signal", "## signal\n- [other](=#other)"))
        self.write("sw/a.md", "## [A](@)\nText")
        self.assertIn("stale usage", self.tool("validate_reqmd", status=1))
        self.assertIn("unused helper signal", self.tool("reqmd_fix"))
        self.assertIn("## signal\n- [other](=#other)", self.read("sys/=.md"))
        self.assertIn("[B](../sys/@#b)", self.read("sw/@.md"))
        self.assertNotIn("[signal]", self.read("sw/@.md"))
        self.assertNotIn("[A]", self.read("sys/=.md"))
        self.assertIn("No index changes", self.tool("update_index"))

    def test_invalid_yaml(self):
        for attrs in ("Key: [", "K: 1\nK: 1", "K: {x: 1, x: 2}", "- a"):
            with self.subTest(attrs=attrs):
                self.write("sw/a.md", f"## [A](@)\n```yaml\n{attrs}\n```\nText")
                self.assertIn("invalid YAML", self.tool("validate_reqmd", status=1))

    def test_yaml_position(self):
        block = "\n```yaml\nKeys: [a, b]\n```\n"
        for prefix in ("Text", block):
            self.write("sw/a.md", "## [A](@)\n" + prefix + block)
            self.assertIn("YAML allowed once", self.tool("update_index", status=1))
        self.write("sw/a.md", "## [A](@)\n" + block + "Body")
        self.tool("reqmd_fix")

    def test_table_and_code(self):
        self.write("sw/a.md", """## [A](@)
    [ignored](=)

| In | Out |
|---|---|
| [signal](=) | `[ignored](=)` |
``[MISSING](@) ` [ignored](=)``
~~~md
## [EXAMPLE](../sys/@)
[ignored](=)
~~~
````markdown
```
[ignored](=)
```
````
""")
        self.tool("reqmd_fix")
        self.assertIn("[signal]", self.read("sw/@.md"))
        self.assertNotIn("ignored", self.read("sw/=.md"))

    def test_index_self_links(self):
        self.write("sw/a.md", "## [A](@)\n[signal](=)")
        self.tool("reqmd_fix")
        for path, link in (("sw/@.md", "[A](../sw/@#a)"), ("sw/=.md", "[signal](=#signal)")):
            self.write(path, self.read(path) + "- " + link + "\n")
        self.assertEqual(self.tool("validate_reqmd", status=1).count("self-link"), 2)

    def test_index_lists_must_link_to_indexes(self):
        self.write("sw/a.md", "## [A](@)\nText")
        self.tool("update_index")
        original = self.read("sw/@.md")
        for item in ("- [B](doc.md#b)", "free text", "- [B](other/@.mdx#b)"):
            self.write("sw/@.md", original + item + "\n")
            self.assertIn("expected a list link", self.tool("validate_reqmd", status=1))

    def test_copyable_examples(self):
        docs = SCRIPTS.parents[3] / "reqmd"
        skill = SCRIPTS.parent / "references/examples.md"
        for directory, source, start, name in (
            ("basic", docs / "quick_start.md", 0, "SwReq.md"),
            ("template", docs / "quick_start.md", 3, "Document.md"),
            ("skill", skill, 0, "SwReq.md"),
        ):
            blocks = re.findall(r"^(`{3,})markdown\n(.*?)^\1$", source.read_text(encoding="utf-8"),
                                flags=re.M | re.S)
            (self.root / directory).mkdir()
            self.assertGreaterEqual(len(blocks), start + 3)
            for file, (_, body) in zip((name, "@.md", "=.md"), blocks[start:start + 3]):
                self.write(f"{directory}/{file}", body)
        self.tool("validate_reqmd")

    def test_repository_documents_are_in_sync(self):
        docs = SCRIPTS.parents[3] / "reqmd"
        shutil.copytree(docs, self.root / "docs")

        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*.md")}

        before = snapshot()
        self.tool("validate_reqmd")
        self.tool("reqmd_fix")
        after = snapshot()
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual([p for p in before if before[p] != after[p]], [])

    def test_scope_resolves_external_links(self):
        self.write("sys/a.md", "## [B](@)\nText")
        self.write("sw/a.md", "## [A](@)\n[B](../sys/@) [signal](../sys/=)")
        self.tool("reqmd_fix")
        self.write("sys/bad.md", "## [BAD](@)\n[UNKNOWN](@)")
        self.tool("validate_reqmd", "--target", "sw")
        self.tool("validate_reqmd", "--target", "..", status=2)
        self.write("sys/a.md", "Text")
        self.assertIn("unknown identifier B", self.tool("validate_reqmd", "--target", "sw", status=1))

    def test_ambiguous_query_requires_selection(self):
        for folder in ("sys", "sw"):
            self.write(folder + "/a.md", "## [A](@)\nText")
        self.tool("reqmd_fix")
        result = self.tool("analyze_impact", "A", status=2)
        for folder in ("sys", "sw"):
            self.assertIn(folder + "/@.md#a", result)
        self.assertNotIn("sys/", self.tool("analyze_impact", "sw/@#a"))

    def test_cycle_and_reverse_edges(self):
        self.write("sw/a.md", "".join(f"## [{name}](@)\nText\n" for name in "ABCD"))
        self.write("sw/@.md", "".join(
            f"## [{a}](a.md#{a.lower()})\n- [{b}](@#{b.lower()})\n"
            for a, b in zip("ABCD", "BCDA")))
        self.tool("validate_reqmd")
        report = self.tool("analyze_impact", "A")
        self.assertEqual(report.count("confirmed direct"), 2)
        self.assertIn("confirmed direct depth=1: sw/@.md#d", report)
        self.assertEqual(report.count("confirmed indirect"), 1)
        self.assertIn("depth=2: sw/@.md#c", report)

    def test_move_preserves_links_and_code(self):
        self.write("sw/a.md", "## [A](@) Name\n[B](@) [signal](=)\n### [B](@)\n[A](@)\n")
        self.write("sys/c.md", "## [C](@)\n[A](../sw/@) `[A](../sw/@)`\n")
        self.tool("reqmd_fix")
        self.write("sw/@.md", self.read("sw/@.md").replace(
            "- [signal]", "- [B](@#b)\n- [signal]") + "- [A](@#a)\n")
        args = ("move_requirement", "sw/@#a", "sw/control/Control.md")
        self.tool(*args)
        self.assertFalse((self.root / args[-1]).exists())
        self.tool(*args, "--apply")
        self.assertIn("[B](../@) [signal](../=)", self.read(args[-1]))
        self.assertIn("[A](control/@)", self.read("sw/a.md"))
        self.assertIn("[A](../sw/control/@) `[A](../sw/@)`", self.read("sys/c.md"))
        self.assertIn("[B](../@#b)", self.read("sw/control/@.md"))
        self.assertIn("[A](control/@#a)", self.read("sw/@.md"))
        self.assertIn("[A](control/@#a)", self.read("sw/=.md"))
        self.tool("validate_reqmd")

    def test_move_rejects_collision(self):
        for folder in ("sys", "sw"):
            self.write(folder + "/a.md", "## [A](@)\nText")
        self.tool("reqmd_fix")
        self.tool("move_requirement", "sw/@#a", "sys/a.md", "--apply", status=2)
        self.assertEqual(self.read("sw/a.md"), "## [A](@)\nText")

    def commit_fixture(self):
        for args in (["init", "-q"], ["add", "."],
                     ["-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                      "commit", "-qm", "baseline"]):
            subprocess.run(["git", *args], cwd=self.root, check=True)

    def test_baseline_detects_lost_links_after_regeneration(self):
        example = SCRIPTS.parents[3] / "reqmd/example"
        shutil.copytree(example, self.root / "example")
        self.commit_fixture()
        (self.root / "example/sw/@.md").unlink()
        self.tool("reqmd_fix")
        output = self.tool("validate_reqmd", "--baseline", "HEAD", status=1)
        self.assertEqual(output.count("missing relation since"), 13)
        self.assertIn("[SW_BLC_CONTROL]", output)
        self.tool("validate_reqmd", "--baseline", "unknown-ref", status=2)

    def test_baseline_ignores_direction_and_derived_usage(self):
        self.write("sw/a.md", "## [A](@)\n[speed](=)\n")
        self.write("sys/b.md", "## [B](@)\n[velocity](=)\n")
        self.tool("reqmd_fix")
        self.write("sw/@.md", self.read("sw/@.md") + "- [B](../sys/@#b)\n")
        self.write("sw/=.md", self.read("sw/=.md") + "- [velocity](../sys/=#velocity)\n")
        self.commit_fixture()
        self.write("sw/a.md", "## [A](@)\nText\n")
        self.write("sw/@.md", self.read("sw/@.md").replace("- [B](../sys/@#b)", ""))
        self.write("sys/@.md", self.read("sys/@.md") + "- [A](../sw/@#a)\n")
        self.tool("reqmd_fix")
        self.tool("validate_reqmd", "--baseline", "HEAD")
        self.write("sw/=.md", "# Helper Index\n\n## speed\n")
        report = self.tool("validate_reqmd", "--target", "sys", "--baseline", "HEAD", status=1)
        self.assertEqual(report.count("missing relation since"), 1)
        self.assertIn("[velocity]", report)
