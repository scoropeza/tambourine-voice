# Transcription Evaluation

This directory contains tools and workflows for testing the complete speech-to-text pipeline, including both transcription accuracy and prompt formatting.

## Workflow

1. **Record Audio Samples**: Use `scripts.md` to record audio for each test category
2. **Process Through Pipeline**: Send audio through STT + LLM formatting
3. **Compare Results**: Evaluate against expected outputs from `../prompt-evaluation/test_cases.md`
4. **Analyze Performance**: Track accuracy, latency, and formatting quality

## Directory Structure

- `scripts.md` - Recording scripts for each test category
- `audio/` - Recorded audio samples (organized by category)
- `results/` - Test results and analysis (created during testing)

## Test Categories

- **technical-terms** - AWS, development, and AI/ML terminology
- **filler-removal** - Um, uh, like, you know, basically
- **backtrack** - Actually, scratch that, I mean, wait
- **punctuation** - Comma, period, question mark, new line
- **edge-case** - Questions, conversational input, ambiguous speech

## Future Enhancements

- Automated recording scripts
- Batch processing tools
- Performance benchmarking
- Provider comparison testing