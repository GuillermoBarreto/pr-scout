"""Command-line interface for pr-scout.

Usage:
    git diff main...HEAD | python -m pr_scout
    python -m pr_scout changes.diff --format markdown
    python -m pr_scout changes.diff --llm --fail-on-high
"""

from __future__ import annotations

import argparse
import sys

from .llm import llm_enabled, narrative_review
from .review import review_diff

_FORMATS = ("text", "markdown", "json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pr-scout",
        description="Review a unified diff and score the change.",
    )
    parser.add_argument(
        "diff",
        nargs="?",
        help="Path to a unified diff file; reads stdin when omitted.",
    )
    parser.add_argument(
        "--format",
        choices=_FORMATS,
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Also request an LLM narrative review (needs PR_SCOUT_LLM=1 "
        "and OPENAI_API_KEY in the environment).",
    )
    parser.add_argument(
        "--fail-on-high",
        action="store_true",
        help="Exit non-zero when any high-severity finding exists.",
    )
    return parser


def _read_diff(path: str | None) -> str:
    if path is None:
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _render(review, fmt: str) -> str:
    if fmt == "markdown":
        return review.render_markdown()
    if fmt == "json":
        return review.render_json()
    return review.render_text()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = _read_diff(args.diff)
    except OSError as exc:
        print(f"pr-scout: cannot read diff: {exc}", file=sys.stderr)
        return 2
    if not text.strip():
        print("pr-scout: empty diff — nothing to review", file=sys.stderr)
        return 2
    review = review_diff(text)
    print(_render(review, args.format))
    if args.llm:
        if not llm_enabled():
            print(
                "pr-scout: --llm given but PR_SCOUT_LLM is not 1; "
                "skipping the LLM review",
                file=sys.stderr,
            )
        else:
            try:
                narrative = narrative_review(
                    _render(review, "text"),
                    "\n".join(f.message for f in review.findings) or "No findings.",
                )
            except RuntimeError as exc:
                print(f"pr-scout: LLM review failed: {exc}", file=sys.stderr)
                return 2
            if narrative:
                print("\n--- LLM review ---\n")
                print(narrative)
    if args.fail_on_high and review.by_severity("high"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
