"""Tests for the CLI entry point."""

import json
import os
import tempfile
import unittest
from unittest import mock

from pr_scout.cli import main

DIFF = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,1 +1,3 @@
 def main():
+    print("debug")
+    return 0
"""


class TestCli(unittest.TestCase):
    def _write_diff(self):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".diff", delete=False)
        tmp.write(DIFF)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_text_output_and_zero_exit(self):
        with mock.patch("sys.stdout") as stdout:
            code = main([self._write_diff()])
        self.assertEqual(code, 0)
        output = "".join(call.args[0] for call in stdout.write.call_args_list)
        self.assertIn("pr-scout review", output)

    def test_json_output_parses(self):
        with mock.patch("sys.stdout") as stdout:
            code = main([self._write_diff(), "--format", "json"])
        self.assertEqual(code, 0)
        output = "".join(call.args[0] for call in stdout.write.call_args_list)
        data = json.loads(output)
        self.assertIn("score", data)
        self.assertTrue(data["findings"])

    def test_fail_on_high_exits_1_when_secret_present(self):
        secret_diff = DIFF.replace(
            'print("debug")', 'key = "AKIAIOSFODNN7EXAMPLE"'
        )
        with tempfile.NamedTemporaryFile("w", suffix=".diff", delete=False) as tmp:
            tmp.write(secret_diff)
            path = tmp.name
        self.addCleanup(os.unlink, path)
        with mock.patch("sys.stdout"):
            code = main([path, "--fail-on-high"])
        self.assertEqual(code, 1)

    def test_missing_file_exits_2(self):
        with mock.patch("sys.stderr"):
            code = main(["/nonexistent/changes.diff"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
