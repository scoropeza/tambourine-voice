# Prompt Evaluation Test Bed

Automated testing and optimization for dictation formatting prompts.

## Quick Start

```bash
cd tests/prompt-evaluation

# Run with defaults (5 iterations, LLM mode)
python run_tests.py

# Single iteration, no optimization
python run_tests.py --no-iterate

# Custom settings
python run_tests.py --max-iterations 10 --mode pipeline --provider bedrock
```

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
