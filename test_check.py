import subprocess
import sys
import unittest
from unittest.mock import patch

import check


class CheckTests(unittest.TestCase):
    def test_unknown_check_cannot_run_commands(self):
        with (
            patch.object(sys, "argv", ["check.py", "ruff ; echo"]),
            patch.object(check, "run_check") as run,
            self.assertRaises(SystemExit) as error,
        ):
            check.main()
        self.assertEqual(error.exception.code, 2)
        run.assert_not_called()

    def test_missing_tool_does_not_hide_later_results(self):
        with (
            patch.object(sys, "argv", ["check.py", "ruff actionlint ruff"]),
            patch.object(
                check, "run_check", side_effect=[FileNotFoundError(), True]
            ) as run,
        ):
            self.assertEqual(check.main(), 1)
            self.assertEqual(run.call_count, 2)

    def test_gofmt_output_means_failure(self):
        with (
            patch("subprocess.check_output", return_value=b"a b.go\0"),
            patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, "a b.go\n"),
            ) as run,
        ):
            self.assertFalse(check.run_check("gofmt"))
            self.assertEqual(run.call_args.args[0], ["gofmt", "-l", "./a b.go"])

    def test_no_matching_files_fails(self):
        with patch("subprocess.check_output", return_value=b""):
            self.assertFalse(check.run_check("shellcheck"))
