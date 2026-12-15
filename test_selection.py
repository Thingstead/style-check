import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().with_name("check.py")


class SelectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "nested"
        self.project.mkdir()
        self.summary = self.root / "summary"
        self.git("init", "-q")
        (self.project / "go.mod").write_text("module example\n")
        (self.project / "old.go").write_text("package    example\n")
        (self.root / "outside.go").write_text("package outside\n")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "fixture",
        )

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def invoke(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, str(RUNNER), *args],
            cwd=self.project,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(self.summary)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def test_clean_diff_skips_old_violation_and_sibling(self):
        (self.root / "outside.go").write_text("package    outside\n")
        self.invoke("--base=HEAD")
        self.assertIn("gofmt | Skipped", self.summary.read_text())

    def test_rename_with_spaces_and_deleted_source(self):
        self.git("mv", "nested/old.go", "nested/new file.go")
        output = self.invoke("--base=HEAD", "--", "auto", expected=1)
        self.assertIn("new file.go", output)
        self.assertNotIn("old.go", output)
        self.assertIn("gofmt | Failed", self.summary.read_text())

    def test_unstaged_change_uses_working_tree(self):
        (self.project / "old.go").write_text("package example\n")
        self.invoke("--base=HEAD")
        self.assertIn("gofmt | Passed", self.summary.read_text())

    def test_config_change_checks_unchanged_files(self):
        (self.project / "go.mod").write_text("module renamed\n")
        self.assertIn("old.go", self.invoke("--base=HEAD", expected=1))

    def test_missing_base_fails(self):
        self.invoke("--base=missing-ref", expected=2)
        self.assertFalse(self.summary.exists())

    def test_no_checks_detected_fails(self):
        self.git("rm", "-q", "nested/go.mod")
        self.invoke(expected=2)

    def test_explicit_override(self):
        self.invoke("--base=HEAD", "ruff ruff-format")
        self.assertNotIn("gofmt", self.summary.read_text())
