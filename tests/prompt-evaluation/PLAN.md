# Prompt Evaluation Test Bed - Implementation Plan

## Problem Statement

Need a systematic way to validate prompt effectiveness, automatically analyze failures, generate optimized prompts through iterative refinement, and track all iterations for user selection.

## Requirements

- Test cases: technical terms (AWS, dev, AI), filler removal, backtrack corrections, punctuation, edge cases
- Two test modes: LLM-only and full pipeline
- Per-failure explanations with micro-recommendations
- Iterative prompt optimization with automatic re-testing
- Stopping conditions: all pass, max iterations, no net improvement
- Track all iterations with diffs (side-by-side terminal + HTML)
- Multi-section prompt support (Main, Advanced, Dictionary)
- Layer 2 (audio) scaffolding for future

---

## Architecture

### End-to-End Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                         INPUTS                                  │
│                                                                 │
│  test_cases.md                 Current Prompts                  │
│  ┌─────────────────────┐       ┌─────────────────────┐          │
│  │ - Section: main     │       │ prompt_main.md      │          │
│  │ - Section: advanced │       │ prompt_advanced.md  │          │
│  │ - Section: dictionary│      │ prompt_dictionary.md│          │
│  └─────────────────────┘       └─────────────────────┘          │
└─────────────────────────────────┬───────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ITERATION LOOP                               │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 1. RUN ALL TESTS                                         │   │
│  │    Combine 3 prompts → send each test input → compare    │   │
│  │    Record: pass/fail, timing, actual output, section     │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │                                    │
│                            ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 2. CHECK STOPPING CONDITIONS                             │   │
│  │    ✓ All tests pass? → STOP (success)                    │   │
│  │    ✓ Max iterations reached? → STOP                      │   │
│  │    ✓ Net improvement ≤ 0? → STOP (no progress)           │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │ (failures exist, continue)         │
│                            ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 3. ANALYZE FAILURES (per section)                        │   │
│  │    Group failures by section (main/advanced/dictionary)  │   │
│  │    For each failure:                                     │   │
│  │      → Why did it fail?                                  │   │
│  │      → What specific change to THIS section fixes it?    │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │                                    │
│                            ▼                                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 4. SYNTHESIZE NEW PROMPTS (per section)                  │   │
│  │    For each section with failures:                       │   │
│  │      Current prompt + micro-fixes → new prompt           │   │
│  │    Generate:                                             │   │
│  │      → prompt_main.md (if main failures)                 │   │
│  │      → prompt_advanced.md (if advanced failures)         │   │
│  │      → prompt_dictionary.md (if dictionary failures)     │   │
│  │      → Diffs (side-by-side + HTML + summary)             │   │
│  └─────────────────────────┬────────────────────────────────┘   │
│                            │                                    │
│                            └──────────► Loop back to Step 1     │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         OUTPUTS                                 │
│                                                                 │
│  results/                                                       │
│  ├── summary.md                # Overall results + best version │
│  │                                                              │
│  ├── iteration_1/                                               │
│  │   ├── prompts/                                               │
│  │   │   ├── main.md                                            │
│  │   │   ├── advanced.md                                        │
│  │   │   └── dictionary.md                                      │
│  │   ├── results.md            # Pass/fail per test + timing    │
│  │   ├── failures.md           # Explanations grouped by section│
│  │   ├── diffs/                                                 │
│  │   │   ├── main.html         # Side-by-side colored diff      │
│  │   │   ├── advanced.html                                      │
│  │   │   ├── dictionary.html                                    │
│  │   │   └── summary.md        # Bullet list of all changes     │
│  │   └── score.json            # Net improvement score          │
│  │                                                              │
│  ├── iteration_2/                                               │
│  │   └── ...                                                    │
│  │                                                              │
│  └── recommendation/                                            │
│      ├── best_main.md          # Best performing main prompt    │
│      ├── best_advanced.md      # Best performing advanced       │
│      ├── best_dictionary.md    # Best performing dictionary     │
│      ├── rationale.md          # Why these versions are best    │
│      └── report.html           # Full HTML report               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Net Improvement Score

**Formula:**
```
Score = (tests that went fail→pass) - (tests that went pass→fail)
```

**Rationale:**
- Failure count alone is misleading (could fix 2, break 2, same count)
- Pass rate % has the same issue
- Net improvement catches stagnation, regression, and diminishing returns

**Example:**
```
Iteration 1: 7 pass, 3 fail (baseline)
Iteration 2: 9 pass, 1 fail
  - 2 tests: fail→pass (+2)
  - 0 tests: pass→fail (0)
  - Score: +2 ✓ continue
  
Iteration 3: 9 pass, 1 fail  
  - 0 tests: fail→pass (0)
  - 0 tests: pass→fail (0)
  - Score: 0 → STOP (no improvement)
```

