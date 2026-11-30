"""pr-scout: an AI-assisted pull request reviewer that works offline first.

Parses a unified diff, runs a set of heuristic checks (secrets, debug
leftovers, TODOs, long lines, missing tests, oversized changes), scores the
change, and optionally asks an LLM for a narrative review when an API key is
provided through the environment.
"""

__version__ = "0.1.0"

from .review import Review, review_diff

__all__ = ["Review", "review_diff", "__version__"]
