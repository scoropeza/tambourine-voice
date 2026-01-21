# TODO

## Immediate Next Steps

### 1. Update Baseline Prompts from Best Iteration
Copy iteration 3 prompts (67.5% pass rate) as new baseline:
```bash
cp tests/prompt-evaluation/results/iteration_3/prompts/*.md tests/prompt-evaluation/prompts/
```

### 2. Review and Fix Conflicting Test Cases
The following test cases have conflicting expectations that cause oscillation:

**Punctuation conflicts:**
- TC039 (File Paths): Expects NO period after `/home/user/documents`
- TC002-TC032: Expect periods on all sentences

**To fix:** Either:
- Update TC039 expected output to include period
- Or add explicit "no period" instruction to TC039 input
- Or create a consistent rule about technical content endings

**Backtrack tests (TC021-TC025):**
- All 5 failing - review if expected outputs are realistic
- Consider if the advanced prompt needs manual improvement

### 3. Run Again with New Baseline
```bash
cd server
uv run python ../tests/prompt-evaluation/run_tests.py --verbose --mode llm
```

---

## Completed Testing Checklist

### Quick Smoke Tests ✅
- [x] Run Mode A with limited test cases
- [x] Run Mode B (pipeline) with limited test cases
- [x] Verify both modes produce similar results

### Full Test Run ✅
- [x] Run all 40 test cases in Mode A
- [x] Review pass rates: 27.5% → 40% → 67.5% (best) → 57.5%
- [x] Identified failing categories: backtrack, punctuation edge cases

### Conflict Resolution ✅
- [x] Implemented conflict detection and merging
- [x] Reduced 27 redundant fixes to 7
- [x] Improved pass rate from 27.5% to 67.5%

---

## Future Improvements

### Test Case Consistency Check
Add pre-run validation that analyzes test cases for conflicting expectations before starting the iteration loop.

### Backtrack (Advanced) Section
- Add more specific backtrack test cases
- Manually improve advanced prompt with better examples
- Consider separate iteration loop for advanced section

### Integration Testing
- [ ] Apply recommended prompts to actual Tambourine app
- [ ] Test dictation with technical terms (AWS, git, AI)
- [ ] Verify improvements in real usage
