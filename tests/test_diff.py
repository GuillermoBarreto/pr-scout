"""Tests for the unified diff parser."""

import unittest

from pr_scout.diff import diff_stats, parse_diff

SIMPLE = """diff --git a/app.py b/app.py
index 1111111..2222222 100644
--- a/app.py
+++ b/app.py
@@ -1,3 +1,5 @@
 import os
+import sys
 
 def main():
+    print("hello")
     return 0
"""

NEW_FILE = """diff --git a/new.py b/new.py
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/new.py
@@ -0,0 +1,2 @@
+def greet():
+    return "hi"
"""

DELETED_FILE = """diff --git a/old.py b/old.py
deleted file mode 100644
index 4444444..0000000
--- a/old.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def gone():
-    pass
"""


class TestParseDiff(unittest.TestCase):
    def test_parses_one_file_with_additions_and_context(self):
        files = parse_diff(SIMPLE)
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].new_path, "app.py")
        self.assertEqual(files[0].additions, 2)
        self.assertEqual(files[0].deletions, 0)
        self.assertEqual(files[0].added[0].text, "import sys")
        self.assertEqual(files[0].added[0].new_lineno, 2)

    def test_new_file_flag_and_path(self):
        files = parse_diff(NEW_FILE)
        self.assertTrue(files[0].is_new)
        self.assertEqual(files[0].path, "new.py")
        self.assertEqual(files[0].additions, 2)

    def test_deleted_file_uses_old_path(self):
        files = parse_diff(DELETED_FILE)
        self.assertTrue(files[0].is_deleted)
        self.assertEqual(files[0].path, "old.py")
        self.assertEqual(files[0].deletions, 2)

    def test_empty_diff_returns_no_files(self):
        self.assertEqual(parse_diff(""), [])

    def test_stats_sum_across_files(self):
        files = parse_diff(SIMPLE + NEW_FILE)
        stats = diff_stats(files)
        self.assertEqual(stats["files_changed"], 2)
        self.assertEqual(stats["additions"], 4)
        self.assertEqual(stats["deletions"], 0)


if __name__ == "__main__":
    unittest.main()
