# TODO

## Testing the Prompt Evaluation System

### Quick Smoke Tests
- [ ] Run Mode A with 5 test cases: `uv run python ../tests/prompt-evaluation/run_tests.py --mode llm --limit 5 --verbose`
- [ ] Run Mode B with 5 test cases: `uv run python ../tests/prompt-evaluation/run_tests.py --mode pipeline --limit 5 --verbose`
- [ ] Verify both modes produce similar results

### Full Test Run
- [ ] Run all 40 test cases in Mode A: `uv run python ../tests/prompt-evaluation/run_tests.py --mode llm`
- [ ] Run all 40 test cases in Mode B: `uv run python ../tests/prompt-evaluation/run_tests.py --mode pipeline`
- [ ] Review pass rates and identify failing categories

### Iteration Loop Testing
- [ ] Test with 2 iterations: `uv run python ../tests/prompt-evaluation/run_tests.py --max-iterations 2 --limit 10`
- [ ] Verify prompt synthesis generates improved prompts
- [ ] Check diffs are generated in `results/iteration_N/diffs/`
- [ ] Verify stopping conditions work (all pass, no improvement)

### Output Verification
- [ ] Check `results/summary.md` has pass rate progression
- [ ] Check `results/recommendation/` has best prompts
- [ ] Open `results/recommendation/report.html` in browser
- [ ] Review `results/iteration_N/failures.md` for analysis quality

### Integration Testing
- [ ] Apply recommended prompts to actual Tambourine app
- [ ] Test dictation with technical terms (AWS, git, AI)
- [ ] Verify improvements in real usage

## Review Default Prompt Aggressiveness

### Issue
The default Main prompt may be too aggressive in "cleaning" speech, potentially:
- Removing words that aren't actually filler words
- Over-correcting technical terms
- Condensing speech too much despite instructions not to

### To Investigate
1. **Filler word removal** - Is it removing legitimate words like "so", "basically", "like" when they're intentional?
2. **Backtrack corrections** (Advanced prompt) - Is "actually" always a correction, or sometimes emphasis?
3. **LLM hallucination** - When input is unclear, does it invent phrases instead of preserving?

### Location
- Main prompt: `server/processors/llm.py` → `MAIN_PROMPT_DEFAULT`
- Advanced prompt: `server/processors/llm.py` → `ADVANCED_PROMPT_DEFAULT`
- Or customize in Tauri app settings
