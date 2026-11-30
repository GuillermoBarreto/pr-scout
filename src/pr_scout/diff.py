"""Parse unified diffs into structured file/line records.

Only the standard library is used. The parser is intentionally forgiving:
it skips headers it does not recognise instead of failing on them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class DiffLine:
    """A single line inside a hunk."""

    kind: str  # '+', '-', or ' '
    text: str
    new_lineno: int | None = None
    old_lineno: int | None = None


@dataclass
class DiffFile:
    """One file touched by a diff."""

    old_path: str
    new_path: str
    added: list[DiffLine] = field(default_factory=list)
    removed: list[DiffLine] = field(default_factory=list)
    is_new: bool = False
    is_deleted: bool = False
    is_binary: bool = False

    @property
    def additions(self) -> int:
        return len(self.added)

    @property
    def deletions(self) -> int:
        return len(self.removed)

    @property
    def path(self) -> str:
        """The path to show in reports: the new path, unless deleted."""
        return self.old_path if self.is_deleted else self.new_path


def parse_diff(text: str) -> list[DiffFile]:
    """Parse unified diff text into a list of DiffFile objects."""
    files: list[DiffFile] = []
    current: DiffFile | None = None
    new_no: int | None = None
    old_no: int | None = None
    in_hunk = False

    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            parts = raw.split(" ")
            old = parts[2][2:] if len(parts) > 2 and parts[2].startswith("a/") else ""
            new = parts[3][2:] if len(parts) > 3 and parts[3].startswith("b/") else ""
            current = DiffFile(old_path=old, new_path=new)
            files.append(current)
            in_hunk = False
            continue
        if current is None:
            continue
        if raw.startswith("new file mode"):
            current.is_new = True
        elif raw.startswith("deleted file mode"):
            current.is_deleted = True
        elif raw.startswith("Binary files "):
            current.is_binary = True
        elif raw.startswith("--- ") or raw.startswith("+++ "):
            continue
        elif raw.startswith("@@"):
            match = _HUNK_RE.match(raw)
            if match:
                old_no = int(match.group(1))
                new_no = int(match.group(3))
            in_hunk = True
        elif in_hunk:
            if raw.startswith("+") and not raw.startswith("+++"):
                current.added.append(DiffLine("+", raw[1:], new_lineno=new_no))
                if new_no is not None:
                    new_no += 1
            elif raw.startswith("-") and not raw.startswith("---"):
                current.removed.append(DiffLine("-", raw[1:], old_lineno=old_no))
                if old_no is not None:
                    old_no += 1
            elif raw.startswith(" "):
                if new_no is not None:
                    new_no += 1
                if old_no is not None:
                    old_no += 1
            elif raw.startswith("\\"):
                continue
            else:
                in_hunk = False
    return files


def diff_stats(files: list[DiffFile]) -> dict:
    """Summarise a parsed diff: files touched, lines added/removed."""
    return {
        "files_changed": len(files),
        "additions": sum(f.additions for f in files),
        "deletions": sum(f.deletions for f in files),
    }
