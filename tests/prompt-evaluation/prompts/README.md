# Custom Prompt Loading Example

This directory demonstrates how to use custom prompts with the test runner.

## Usage Examples

### 1. Use prompts from this directory:
```bash
python run_tests.py --prompts-dir example_prompts
```

### 2. Use interactive mode:
```bash
python run_tests.py --interactive
```

### 3. Auto-detect prompts/ directory:
```bash
# Create prompts/ directory with main.md, advanced.md, dictionary.md
mkdir prompts
# Add your custom prompts to prompts/
python run_tests.py  # Will auto-detect and use prompts/
```

## Files

- `main.md` - Custom main prompt
- `advanced.md` - Custom advanced prompt  
- `dictionary.md` - Custom dictionary prompt