# Prompt Evaluation Test Bed

Automated testing and optimization for dictation formatting prompts.

## Quick Start

```bash
cd server  # Run from server directory

# Run with defaults (5 iterations, LLM mode)
uv run python ../tests/prompt-evaluation/run_tests.py

# Limit test cases for quick iteration
uv run python ../tests/prompt-evaluation/run_tests.py --limit 10 --verbose

# Test full pipeline (uses server's configured LLM)
uv run python ../tests/prompt-evaluation/run_tests.py --mode pipeline --limit 5
```

## Custom Starting Prompts

Instead of using the hardcoded defaults, you can provide your own prompts:

```bash
# Interactive mode - paste prompts when prompted (blank line to finish each)
uv run python ../tests/prompt-evaluation/run_tests.py --interactive

# Load from a directory containing main.md, advanced.md, dictionary.md
uv run python ../tests/prompt-evaluation/run_tests.py --prompts-dir ./my-prompts/

# Auto-detect: if tests/prompt-evaluation/prompts/ exists, it's used automatically
mkdir -p ../tests/prompt-evaluation/prompts
# Add main.md, advanced.md, dictionary.md files
uv run python ../tests/prompt-evaluation/run_tests.py
```

Priority order: `--interactive` > `--prompts-dir` > auto-detect `prompts/` > defaults

## What It Does

1. Runs test cases against the current prompts
2. Analyzes failures and explains why each failed
3. Generates optimized prompts based on failures
4. Re-runs tests with new prompts
5. Repeats until: all pass, max iterations, or no improvement
6. Outputs best prompts with diffs and recommendations

## Files

| File | Description |
|------|-------------|
| `DESIGN.md` | Architecture, metrics, and detailed documentation |
| `PLAN.md` | Implementation plan and task breakdown |
| `test_cases.md` | All test cases (input/expected pairs) |
| `run_tests.py` | Test runner script |
| `results/` | Output directory (gitignored) |

## Test Case Categories

- **Technical terms**: AWS, dev tools, AI terminology
- **Filler removal**: um, uh, like, you know
- **Backtrack corrections**: actually, scratch that, I mean
- **Punctuation**: comma, period, new line
- **Edge cases**: questions, conversational input

## Output

After running, check `results/`:

```
results/
├── summary.md              # Overall results
├── iteration_N/            # Per-iteration data
│   ├── prompts/            # Prompts used
│   ├── results.md          # Pass/fail per test
│   ├── failures.md         # Why tests failed
│   └── diffs/              # Changes from previous
└── recommendation/
    ├── best_*.md           # Best prompts per section
    └── report.html         # Full HTML report
```

## Adding Test Cases

Edit `test_cases.md`:

```markdown
## TC0XX: Test Name
- **Section**: main | advanced | dictionary
- **Category**: technical-terms | filler-removal | backtrack | punctuation | edge-case
- **Input**: "raw transcription"
- **Expected**: "Expected output."
```

See `DESIGN.md` for full documentation.
