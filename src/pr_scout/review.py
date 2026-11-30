"""Score a reviewed diff and render the result as text, Markdown, or JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .checks import Finding, run_checks
from .diff import DiffFile, diff_stats, parse_diff

_DEDUCTIONS = {"high": 15, "medium": 7, "low": 3, "info": 0}


def grade_for(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


@dataclass
class Review:
    files: list[DiffFile]
    findings: list[Finding] = field(default_factory=list)
    score: int = 100
    grade: str = "A"

    @property
    def stats(self) -> dict:
        return diff_stats(self.files)

    def by_severity(self, severity: str) -> list[Finding]:
        return [f for f in self.findings if f.severity == severity]

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "grade": self.grade,
            "stats": self.stats,
            "findings": [
                {
                    "severity": f.severity,
                    "rule": f.rule,
                    "file": f.file,
                    "line": f.line,
                    "message": f.message,
                }
                for f in self.findings
            ],
        }

    def render_text(self) -> str:
        stats = self.stats
        lines = [
            f"pr-scout review — score {self.score}/100 (grade {self.grade})",
            f"{stats['files_changed']} file(s) changed, "
            f"+{stats['additions']} -{stats['deletions']}",
            "",
        ]
        if not self.findings:
            lines.append("No issues found. Ship it.")
            return "\n".join(lines)
        for finding in self.findings:
            where = finding.file
            if finding.line is not None:
                where += f":{finding.line}"
            lines.append(f"[{finding.severity.upper()}] {where} — {finding.message}")
        return "\n".join(lines)

    def render_markdown(self) -> str:
        stats = self.stats
        lines = [
            f"## pr-scout review — {self.score}/100 (grade {self.grade})",
            "",
            f"{stats['files_changed']} file(s) changed, "
            f"+{stats['additions']} -{stats['deletions']}",
            "",
        ]
        if not self.findings:
            lines.append("No issues found. :shipit:")
            return "\n".join(lines)
        for severity in ("high", "medium", "low", "info"):
            group = self.by_severity(severity)
            if not group:
                continue
            lines.append(f"### {severity.capitalize()} ({len(group)})")
            lines.append("")
            for finding in group:
                where = finding.file
                if finding.line is not None:
                    where += f":{finding.line}"
                lines.append(f"- **{where}** — {finding.message}")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def render_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


def review_diff(text: str) -> Review:
    """Parse diff text, run the checks, and score the result."""
    files = parse_diff(text)
    findings = run_checks(files)
    score = 100
    for finding in findings:
        score -= _DEDUCTIONS[finding.severity]
    score = max(0, score)
    return Review(files=files, findings=findings, score=score, grade=grade_for(score))
