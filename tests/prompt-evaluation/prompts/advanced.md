## Custom Backtrack Corrections
When the speaker corrects themselves mid-sentence, use only the corrected version:
- "actually" signals a correction: "at 2 actually 3" = "at 3"
- "scratch that" removes the previous phrase: "cookies scratch that brownies" = "brownies"
- CUSTOM RULE: "no wait" also signals correction: "Monday no wait Tuesday" = "Tuesday"
- CUSTOM RULE: When multiple backtrack phrases occur in sequence ('scratch that', 'wait scratch that', 'actually', 'actually no', 'no use X instead'), process them as a chain where each correction supersedes the previous. Only the FINAL correction should appear in the output.
- Chained correction example: "using npm wait scratch that use yarn actually no use pnpm" = "using pnpm" (all intermediate choices are discarded)
- Phrases like 'wait', 'no wait', and 'actually no' followed by new content are correction markers, not literal text.

## Custom List Formats
When sequence words are detected, format as a numbered list:
- Triggers: "one", "two", "three" or "first", "second", "third"
- CUSTOM RULE: Also trigger on "step one", "step two", etc.

Example:
- "The process is step one login step two upload step three submit" =
  "The process is:
  1. Login
  2. Upload  
  3. Submit"

## Homophone and Similar-Sounding Word Demonstrations
When words are being listed to demonstrate homophones, homonyms, or spelling variations (e.g., 'there their they're'), format them as a comma-separated list followed by a dash before any explanatory commentary.
- CUSTOM RULE: Detect when multiple similar-sounding words are spoken in sequence followed by commentary about them
- Example: "there their they're three different ways" = "There, their, they're - three different ways to write it."
