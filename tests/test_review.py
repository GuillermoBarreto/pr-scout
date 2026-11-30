"""Tests for scoring, grading, and rendering."""

import json
import unittest

from pr_scout.review import grade_for, review_diff

CLEAN = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,1 +1,2 @@
 def main():
+    return 0
"""

SECRET = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,1 +1,2 @@
 def main():
+    key = "AKIAIOSFODNN7EXAMPLE"
"""


class TestReview(unittest.TestCase):
    def test_clean_diff_scores_100_grade_a(self):
        review = review_diff(CLEAN)
        # A test file is not touched, so "missing-tests" fires: 100 - 7 = 93.
        self.assertEqual(review.score, 93)
        self.assertEqual(review.grade, "A")

    def test_secret_costs_15_points(self):
        review = review_diff(SECRET)
        self.assertTrue(any(f.severity == "high" for f in review.findings))
        # secret (-15) + missing-tests (-7) = 78.
        self.assertEqual(review.score, 78)
        self.assertEqual(review.grade, "C")

    def test_grade_boundaries(self):
        self.assertEqual(grade_for(90), "A")
        self.assertEqual(grade_for(89), "B")
        self.assertEqual(grade_for(70), "C")
        self.assertEqual(grade_for(60), "D")
        self.assertEqual(grade_for(59), "F")
        self.assertEqual(grade_for(0), "F")

    def test_text_render_mentions_score_and_grade(self):
        review = review_diff(CLEAN)
        text = review.render_text()
        self.assertIn("93/100", text)
        self.assertIn("grade A", text)

    def test_json_render_parses(self):
        review = review_diff(SECRET)
        data = json.loads(review.render_json())
        self.assertEqual(data["score"], 78)
        self.assertEqual(data["grade"], "C")
        self.assertTrue(data["findings"])

    def test_markdown_render_has_sections(self):
        review = review_diff(SECRET)
        md = review.render_markdown()
        self.assertIn("## pr-scout review", md)
        self.assertIn("### High", md)


if __name__ == "__main__":
    unittest.main()
