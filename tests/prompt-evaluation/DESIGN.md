# Prompt Evaluation Test Bed - Design Document

## Overview

This test bed validates the effectiveness of dictation formatting prompts through automated testing, failure analysis, and iterative optimization.

## Architecture

### Three-Section Prompt System

The dictation formatter uses three prompt sections:

| Section | Purpose | Toggleable |
|---------|---------|------------|
| **Main** | Core formatting: filler removal, punctuation, capitalization | No (always on) |
| **Advanced** | Backtrack corrections ("actually", "scratch that"), list formatting | Yes |
| **Dictionary** | Personal terms, technical vocabulary, proper nouns | Yes |

### Test Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `llm` | Direct LLM API call with prompt | Isolate prompt effectiveness |
| `pipeline` | Uses server's actual code paths | Test real integration |

---

## Iteration Loop

```
┌─────────────────────────────────────────────────────────────┐
│ 1. RUN TESTS with current prompts                           │
│    → Record: pass/fail, timing, actual output, section      │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ 2. CHECK STOPPING CONDITIONS                                │
│    - All tests pass? → STOP (success)                       │
│    - Max iterations? → STOP                                 │
│    - Net improvement ≤ 0? → STOP (no progress)              │
└─────────────────────────┬───────────────────────────────────┘
                          │ (failures exist)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ 3. ANALYZE FAILURES                                         │
│    Group by fix_section → explain each → recommend fix      │
│    Note: fix_section may differ from test's section         │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ 4. RESOLVE CONFLICTS (per section)                          │
│    Detect contradictory rules → merge or discard            │
│    Prevents oscillation from conflicting fixes              │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│ 5. SYNTHESIZE NEW PROMPTS                                   │
│    Per section: current + resolved fixes → optimized prompt │
│    Generate diffs (terminal + HTML)                         │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          └──────► Loop back to Step 1
```

---

## Net Improvement Score

### Formula

```
Score = (newly passing tests) - (newly failing tests)
```

### Why This Metric?

**Problem with failure count:**
- Iteration 1: 8 pass, 2 fail
- Iteration 2: 8 pass, 2 fail (different tests)
- Same count, but actually regressed on some tests

**Problem with pass rate %:**
- Same issue - 80% both times hides churn

**Net improvement catches:**
- **Stagnation**: Same tests keep failing (score = 0)
- **Regression**: Fixing some, breaking others (score ≤ 0)
- **Diminishing returns**: No new fixes possible

### Examples

```
Iteration 1 → 2:
  Test A: fail → pass  (+1)
  Test B: fail → pass  (+1)
  Test C: pass → pass  (0)
  Score: +2 ✓ continue

Iteration 2 → 3:
  Test D: fail → pass  (+1)
  Test E: pass → fail  (-1)
  Score: 0 → STOP
```

---

## Stopping Conditions

| Condition | Trigger | Reason |
|-----------|---------|--------|
| Success | All tests pass | Goal achieved |
| Max iterations | `--max-iterations` reached | Prevent infinite loops |
| No improvement | Net score ≤ 0 | Further iterations won't help |

---

## CLI Parameters

```bash
python run_tests.py [OPTIONS]
```

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--mode` | `llm` | Test mode: `llm` or `pipeline` |
| `--max-iterations` | `5` | Maximum optimization iterations |
| `--provider` | (from settings) | LLM provider to use |
| `--no-iterate` | false | Run single iteration only |
| `--output-dir` | `results/` | Output directory |
| `--skip-analysis` | false | Skip failure analysis (faster testing) |
| `--limit` | none | Limit number of test cases to run |

---

## Output Structure

```
results/
├── summary.md                    # Overall results
│
├── iteration_1/
│   ├── prompts/
│   │   ├── main.md               # Main prompt used
│   │   ├── advanced.md           # Advanced prompt used
│   │   └── dictionary.md         # Dictionary used
│   ├── results.md                # Pass/fail + timing per test
│   ├── failures.md               # Failure explanations by section
│   ├── diffs/
│   │   ├── main.html             # Side-by-side colored diff
│   │   ├── advanced.html
│   │   ├── dictionary.html
│   │   └── summary.md            # Bullet list of changes
│   └── score.json                # { "score": 2, "passed": [...], "failed": [...] }
│
├── iteration_N/
│   └── ...
│
└── recommendation/
    ├── best_main.md              # Best main prompt
    ├── best_advanced.md          # Best advanced prompt
    ├── best_dictionary.md        # Best dictionary
    ├── rationale.md              # Why these are best
    └── report.html               # Full HTML report
```

### summary.md Format

```markdown
# Test Run Summary

**Date:** 2026-01-20 15:00:00
**Mode:** llm
**Provider:** bedrock
**Total Iterations:** 3
**Final Result:** Stopped (no improvement)

## Pass Rate Progression

| Iteration | Passed | Failed | Rate | Net Score |
|-----------|--------|--------|------|-----------|
| 1         | 35     | 15     | 70%  | -         |
| 2         | 42     | 8      | 84%  | +7        |
| 3         | 42     | 8      | 84%  | 0         |

