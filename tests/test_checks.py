"""Tests for the heuristic checks."""

import unittest

from pr_scout.checks import run_checks
from pr_scout.diff import parse_diff


def diff_for(body: str, path: str = "app.py") -> str:
    return (
        f"diff --git a/{path} b/{path}\n"
        f"--- a/{path}\n"
        f"+++ b/{path}\n"
        "@@ -1,1 +1,99 @@\n"
        + body
    )


def findings_for(body: str, path: str = "app.py"):
    return run_checks(parse_diff(diff_for(body, path)))


class TestSecrets(unittest.TestCase):
    def test_flags_aws_key(self):
        findings = findings_for('+api_key = "AKIAIOSFODNN7EXAMPLE"\n')
        self.assertTrue(any(f.rule == "secret" and f.severity == "high" for f in findings))

    def test_flags_github_token(self):
        findings = findings_for('+token = "ghp_abcdefghij1234567890"\n')
        self.assertTrue(any(f.rule == "secret" for f in findings))

    def test_clean_code_has_no_secret_finding(self):
        findings = findings_for('+name = "pr-scout"\n')
        self.assertFalse(any(f.rule == "secret" for f in findings))


class TestDebugAndTodos(unittest.TestCase):
    def test_flags_print_and_todo(self):
        findings = findings_for('+print("debug")\n+# TODO: remove this\n')
        rules = {f.rule for f in findings}
        self.assertIn("debug-statement", rules)
        self.assertIn("todo", rules)

    def test_flags_long_line(self):
        findings = findings_for("+" + "x" * 121 + "\n")
        self.assertTrue(any(f.rule == "long-line" for f in findings))

    def test_flags_trailing_whitespace(self):
        findings = findings_for("+value = 1   \n")
        self.assertTrue(any(f.rule == "trailing-whitespace" for f in findings))

    def test_flags_conflict_marker(self):
        findings = findings_for("+<<<<<<< HEAD\n")
        self.assertTrue(any(
            f.rule == "conflict-marker" and f.severity == "high" for f in findings
        ))


class TestStructureChecks(unittest.TestCase):
    def test_missing_tests_when_source_changes_without_tests(self):
        findings = findings_for('+def new_feature():\n+    return True\n')
        self.assertTrue(any(f.rule == "missing-tests" for f in findings))

    def test_no_missing_tests_when_test_file_present(self):
        body = (
            "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n"
            "@@ -1,1 +1,2 @@\n+def new_feature():\n+    return True\n"
            "diff --git a/test_app.py b/test_app.py\n--- a/test_app.py\n+++ b/test_app.py\n"
            "@@ -1,1 +1,2 @@\n+def test_new_feature():\n+    assert True\n"
        )
        findings = run_checks(parse_diff(body))
        self.assertFalse(any(f.rule == "missing-tests" for f in findings))

    def test_long_function_flagged(self):
        body = "+def big():\n" + "".join(f"+    step_{i}()\n" for i in range(55))
        findings = findings_for(body)
        flagged = [f for f in findings if f.rule == "long-function"]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0].severity, "medium")

    def test_short_function_not_flagged(self):
        body = "+def small():\n+    return 1\n"
        findings = findings_for(body)
        self.assertFalse(any(f.rule == "long-function" for f in findings))

    def test_large_diff_flagged(self):
        body = "".join(f"+line {i}\n" for i in range(600))
        findings = findings_for(body, path="data.txt")
        self.assertTrue(any(f.rule == "large-diff" for f in findings))


if __name__ == "__main__":
    unittest.main()
