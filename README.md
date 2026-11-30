# pr-scout

An AI-assisted pull request reviewer that works offline first.

Feed it a unified diff and it parses the change, runs a set of heuristic
checks, and scores the result from 0–100 with a letter grade. When you want
a narrative review as well, an optional LLM layer adds one — but the
reviewer is fully useful without any API key.

## What it checks

- **Secrets** — AWS keys, GitHub tokens, Slack tokens, private key material,
  hardcoded credential assignments (high severity)
- **Merge conflict markers** left in the diff (high severity)
- **Missing tests** — source files changed with no test file touched
- **Long functions** — Python functions adding more than 50 lines
- **Oversized changes** — diffs adding more than 500 lines, or touching
  more than 10 files
- **Left-over debug statements** — `print()`, `console.log`, `pdb`,
  `breakpoint()`, `debugger`
- **TODO / FIXME / HACK markers** added in the change
- **Long lines** (over 120 chars) and **trailing whitespace**

## Install

Requires Python 3.10 or newer. No third-party dependencies.

```bash
git clone https://github.com/GuillermoBarreto/pr-scout.git
cd pr-scout
pip install -e .
```

## Usage

Review a diff from a file, or pipe one in from git:

```bash
git diff main...HEAD | pr-scout
pr-scout changes.diff
pr-scout changes.diff --format markdown
pr-scout changes.diff --format json
pr-scout changes.diff --fail-on-high   # exit 1 when a high-severity issue exists
```

Try it on the bundled example:

```bash
pr-scout examples/sample.diff
```

### Optional LLM narrative review

Set `PR_SCOUT_LLM=1` and provide an API key through the environment.
The key is read from the environment only — never from a file, and never
logged.

```bash
export PR_SCOUT_LLM=1
export OPENAI_API_KEY="..."
pr-scout changes.diff --llm
```

`PR_SCOUT_MODEL` (default `gpt-4o-mini`) and `PR_SCOUT_BASE_URL`
(default `https://api.openai.com/v1`) can point the layer at any
OpenAI-compatible endpoint.

## Scoring

Every review starts at 100. High-severity findings cost 15 points, medium
7, low 3, info 0. Grades: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, F below 60.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Roadmap

- Fetch a PR diff straight from GitHub (`pr-scout --pr owner/repo#123`)
- Per-language checks (JavaScript/TypeScript function length, Go vet hints)
- Config file (`.pr-scout.toml`) for thresholds and disabled rules
- SARIF output for CI annotations
- Inline review comments posted back to the PR