## Best Version

**Iteration 2** achieved highest pass rate (84%) with positive improvement.

See `recommendation/` for optimized prompts.
```

### report.html Contents

- Summary statistics
- Pass rate progression chart
- Best prompts (syntax highlighted)
- All iteration diffs inline
- Failure analysis highlights
- Rationale for recommendations

---

## Test Case Format

### In test_cases.md

```markdown
## TC001: AWS Lambda Reference
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "deploy the lambda function"
- **Expected**: "Deploy the Lambda function."
- **Notes**: Tests capitalization of AWS service names

## TC002: Filler Word Removal
- **Section**: main
- **Category**: filler-removal
- **Input**: "um so basically I was like thinking"
- **Expected**: "So basically, I was thinking."
```

### Parsed Structure

```python
@dataclass
class TestCase:
    id: str              # "TC001"
    name: str            # "AWS Lambda Reference"
    section: str         # "dictionary" | "main" | "advanced"
    category: str        # "technical-terms" | "filler-removal" | etc.
    input: str           # Raw transcription
    expected: str        # Expected output
    notes: str | None    # Optional notes
```

---

## Adding New Test Cases

1. Open `test_cases.md`
2. Add new case following the format:
   ```markdown
   ## TC0XX: Descriptive Name
   - **Section**: main | advanced | dictionary
   - **Category**: technical-terms | filler-removal | backtrack | punctuation | edge-case
   - **Input**: "raw transcription text"
   - **Expected**: "Expected formatted output."
   - **Notes**: Optional explanation
   ```
3. Use sequential TC numbers
4. Run tests to validate

---

## Failure Analysis Prompt

When a test fails, the system calls Claude Opus 4.5 to analyze the failure and returns structured JSON:

```json
{
  "reason": "The dictionary lacks an entry for 'EC2'. The phonetic input 'easy two' was interpreted literally.",
  "fix_section": "dictionary",
  "fix_type": "add_entry",
  "fix_description": "Add phonetic mapping for EC2 to the dictionary entries",
  "fix_content": "easy two = EC2"
}
```

### Fix Section Routing

The `fix_section` field indicates where the fix should be applied, which may differ from the test case's assigned section. For example:
- Test case section: `dictionary` (testing technical terms)
- Actual issue: Model generates code instead of formatting
- Fix section: `main` (instruction-following rules)

This allows the analyzer to route fixes to the correct prompt section regardless of test categorization.

### Fix Types

| Type | Description |
|------|-------------|
| `add_entry` | Add new entry to dictionary |
| `modify_rule` | Change existing rule in main/advanced |
| `add_rule` | Add new rule to main/advanced |

---

## Conflict Resolution

Before synthesis, the system detects and resolves conflicting fixes to prevent oscillation.

### Why Conflict Resolution?

Without it, contradictory fixes cause test oscillation:
- Fix A: "Always add terminal punctuation"
- Fix B: "Don't add punctuation unless dictated"
- Result: Both rules added → LLM confused → fixes break other tests

### Resolution Process

```json
// Input: Multiple fixes for same section
{
  "fixes": [
    "Always add terminal punctuation to sentences",
    "Don't add punctuation unless explicitly dictated",
    "Add period at end of statements"
  ]
}

// Output: Resolved, non-conflicting fixes
{
  "has_conflicts": true,
  "analysis": "Fixes 1, 2, and 3 conflict on punctuation handling",
  "resolved_fixes": [
    {
      "fix_description": "Merged punctuation rule",
      "fix_content": "Add terminal punctuation to complete sentences unless the content is a version number, code snippet, or partial phrase.",
      "source_fixes": [1, 2, 3]
    }
  ],
  "discarded": [
    {"fix_number": 2, "reason": "Too restrictive, conflicts with majority of test expectations"}
  ]
}
```

### Resolution Guidelines

1. **Merge conflicting rules** into more nuanced versions that handle both cases
2. **Prefer specific over general** (e.g., "add period except for X" over "always add period")
3. **Majority wins** - if 8 fixes agree and 1 conflicts, discard the outlier
4. **Keep non-conflicting fixes** as-is

---

## Prompt Synthesis Prompt

After collecting all failure analyses:

```
You are optimizing a dictation formatting prompt.

**Section:** dictionary
**Current prompt:**
[current dictionary prompt]

**Failures and recommended fixes:**
1. TC001: Lambda not capitalized → Add "Lambda" to dictionary
2. TC015: S3 spelled out → Add "S three = S3" mapping
3. TC022: Bedrock lowercase → Add "Bedrock" to dictionary

Generate an improved version of this prompt section that:
1. Incorporates all the recommended fixes
2. Maintains the existing structure and rules
3. Does not remove any existing functionality

Output only the new prompt section, no explanations.
```

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `rich` | Terminal colors, tables, progress bars |
| `jinja2` | HTML report templating |
| `pydantic` | Test case parsing and validation |

Server modules (Mode B only):
- `processors.llm`
- `services.providers`
- `config.settings`
