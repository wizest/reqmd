"""Guard the original cases and distinguish model output from LSP results."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import skill_eval


class SkillEvaluation(unittest.TestCase):
    def test_reference_answers(self):
        client = skill_eval.LanguageServer(skill_eval.ROOT / "reqmd")
        self.addCleanup(client.close)
        for i, (_, args, expected) in enumerate(
            skill_eval.CASES + skill_eval.EXTENDED, 1
        ):
            with self.subTest(case=i):
                self.assertEqual(skill_eval.reference(client, args, expected), expected)

    def test_equal_score_does_not_hide_lost_cases(self):
        answers = [expected for _, _, expected in skill_eval.CASES]
        with tempfile.TemporaryDirectory() as root:
            paths = []
            for missed in (1, 2):
                path = Path(root) / f"{missed}.jsonl"
                path.write_text(
                    "".join(
                        json.dumps(None if i == missed else a) + "\n"
                        for i, a in enumerate(answers, 1)
                    ),
                    encoding="utf8",
                )
                paths.append(path)
            result = subprocess.run(
                [
                    sys.executable,
                    skill_eval.__file__,
                    "--score",
                    paths[1],
                    "--baseline-answers",
                    paths[0],
                ],
                text=True,
                capture_output=True,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Regressions [2] Improvements [1]", result.stdout)
        self.assertIn("5/6", result.stdout)
