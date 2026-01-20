# TODO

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

### Test Cases to Try
- Say technical commands verbatim and check output
- Use "actually" in a non-correction context
- Speak with intentional pauses/fillers and see what's removed
- Dictate code-related content with unusual terms

### Potential Fixes
- Add "Unclear Speech" section to Main prompt:
  ```
  ## Unclear Speech
  - If a word or phrase doesn't make sense in context, preserve it as-is rather than guessing
  - Do NOT replace unclear words with unrelated common phrases
  - Technical terms, commands, and tool names should be kept even if they sound unusual
  - When in doubt, output what was said rather than inventing new content
  ```
- Tune filler word list to be less aggressive
- Disable Advanced prompt temporarily to isolate issues
- Add more terms to Dictionary

### Location
- Main prompt: `server/processors/llm.py` → `MAIN_PROMPT_DEFAULT`
- Advanced prompt: `server/processors/llm.py` → `ADVANCED_PROMPT_DEFAULT`
- Or customize in Tauri app settings
