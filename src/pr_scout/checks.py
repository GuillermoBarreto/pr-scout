"""Heuristic checks run over a parsed diff.

Every check works offline on the diff text alone. Findings carry a
severity (high / medium / low / info) so the reviewer can score the
change and so callers can filter what they care about.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .diff import DiffFile

SEVERITIES = ("high", "medium", "low", "info")

_SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "looks like an AWS access key ID"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "looks like a GitHub personal access token"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "looks like a fine-grained GitHub token"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private key material"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "looks like an API secret key"),
    (re.compile(r"(?i)(?:password|passwd|secret|api[_-]?key)\s*[:=]\s*['\"][^'\"]{4,}['\"]"),
     "hardcoded credential assignment"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "looks like a Slack token"),
]

_DEBUG_PATTERNS = [
    (re.compile(r"\bprint\s*\("), "print() debug statement"),
    (re.compile(r"\bconsole\.(log|debug|warn)\s*\("), "console debug statement"),
    (re.compile(r"\bpdb\.set_trace\s*\("), "pdb breakpoint"),
    (re.compile(r"\bbreakpoint\s*\("), "breakpoint() call"),
    (re.compile(r"\bdebugger\b"), "debugger statement"),
    (re.compile(r"\bSystem\.out\.println\s*\("), "System.out.println debug statement"),
]

_TODO_RE = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
_CONFLICT_RE = re.compile(r"^(<<<<<<<|>>>>>>>)\s")
_LONG_FUNCTION_LINES = 50
_LONG_LINE_CHARS = 120
_LARGE_DIFF_ADDITIONS = 500
_HUGE_DIFF_ADDITIONS = 1000
_MANY_FILES = 10

_SOURCE_EXTS = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rb", ".rs")
_TEST_MARKERS = ("test", "spec")


@dataclass
class Finding:
    severity: str  # high | medium | low | info
    rule: str
    file: str
    line: int | None
    message: str

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"unknown severity: {self.severity!r}")


def check_secrets(files: list[DiffFile]) -> list[Finding]:
    findings = []
    for f in files:
        if f.is_binary or f.is_deleted:
            continue
        for line in f.added:
            for pattern, label in _SECRET_PATTERNS:
                if pattern.search(line.text):
                    findings.append(Finding(
                        "high", "secret", f.path, line.new_lineno,
                        f"Added line {label}: {line.text.strip()[:80]}",
                    ))
                    break
    return findings


def check_debug_statements(files: list[DiffFile]) -> list[Finding]:
    findings = []
    for f in files:
        if f.is_binary or f.is_deleted:
            continue
        for line in f.added:
            for pattern, label in _DEBUG_PATTERNS:
                if pattern.search(line.text):
                    findings.append(Finding(
                        "low", "debug-statement", f.path, line.new_lineno,
                        f"Left-over {label}: {line.text.strip()[:80]}",
                    ))
                    break
    return findings


def check_todos(files: list[DiffFile]) -> list[Finding]:
    findings = []
    for f in files:
        if f.is_binary or f.is_deleted:
            continue
        for line in f.added:
            match = _TODO_RE.search(line.text)
            if match:
                findings.append(Finding(
                    "low", "todo", f.path, line.new_lineno,
                    f"New {match.group(1)} marker: {line.text.strip()[:80]}",
                ))
    return findings


def check_line_length(files: list[DiffFile]) -> list[Finding]:
    findings = []
    for f in files:
        if f.is_binary or f.is_deleted:
            continue
        for line in f.added:
            if len(line.text) > _LONG_LINE_CHARS:
                findings.append(Finding(
                    "low", "long-line", f.path, line.new_lineno,
                    f"Added line is {len(line.text)} chars (over {_LONG_LINE_CHARS})",
                ))
    return findings


def check_whitespace_and_conflicts(files: list[DiffFile]) -> list[Finding]:
    findings = []
    for f in files:
        if f.is_binary or f.is_deleted:
            continue
        for line in f.added:
            if line.text != line.text.rstrip(" \t"):
                findings.append(Finding(
                    "low", "trailing-whitespace", f.path, line.new_lineno,
                    "Added line has trailing whitespace",
                ))
            elif _CONFLICT_RE.match(line.text):
                findings.append(Finding(
                    "high", "conflict-marker", f.path, line.new_lineno,
                    "Merge conflict marker left in the diff",
                ))
    return findings


def check_long_functions(files: list[DiffFile]) -> list[Finding]:
    """Flag Python functions whose added body exceeds the line budget."""
    findings = []
    def_re = re.compile(r"^(\s*)def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    for f in files:
        if f.is_binary or f.is_deleted or not f.new_path.endswith(".py"):
            continue
        current_name: str | None = None
        current_indent = 0
        current_start: int | None = None
        current_count = 0

        def flush() -> None:
            if current_name is not None and current_count > _LONG_FUNCTION_LINES:
                findings.append(Finding(
                    "medium", "long-function", f.path, current_start,
                    f"Function {current_name}() adds {current_count} lines "
                    f"(over {_LONG_FUNCTION_LINES}) — consider splitting it",
                ))

        for line in f.added:
            match = def_re.match(line.text)
            indent = len(line.text) - len(line.text.lstrip(" "))
            if match and (current_name is None or indent <= current_indent):
                flush()
                current_name = match.group(2)
                current_indent = indent
                current_start = line.new_lineno
                current_count = 0
            elif current_name is not None:
                if line.text.strip() == "":
                    continue
                if indent <= current_indent and re.match(
                    r"^(def |class |@)", line.text.lstrip()
                ):
                    flush()
                    current_name = None
                    current_count = 0
                    match = def_re.match(line.text)
                    if match:
                        current_name = match.group(2)
                        current_indent = indent
                        current_start = line.new_lineno
                        current_count = 0
                else:
                    current_count += 1
        flush()
    return findings


def check_diff_size(files: list[DiffFile]) -> list[Finding]:
    additions = sum(f.additions for f in files)
    findings = []
    if additions > _HUGE_DIFF_ADDITIONS:
        findings.append(Finding(
            "medium", "huge-diff", "", None,
            f"Diff adds {additions} lines (over {_HUGE_DIFF_ADDITIONS}) — "
            "large changes are hard to review; consider splitting the PR",
        ))
    elif additions > _LARGE_DIFF_ADDITIONS:
        findings.append(Finding(
            "low", "large-diff", "", None,
            f"Diff adds {additions} lines (over {_LARGE_DIFF_ADDITIONS})",
        ))
    if len(files) > _MANY_FILES:
        findings.append(Finding(
            "low", "many-files", "", None,
            f"Diff touches {len(files)} files (over {_MANY_FILES})",
        ))
    return findings


def check_missing_tests(files: list[DiffFile]) -> list[Finding]:
    touched_source = [
        f for f in files
        if not f.is_binary and not f.is_deleted
        and f.new_path.endswith(_SOURCE_EXTS)
        and not any(marker in f.new_path.lower() for marker in _TEST_MARKERS)
    ]
    touched_tests = [
        f for f in files
        if not f.is_binary and not f.is_deleted
        and any(marker in f.new_path.lower() for marker in _TEST_MARKERS)
    ]
    if touched_source and not touched_tests:
        names = ", ".join(sorted({f.path for f in touched_source})[:3])
        return [Finding(
            "medium", "missing-tests", "", None,
            f"Source files changed ({names}) but no test file was touched",
        )]
    return []


ALL_CHECKS = (
    check_secrets,
    check_debug_statements,
    check_todos,
    check_line_length,
    check_whitespace_and_conflicts,
    check_long_functions,
    check_diff_size,
    check_missing_tests,
)


def run_checks(files: list[DiffFile]) -> list[Finding]:
    """Run every check and return findings sorted by severity then file."""
    order = {name: i for i, name in enumerate(SEVERITIES)}
    findings: list[Finding] = []
    for check in ALL_CHECKS:
        findings.extend(check(files))
    findings.sort(key=lambda f: (order[f.severity], f.file, f.line or 0))
    return findings