### CLI Usage

```bash
# Basic run (5 iterations max, LLM-only mode)
python run_tests.py

# Custom iterations
python run_tests.py --max-iterations 10

# Full pipeline mode (uses server code)
python run_tests.py --mode pipeline

# Specify provider
python run_tests.py --provider bedrock

# Single iteration (no auto-optimization)
python run_tests.py --no-iterate
```

---

## Task Breakdown

### Task 1: Create design documentation
- Create `tests/prompt-evaluation/DESIGN.md` covering:
  - Architecture overview (the iteration loop diagram)
  - Net improvement score: formula, rationale, examples
  - Stopping conditions explained
  - CLI parameters and customization options
  - Output structure and file formats
  - How to add new test cases
- **Demo:** Review design doc, confirm understanding of system

### Task 2: Create test directory structure and test cases
- Create folder structure:
  ```
  tests/
  ├── prompt-evaluation/
  │   ├── DESIGN.md
  │   ├── README.md (usage instructions)
  │   ├── test_cases.md
  │   └── results/ (gitignored)
  └── transcription-evaluation/
      ├── README.md
      ├── scripts.md
      └── audio/ (gitignored)
  ```
- Create `test_cases.md` with 5-10 cases per category:
  - Technical terms (AWS: Lambda, S3, Bedrock, EC2, IAM; Dev: git, Docker, npm, kubectl; AI: LLM, RAG, embeddings, fine-tuning, inference)
  - Filler word removal
  - Backtrack corrections
  - Punctuation conversion
  - Edge cases
- Create `scripts.md` with recording scripts for Layer 2
- **Demo:** Review test cases, verify coverage across categories

### Task 3: Implement core test runner (Mode A - LLM only)
- Create `run_tests.py` with:
  - CLI args: `--mode llm|pipeline`, `--max-iterations N`, `--provider`
  - Parse test cases from markdown
  - Run single iteration: execute tests, collect pass/fail/timing
  - Output results to terminal + save to `results/iteration_N/`
- **Demo:** Run `python run_tests.py --mode llm`, see single iteration results

### Task 4: Add failure analysis
- After test run, for each failure:
  - Call LLM with: input, expected, actual, current prompt section
  - Get: explanation of why it failed + specific fix recommendation
  - Save to `results/iteration_N/failures.md`
- **Demo:** Run tests with failures, review failure explanations

### Task 5: Add prompt synthesis and iteration loop
- After failure analysis:
  - Collect all micro-recommendations
  - Call LLM to generate new optimized prompt (per section)
  - Save new prompts to `results/iteration_N+1/prompts/`
- Implement iteration loop with stopping conditions:
  - All tests pass
  - Max iterations reached
  - Net improvement score ≤ 0
- Track per-iteration: prompts, results, failures, score
- **Demo:** Run `python run_tests.py --max-iterations 3`, see multiple iterations

### Task 6: Add diff generation
- Generate side-by-side diff with color highlighting:
  - Terminal output using `rich` library
  - HTML file for detailed view
- Generate "Changes Summary" bullet list
- Save to `results/iteration_N/diffs/`
- **Demo:** Review diff outputs after iteration

### Task 7: Add summary and recommendation output
- After loop completes, generate:
  - `results/summary.md`: iterations, pass rate progression, scores, best version
  - `results/recommendation/`: best prompts per section + rationale
  - `results/recommendation/report.html`: full HTML report with charts, diffs, prompts
- **Demo:** Run full test cycle, review summary and pick best prompt

### Task 8: Add Mode B (full pipeline)
- Import server modules (`processors.llm`, `services.providers`)
- Use configured provider from settings
- Run tests through actual server code paths
- **Demo:** Run `python run_tests.py --mode pipeline`, compare to Mode A results

---

## Test Case Format

Each test case in `test_cases.md`:

```markdown
## TC001: AWS Service Name
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "deploy the lambda function to aye double you ess"
- **Expected**: "Deploy the Lambda function to AWS."
```

## Dependencies

- `rich` - Terminal colors and formatting
- `jinja2` - HTML report generation (or inline templates)
- Server modules for Mode B

---

## Future: Layer 2 (Transcription Evaluation)

Structure ready in `tests/transcription-evaluation/`:
- `scripts.md` - What to say when recording
- `audio/` - Recorded samples (gitignored)
- `expected_transcripts.md` - Ground truth

Implementation deferred until Layer 1 is complete.
