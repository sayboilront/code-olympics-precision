import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
MAIN = os.path.join(ROOT, "main.py")


def run_cli(args, stdin_text=None):
    return subprocess.run(
        [sys.executable, MAIN] + args,
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=30,
    )


class Cli(unittest.TestCase):
    def test_single_expression_argument(self):
        proc = run_cli(["$10.00 + $2.50"])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "USD 12.50")

    def test_expression_split_across_arguments(self):
        proc = run_cli(["2024-01-31", "+", "1", "month"])
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.strip(), "2024-02-29")

    def test_bad_input_exit_2_no_traceback(self):
        proc = run_cli(["$10.00 +"])
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stderr.startswith("error:"))
        self.assertNotIn("Traceback", proc.stderr)

    def test_empty_argument_is_an_error(self):
        proc = run_cli([""])
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)

    def test_help(self):
        proc = run_cli(["--help"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Precision calculator", proc.stdout)

    def test_stdin_mode_multiple_lines(self):
        proc = run_cli([], stdin_text="$1.00 + $1.00\n2024-02-29\n")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(
            proc.stdout.strip().splitlines(), ["USD 2.00", "2024-02-29"]
        )

    def test_stdin_mode_bad_line_marks_failure(self):
        proc = run_cli([], stdin_text="$1.00\ngarbage!!!\n")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("USD 1.00", proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)

    def test_garbage_input_no_traceback(self):
        # null bytes cannot be passed in argv (OS limit), so use stdin
        proc = run_cli([], stdin_text="\x00\x01 not a real expression $$$\n")
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
