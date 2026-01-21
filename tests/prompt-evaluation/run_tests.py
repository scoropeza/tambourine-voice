#!/usr/bin/env python3
"""Core test runner for prompt evaluation test bed (Mode A - LLM only, Mode B - pipeline)."""

import argparse
import difflib
import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List

import boto3
from rich.console import Console
from rich.table import Table

# Import prompt functions from server
import sys
sys.path.append(str(Path(__file__).parent.parent.parent / "server"))
from processors.llm import combine_prompt_sections, MAIN_PROMPT_DEFAULT, ADVANCED_PROMPT_DEFAULT, DICTIONARY_PROMPT_DEFAULT

# Try to import server modules for pipeline mode
try:
    from config.settings import Settings
    from services.providers import create_llm_service, LLMProviderId
    PIPELINE_MODE_AVAILABLE = True
except ImportError as e:
    PIPELINE_MODE_AVAILABLE = False
    PIPELINE_IMPORT_ERROR = str(e)

console = Console()

@dataclass
class TestCase:
    id: str
    name: str
    section: str
    category: str
    input: str
    expected: str
    notes: str | None = None

@dataclass
class TestResult:
    test_case: TestCase
    actual_output: str
    passed: bool
    response_time: float
    analysis: dict | None = None  # {"reason": ..., "fix": ..., "fix_type": ...}

def parse_test_cases(file_path: Path) -> List[TestCase]:
    """Parse test cases from markdown file."""
    content = file_path.read_text()
    test_cases = []
    
    # Find all test case sections
    pattern = r'## (TC\d+): (.+?)\n(.*?)(?=\n## |$)'
    matches = re.findall(pattern, content, re.DOTALL)
    
    for match in matches:
        tc_id, name, body = match
        
        # Extract fields from body
        section_match = re.search(r'- \*\*Section\*\*: (.+)', body)
        category_match = re.search(r'- \*\*Category\*\*: (.+)', body)
        input_match = re.search(r'- \*\*Input\*\*: "(.+?)"', body)
        expected_match = re.search(r'- \*\*Expected\*\*: "(.+?)"', body)
        notes_match = re.search(r'- \*\*Notes\*\*: (.+)', body)
        
        if all([section_match, category_match, input_match, expected_match]):
            test_cases.append(TestCase(
                id=tc_id,
                name=name,
                section=section_match.group(1),
                category=category_match.group(1),
                input=input_match.group(1),
                expected=expected_match.group(1),
                notes=notes_match.group(1) if notes_match else None
            ))
    
    return test_cases

def run_test_pipeline(test_case: TestCase, combined_prompt: str) -> tuple[str, float]:
    """Run test using server's configured LLM provider via Bedrock."""
    if not PIPELINE_MODE_AVAILABLE:
        raise RuntimeError(f"Pipeline mode not available: {PIPELINE_IMPORT_ERROR}")
    
    # Load settings from server config
    settings = Settings()
    
    # Get the Bedrock model from settings (same as server uses)
    model_id = settings.bedrock_model or "us.amazon.nova-2-lite-v1:0"
    region = settings.aws_region or "us-west-2"
    
    # Use Bedrock directly with server's configured model
    client = boto3.client("bedrock-runtime", region_name=region)
    
    start_time = time.time()
    
    response = client.converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [{"text": test_case.input}]}],
        system=[{"text": combined_prompt}],
        inferenceConfig={"maxTokens": 1000, "temperature": 0.0}
    )
    
    response_time = time.time() - start_time
    
    output_content = response["output"]["message"]["content"]
    text_parts = [block["text"] for block in output_content if "text" in block]
    output = text_parts[-1] if text_parts else ""
    
    return output.strip(), response_time


def call_nova_lite(prompt: str, user_input: str, region: str = "us-west-2") -> tuple[str, float]:
    """Call Nova Lite 2 via Bedrock - the system under test."""
    client = boto3.client("bedrock-runtime", region_name=region)
    
    start_time = time.time()
    
    response = client.converse(
        modelId="us.amazon.nova-2-lite-v1:0",
        messages=[
            {
                "role": "user",
                "content": [{"text": user_input}]
            }
        ],
        system=[{"text": prompt}],
        inferenceConfig={
            "maxTokens": 1000,
            "temperature": 0.0
        }
    )
    
    response_time = time.time() - start_time
    
    # Extract text from response
    output_content = response["output"]["message"]["content"]
    text_parts = [block["text"] for block in output_content if "text" in block]
    output = text_parts[-1] if text_parts else ""
    
    return output.strip(), response_time


def call_claude_opus(prompt: str, user_input: str, region: str = "us-west-2") -> tuple[str, float]:
    """Call Claude Opus 4.5 via Bedrock with extended thinking - for analysis."""
    client = boto3.client("bedrock-runtime", region_name=region)
    
    start_time = time.time()
    
    response = client.converse(
        modelId="us.anthropic.claude-opus-4-5-20251101-v1:0",
        messages=[
            {
                "role": "user",
                "content": [{"text": user_input}]
            }
        ],
        system=[{"text": prompt}],
        inferenceConfig={
            "maxTokens": 16000  # Must be > budget_tokens
        },
        additionalModelRequestFields={
            "thinking": {
                "type": "enabled",
                "budget_tokens": 5000
            }
        }
    )
    
    response_time = time.time() - start_time
    
    # Extract text from response, skipping thinking/reasoning blocks
    # Response format varies:
    # - With thinking: [{"reasoningContent": {...}}, {"text": "..."}]
    # - Without: [{"text": "..."}]
    output_content = response["output"]["message"]["content"]
    
    # Find text blocks (they have "text" key but no "reasoningContent")
    text_parts = [block["text"] for block in output_content if "text" in block and "reasoningContent" not in block]
    output = text_parts[-1] if text_parts else ""
    
    return output.strip(), response_time

def analyze_failure(test_case: TestCase, actual_output: str, region: str) -> dict:
    """Analyze why a test failed using Claude Opus. Returns structured JSON."""
    analysis_prompt = f"""A dictation formatting test failed.

**Test ID:** {test_case.id}
**Test Section:** {test_case.section}
**Category:** {test_case.category}

**Input:** "{test_case.input}"
**Expected:** "{test_case.expected}"
**Actual:** "{actual_output}"

**Available prompt sections:**
- main: Core formatting rules (filler removal, punctuation, capitalization, instruction-following)
- advanced: Backtrack corrections ("scratch that", "actually"), list formatting
- dictionary: Technical terms, proper nouns, phonetic mappings

Analyze why this test failed. IMPORTANT: The fix may belong in a DIFFERENT section than the test's assigned section. For example, if the model generates unwanted code/explanations, that's a "main" instruction issue, not a dictionary issue.

Respond with ONLY valid JSON in this exact format:
{{
  "reason": "Brief explanation of why the test failed",
  "fix_section": "main|advanced|dictionary (which section should be fixed - may differ from test section)",
  "fix_type": "add_entry|modify_rule|add_rule",
  "fix_description": "Human-readable description of what to change",
  "fix_content": "The exact text to add or modify"
}}"""
    
    try:
        response, _ = call_claude_opus("You are an expert at analyzing dictation formatting failures. Respond only with valid JSON.", analysis_prompt, region)
        # Parse JSON from response
        json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            # Normalize fix_section field (handle old "section" key for compatibility)
            if "fix_section" not in result and "section" in result:
                result["fix_section"] = result["section"]
            elif "fix_section" not in result:
                result["fix_section"] = test_case.section
            return result
        return {"reason": response, "fix_section": test_case.section, "fix_type": "unknown", "fix_description": "", "fix_content": ""}
    except Exception as e:
        return {"reason": f"Analysis failed: {e}", "fix_section": test_case.section, "fix_type": "error", "fix_description": "", "fix_content": ""}

def run_failure_analysis(results: List[TestResult], region: str, skip_analysis: bool = False) -> List[TestResult]:
    """Run failure analysis on failed tests."""
    if skip_analysis:
        return results
    
    failures = [r for r in results if not r.passed]
    if not failures:
        return results
    
    console.print(f"\n[yellow]Analyzing {len(failures)} failures...[/yellow]")
    
    for i, result in enumerate(failures, 1):
        console.print(f"Analyzing {result.test_case.id} ({i}/{len(failures)})")
        analysis = analyze_failure(result.test_case, result.actual_output, region)
        result.analysis = analysis
    
    return results


def normalize_text(text: str) -> str:
    """Normalize text for comparison (case-insensitive, whitespace-normalized)."""
    return ' '.join(text.lower().split())

def run_test(test_case: TestCase, combined_prompt: str, region: str, mode: str = "llm") -> TestResult:
    """Run a single test case."""
    try:
        if mode == "pipeline":
            actual_output, response_time = run_test_pipeline(test_case, combined_prompt)
        else:  # mode == "llm"
            actual_output, response_time = call_nova_lite(combined_prompt, test_case.input, region)
        
        # Compare normalized versions
        expected_norm = normalize_text(test_case.expected)
        actual_norm = normalize_text(actual_output)
        passed = expected_norm == actual_norm
        
        return TestResult(
            test_case=test_case,
            actual_output=actual_output,
            passed=passed,
            response_time=response_time
        )
    except Exception as e:
        console.print(f"[red]Error running {test_case.id}: {e}[/red]")
        return TestResult(
            test_case=test_case,
            actual_output=f"ERROR: {e}",
            passed=False,
            response_time=0.0
        )

def save_results(results: List[TestResult], output_dir: Path, iteration: int, prompts: dict = None):
    """Save test results to files."""
    iter_dir = output_dir / f"iteration_{iteration}"
    iter_dir.mkdir(parents=True, exist_ok=True)
    
    # Save prompts
    prompts_dir = iter_dir / "prompts"
    prompts_dir.mkdir(exist_ok=True)
    
    if prompts:
        (prompts_dir / "main.md").write_text(prompts.get("main", MAIN_PROMPT_DEFAULT))
        (prompts_dir / "advanced.md").write_text(prompts.get("advanced", ADVANCED_PROMPT_DEFAULT))
        (prompts_dir / "dictionary.md").write_text(prompts.get("dictionary", DICTIONARY_PROMPT_DEFAULT))
    else:
        (prompts_dir / "main.md").write_text(MAIN_PROMPT_DEFAULT)
        (prompts_dir / "advanced.md").write_text(ADVANCED_PROMPT_DEFAULT)
        (prompts_dir / "dictionary.md").write_text(DICTIONARY_PROMPT_DEFAULT)
    
    # Save results.md
    results_md = ["# Test Results\n"]
    results_md.append(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    results_md.append("| Test ID | Name | Section | Category | Status | Time (s) |")
    results_md.append("|---------|------|---------|----------|--------|----------|")
    
    for result in results:
        status = "✅ PASS" if result.passed else "❌ FAIL"
        results_md.append(f"| {result.test_case.id} | {result.test_case.name} | {result.test_case.section} | {result.test_case.category} | {status} | {result.response_time:.2f} |")
    
    # Add failures section
    failures = [r for r in results if not r.passed]
    if failures:
        results_md.append("\n## Failures\n")
        for result in failures:
            results_md.append(f"### {result.test_case.id}: {result.test_case.name}")
            results_md.append(f"**Input:** {result.test_case.input}")
            results_md.append(f"**Expected:** {result.test_case.expected}")
            results_md.append(f"**Actual:** {result.actual_output}")
            results_md.append("")
    
    (iter_dir / "results.md").write_text("\n".join(results_md))
    
    # Save failures.md with analysis
    if failures:
        failures_md = ["# Failure Analysis\n"]
        for result in failures:
            failures_md.append(f"## {result.test_case.id}: {result.test_case.name}")
            failures_md.append(f"**Section:** {result.test_case.section}")
            failures_md.append(f"**Input:** {result.test_case.input}")
            failures_md.append(f"**Expected:** {result.test_case.expected}")
            failures_md.append(f"**Actual:** {result.actual_output}")
            failures_md.append("")
            
            if result.analysis:
                failures_md.append(f"**Reason:** {result.analysis.get('reason', 'N/A')}")
                failures_md.append(f"**Section to fix:** {result.analysis.get('section', 'N/A')}")
                failures_md.append(f"**Fix type:** {result.analysis.get('fix_type', 'N/A')}")
                failures_md.append(f"**Fix description:** {result.analysis.get('fix_description', 'N/A')}")
                failures_md.append(f"**Fix content:** `{result.analysis.get('fix_content', 'N/A')}`")
                failures_md.append("")
        
        (iter_dir / "failures.md").write_text("\n".join(failures_md))

def resolve_conflicts(analyses: list, section: str, region: str) -> list:
    """Resolve conflicting fixes before synthesis using Claude Opus."""
    if len(analyses) <= 1:
        return analyses  # No conflicts possible with 0-1 fixes
    
    fixes_text = "\n".join([
        f"{i+1}. [{analysis.get('fix_type', 'unknown')}] {analysis.get('fix_description', 'N/A')}: {analysis.get('fix_content', 'N/A')}"
        for i, analysis in enumerate(analyses)
    ])
    
    resolution_prompt = f"""You are analyzing proposed fixes for a dictation formatting prompt to identify and resolve conflicts.

**Section:** {section}

**Proposed fixes:**
{fixes_text}

Analyze these fixes for conflicts. Conflicts include:
- Contradictory rules (e.g., "always add X" vs "never add X")
- Overlapping scope with different behaviors
- Rules that would cause oscillation (fixing one test breaks another)

Respond with ONLY valid JSON:
{{
  "has_conflicts": true/false,
  "analysis": "Brief explanation of conflicts found (or 'No conflicts' if none)",
  "resolved_fixes": [
    {{
      "fix_description": "Merged/reconciled description",
      "fix_content": "The actual rule text to add",
      "source_fixes": [1, 2, 3]  // Which original fixes this combines
    }}
  ],
  "discarded": [
    {{
      "fix_number": 2,
      "reason": "Why this fix was discarded"
    }}
  ]
}}

Guidelines:
- If fixes conflict, merge them into a more nuanced rule that handles both cases
- Prefer specific rules over general ones (e.g., "add period except for version numbers" over "always add period")
- If majority of fixes agree, discard the outlier
- Keep all non-conflicting fixes as-is"""

    try:
        response, _ = call_claude_opus(
            "You are an expert at analyzing rule conflicts and creating reconciled, non-contradictory rule sets. Respond only with valid JSON.",
            resolution_prompt,
            region
        )
        
        # Parse JSON from response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            
            if result.get("has_conflicts"):
                console.print(f"[yellow]  Conflicts detected in {section}: {result.get('analysis', 'N/A')}[/yellow]")
                if result.get("discarded"):
                    for d in result["discarded"]:
                        console.print(f"[dim]    Discarded fix {d.get('fix_number')}: {d.get('reason')}[/dim]")
            
            # Convert resolved fixes back to analysis format
            resolved = []
            for fix in result.get("resolved_fixes", []):
                resolved.append({
                    "fix_description": fix.get("fix_description", ""),
                    "fix_content": fix.get("fix_content", ""),
                    "fix_type": "merged" if len(fix.get("source_fixes", [])) > 1 else "add_rule"
                })
            return resolved if resolved else analyses
        
        return analyses  # Fallback to original if parsing fails
    except Exception as e:
        console.print(f"[red]Error resolving conflicts for {section}: {e}[/red]")
        return analyses  # Fallback to original on error


def synthesize_prompts(results: List[TestResult], current_prompts: dict, region: str) -> dict:
    """Synthesize new prompts based on failure analyses."""
    failures = [r for r in results if not r.passed and r.analysis]
    if not failures:
        return {}
    
    # Group failures by fix_section (where the fix should go, not test's section)
    sections = {}
    for result in failures:
        fix_section = result.analysis.get("fix_section", "main")
        if fix_section not in sections:
            sections[fix_section] = []
        sections[fix_section].append(result.analysis)
    
    new_prompts = {}
    
    for section, analyses in sections.items():
        current_prompt = current_prompts.get(section, "")
        
        # Resolve conflicts before synthesis
        if len(analyses) > 1:
            console.print(f"[dim]  Checking {len(analyses)} fixes for {section} section for conflicts...[/dim]")
            analyses = resolve_conflicts(analyses, section, region)
            console.print(f"[dim]  Resolved to {len(analyses)} fixes[/dim]")
        
        # Build synthesis prompt
        fixes_text = "\n".join([
            f"{i+1}. {analysis.get('fix_description', 'N/A')}: {analysis.get('fix_content', 'N/A')}"
            for i, analysis in enumerate(analyses)
        ])
        
        # Count lines in original for validation hint
        original_line_count = len(current_prompt.splitlines())
        
        synthesis_prompt = f"""You are updating a dictation formatting prompt with specific fixes.

**Section:** {section}

**Current prompt ({original_line_count} lines - your output should be similar length or longer):**
```
{current_prompt}
```

**Fixes to apply:**
{fixes_text}

CRITICAL INSTRUCTIONS:
1. Copy the ENTIRE original prompt above EXACTLY as-is first
2. Then ADD or MODIFY only the specific lines mentioned in the fixes
3. DO NOT rewrite, rephrase, condense, or summarize ANY existing content
4. DO NOT remove any lines unless a fix explicitly says to remove something
5. Your output should have AT LEAST {original_line_count} lines (same as original)
6. For dictionary sections: ADD new entries, don't replace the existing list

If a fix says to add a rule, append it to the appropriate section.
If a fix says to modify a rule, change only that specific rule.

Output ONLY the complete updated prompt. No explanations, no markdown code blocks."""
        
        try:
            new_prompt, _ = call_claude_opus(
                "You are a precise text editor. Your job is to make minimal, targeted changes to prompts. Never condense or summarize.",
                synthesis_prompt,
                region
            )
            new_prompts[section] = new_prompt.strip()
        except Exception as e:
            console.print(f"[red]Error synthesizing {section} prompt: {e}[/red]")
    
    return new_prompts

def generate_diffs(old_prompts: dict, new_prompts: dict) -> dict:
    """Generate diffs between prompt versions."""
    diffs = {}
    
    for section in ["main", "advanced", "dictionary"]:
        old_text = old_prompts.get(section, "")
        new_text = new_prompts.get(section, "")
        
        if old_text == new_text:
            continue
            
        # Generate unified diff for terminal
        diff_lines = list(difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            fromfile=f"{section}_old.md",
            tofile=f"{section}_new.md",
            lineterm=""
        ))
        
        # Generate HTML diff
        html_diff = difflib.HtmlDiff()
        html_content = html_diff.make_file(
            old_text.splitlines(),
            new_text.splitlines(),
            f"{section} (old)",
            f"{section} (new)"
        )
        
        # Count changes for summary
        added_lines = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
        removed_lines = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
        
        diffs[section] = {
            "unified_diff": "".join(diff_lines),
            "html_diff": html_content,
            "added_lines": added_lines,
            "removed_lines": removed_lines,
            "has_changes": bool(diff_lines)
        }
    
    return diffs

def calculate_net_score(prev_results: List[TestResult], curr_results: List[TestResult]) -> tuple[int, list, list]:
    """Calculate net improvement score between iterations."""
    if not prev_results:
        return 0, [], []
    
    prev_passed = {r.test_case.id for r in prev_results if r.passed}
    curr_passed = {r.test_case.id for r in curr_results if r.passed}
    
    newly_passing = list(curr_passed - prev_passed)
    newly_failing = list(prev_passed - curr_passed)
    
    net_score = len(newly_passing) - len(newly_failing)
    return net_score, newly_passing, newly_failing

def generate_summary(iteration_history: list, output_dir: Path, stop_reason: str, mode: str):
    """Generate summary.md with pass rate progression and best iteration."""
    if not iteration_history:
        return
    
    summary_lines = [
        "# Test Run Summary\n",
        f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"**Mode:** {mode}",
        f"**Total Iterations:** {len(iteration_history)}",
        f"**Final Result:** {stop_reason}\n",
        "## Pass Rate Progression\n",
        "| Iteration | Passed | Failed | Rate | Net Score |",
        "|-----------|--------|--------|------|-----------|"
    ]
    
    best_iteration = 1
    best_pass_rate = 0
    
    for i, hist in enumerate(iteration_history, 1):
        pass_rate = hist['pass_rate'] * 100
        net_score = hist['net_score'] if i > 1 else "-"
        
        summary_lines.append(f"| {i} | {hist['passed_count']} | {hist['failed_count']} | {pass_rate:.0f}% | {net_score} |")
        
        if hist['pass_rate'] > best_pass_rate:
            best_pass_rate = hist['pass_rate']
            best_iteration = i
    
    summary_lines.extend([
        f"\n## Best Version\n",
        f"**Iteration {best_iteration}** achieved highest pass rate ({best_pass_rate*100:.0f}%) with positive improvement.\n",
        f"See `recommendation/` for optimized prompts."
    ])
    
    (output_dir / "summary.md").write_text("\n".join(summary_lines))

def generate_recommendation(iteration_history: list, output_dir: Path):
    """Generate recommendation/ directory with best prompts and HTML report."""
    if not iteration_history:
        return
    
    # Find best iteration (highest pass rate)
    best_idx = max(range(len(iteration_history)), key=lambda i: iteration_history[i]['pass_rate'])
    best_iteration = best_idx + 1
    best_hist = iteration_history[best_idx]
    
    rec_dir = output_dir / "recommendation"
    rec_dir.mkdir(exist_ok=True)
    
    # Load original prompts from iteration_0
    original_prompts = {}
    original_dir = output_dir / "iteration_0" / "prompts"
    for section in ["main", "advanced", "dictionary"]:
        src = original_dir / f"{section}.md"
        if src.exists():
            original_prompts[section] = src.read_text()
    
    # Copy best prompts and compute diffs
    best_prompts = {}
    best_prompts_dir = output_dir / f"iteration_{best_iteration}" / "prompts"
    if best_prompts_dir.exists():
        for prompt_file in ["main.md", "advanced.md", "dictionary.md"]:
            src = best_prompts_dir / prompt_file
            dst = rec_dir / f"best_{prompt_file}"
            if src.exists():
                content = src.read_text()
                dst.write_text(content)
                section = prompt_file.replace(".md", "")
                best_prompts[section] = content
    
    # Generate diffs from original to best
    diffs = generate_diffs(original_prompts, best_prompts)
    
    # Generate rationale.md
    rationale = [
        "# Recommendation Rationale\n",
        f"**Best Iteration:** {best_iteration}",
        f"**Pass Rate:** {best_hist['pass_rate']*100:.0f}%",
        f"**Tests Passed:** {best_hist['passed_count']}/{best_hist['passed_count'] + best_hist['failed_count']}",
        f"**Net Score:** {best_hist['net_score']}\n",
        "## Why This Version\n",
        f"Iteration {best_iteration} achieved the highest pass rate of {best_hist['pass_rate']*100:.0f}% ",
        f"with {best_hist['passed_count']} tests passing. This represents the optimal balance ",
        f"between fixing failures and maintaining existing functionality."
    ]
    (rec_dir / "rationale.md").write_text("\n".join(rationale))
    
    # Generate report.html
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Prompt Evaluation Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        .code {{ background-color: #f5f5f5; padding: 10px; border-radius: 4px; white-space: pre-wrap; }}
        .pass {{ color: green; }}
        .fail {{ color: red; }}
        .diff {{ font-family: monospace; background-color: #f8f8f8; padding: 10px; border-radius: 4px; white-space: pre; overflow-x: auto; }}
        .diff-add {{ background-color: #e6ffec; color: #22863a; }}
        .diff-del {{ background-color: #ffebe9; color: #cb2431; }}
    </style>
</head>
<body>
    <h1>Prompt Evaluation Report</h1>
    
    <h2>Summary</h2>
    <p><strong>Date:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
    <p><strong>Total Iterations:</strong> {len(iteration_history)}</p>
    <p><strong>Best Iteration:</strong> {best_iteration} ({best_hist['pass_rate']*100:.0f}% pass rate)</p>
    
    <h2>Pass Rate Progression</h2>
    <table>
        <tr><th>Iteration</th><th>Passed</th><th>Failed</th><th>Rate</th><th>Net Score</th></tr>"""
    
    for i, hist in enumerate(iteration_history, 1):
        net_score = hist['net_score'] if i > 1 else "-"
        html_content += f"""
        <tr>
            <td>{i}</td>
            <td class="pass">{hist['passed_count']}</td>
            <td class="fail">{hist['failed_count']}</td>
            <td>{hist['pass_rate']*100:.0f}%</td>
            <td>{net_score}</td>
        </tr>"""
    
    html_content += """
    </table>
    
    <h2>Changes from Original Prompts</h2>"""
    
    # Add diffs to HTML
    for section in ["main", "advanced", "dictionary"]:
        if section in diffs and diffs[section]["has_changes"]:
            diff_text = diffs[section]["unified_diff"]
            # Color the diff lines
            colored_lines = []
            for line in diff_text.split('\n'):
                if line.startswith('+') and not line.startswith('+++'):
                    colored_lines.append(f'<span class="diff-add">{line}</span>')
                elif line.startswith('-') and not line.startswith('---'):
                    colored_lines.append(f'<span class="diff-del">{line}</span>')
                else:
                    colored_lines.append(line)
            html_content += f"""
    <h3>{section.title()} (+{diffs[section]['added_lines']}/-{diffs[section]['removed_lines']} lines)</h3>
    <div class="diff">{chr(10).join(colored_lines)}</div>"""
        else:
            html_content += f"""
    <h3>{section.title()}</h3>
    <p><em>No changes</em></p>"""
    
    html_content += """
    
    <h2>Best Prompts (Full Text)</h2>
    <p><em>Copy these to use in your application:</em></p>"""
    
    # Add best prompts to HTML
    for prompt_name in ["main", "advanced", "dictionary"]:
        prompt_file = rec_dir / f"best_{prompt_name}.md"
        if prompt_file.exists():
            prompt_content = prompt_file.read_text()
            # Escape HTML
            prompt_content = prompt_content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            html_content += f"""
    <h3>{prompt_name.title()} Prompt</h3>
    <div class="code">{prompt_content}</div>"""
    
    html_content += """
</body>
</html>"""
    
    (rec_dir / "report.html").write_text(html_content)

def run_iteration_loop(test_cases: List[TestCase], output_dir: Path, region: str, 
                      max_iterations: int, no_iterate: bool, skip_analysis: bool, verbose: bool, mode: str, initial_prompts: dict[str, str]) -> int:
    """Run the main iteration loop with prompt synthesis."""
    current_prompts = initial_prompts.copy()
    
    # Save starting prompts to iteration_0
    iter_0_dir = output_dir / "iteration_0" / "prompts"
    iter_0_dir.mkdir(parents=True, exist_ok=True)
    (iter_0_dir / "main.md").write_text(current_prompts["main"])
    (iter_0_dir / "advanced.md").write_text(current_prompts["advanced"])
    (iter_0_dir / "dictionary.md").write_text(current_prompts["dictionary"])
    
    prev_results = None
    iteration_history = []
    
    for iteration in range(1, max_iterations + 1):
        console.print(f"\n[bold cyan]Iteration {iteration}[/bold cyan]")
        
        # Combine current prompts
        combined_prompt = combine_prompt_sections(
            main_custom=current_prompts["main"],
            advanced_enabled=True,
            advanced_custom=current_prompts["advanced"],
            dictionary_enabled=True,
            dictionary_custom=current_prompts["dictionary"]
        )
        
        # Run tests
        console.print("Running tests...")
        results = []
        for i, test_case in enumerate(test_cases, 1):
            if verbose:
                console.print(f"Running {test_case.id} ({i}/{len(test_cases)})")
            result = run_test(test_case, combined_prompt, region, mode)
            results.append(result)
        
        # Run failure analysis
        results = run_failure_analysis(results, region, skip_analysis)
        
        # Save results
        save_results(results, output_dir, iteration, current_prompts)
        
        # Calculate net score if not first iteration
        net_score = 0
        newly_passing = []
        newly_failing = []
        if prev_results:
            net_score, newly_passing, newly_failing = calculate_net_score(prev_results, results)
        
        # Save score.json with net score info
        iter_dir = output_dir / f"iteration_{iteration}"
        passed_tests = [r.test_case.id for r in results if r.passed]
        failed_tests = [r.test_case.id for r in results if not r.passed]
        
        score_data = {
            "passed_ids": passed_tests,
            "failed_ids": failed_tests,
            "net_score": net_score,
            "pass_rate": len(passed_tests) / len(results) if results else 0,
            "newly_passing": newly_passing,
            "newly_failing": newly_failing
        }
        (iter_dir / "score.json").write_text(json.dumps(score_data, indent=2))
        
        # Print iteration summary
        print_summary(results)
        if prev_results:
            console.print(f"\n[bold]Net Score:[/bold] {net_score}")
            if newly_passing:
                console.print(f"[green]Newly passing:[/green] {', '.join(newly_passing)}")
            if newly_failing:
                console.print(f"[red]Newly failing:[/red] {', '.join(newly_failing)}")
        
        # Track iteration history
        passed_count = len([r for r in results if r.passed])
        failed_count = len([r for r in results if not r.passed])
        pass_rate = passed_count / len(results) if results else 0
        
        iteration_history.append({
            'iteration': iteration,
            'passed_count': passed_count,
            'failed_count': failed_count,
            'pass_rate': pass_rate,
            'net_score': net_score,
            'prompts': current_prompts.copy()
        })
        
        # Check stopping conditions
        failures = [r for r in results if not r.passed]
        stop_reason = ""
        
        if not failures:
            stop_reason = "All tests pass (success)"
            console.print(f"\n[green]✅ All tests pass! Stopped at iteration {iteration}[/green]")
            break
        
        if no_iterate:
            stop_reason = "Single iteration mode"
            console.print(f"\n[yellow]Single iteration mode - stopping[/yellow]")
            break
        
        if iteration >= max_iterations:
            stop_reason = f"Max iterations ({max_iterations}) reached"
            console.print(f"\n[yellow]Max iterations ({max_iterations}) reached[/yellow]")
            break
        
        if prev_results and net_score <= 0:
            stop_reason = f"No improvement (net score: {net_score})"
            console.print(f"\n[yellow]No improvement (net score: {net_score}) - stopping[/yellow]")
            break
        
        # Synthesize new prompts for next iteration
        console.print(f"\n[yellow]Synthesizing new prompts for iteration {iteration + 1}...[/yellow]")
        new_prompts = synthesize_prompts(results, current_prompts, region)
        
        if new_prompts:
            # Generate diffs
            diffs = generate_diffs(current_prompts, new_prompts)
            
            # Save diffs to current iteration
            diffs_dir = output_dir / f"iteration_{iteration}" / "diffs"
            diffs_dir.mkdir(exist_ok=True)
            
            summary_lines = []
            for section, diff_data in diffs.items():
                if diff_data["has_changes"]:
                    # Save HTML diff
                    (diffs_dir / f"{section}.html").write_text(diff_data["html_diff"])
                    
                    # Print terminal diff summary
                    console.print(f"\n[cyan]{section} prompt changes:[/cyan]")
                    console.print(f"[green]+{diff_data['added_lines']} lines[/green] [red]-{diff_data['removed_lines']} lines[/red]")
                    
                    # Add to summary
                    summary_lines.append(f"- **{section}**: +{diff_data['added_lines']} lines, -{diff_data['removed_lines']} lines")
            
            # Save summary
            if summary_lines:
                summary_content = f"# Prompt Changes\n\n" + "\n".join(summary_lines)
                (diffs_dir / "summary.md").write_text(summary_content)
            
            # Update current prompts
            for section, new_prompt in new_prompts.items():
                current_prompts[section] = new_prompt
                console.print(f"Updated {section} prompt")
        else:
            console.print("[yellow]No prompt changes needed[/yellow]")
        
        prev_results = results
    
    # Generate summary and recommendations
    generate_summary(iteration_history, output_dir, stop_reason, mode)
    generate_recommendation(iteration_history, output_dir)
    
    console.print(f"\n[green]Results saved to {output_dir}/[/green]")
    console.print(f"[green]Summary: {output_dir}/summary.md[/green]")
    console.print(f"[green]Recommendations: {output_dir}/recommendation/[/green]")
    return 0

def print_summary(results: List[TestResult]):
    """Print summary table to terminal."""
    table = Table(title="Test Results Summary")
    table.add_column("Test ID", style="cyan")
    table.add_column("Name", style="white")
    table.add_column("Section", style="yellow")
    table.add_column("Status", style="bold")
    table.add_column("Time (s)", justify="right")
    
    for result in results:
        status = "[green]PASS[/green]" if result.passed else "[red]FAIL[/red]"
        table.add_row(
            result.test_case.id,
            result.test_case.name[:30] + "..." if len(result.test_case.name) > 30 else result.test_case.name,
            result.test_case.section,
            status,
            f"{result.response_time:.2f}"
        )
    
    console.print(table)
    
    # Print failures with details
    failures = [r for r in results if not r.passed]
    if failures:
        console.print("\n[bold red]Failures:[/bold red]")
        for r in failures:
            console.print(f"\n[cyan]{r.test_case.id}[/cyan]: {r.test_case.name}")
            console.print(f"  [dim]Input:[/dim] {r.test_case.input}")
            console.print(f"  [dim]Expected:[/dim] {r.test_case.expected}")
            console.print(f"  [dim]Actual:[/dim] {r.actual_output}")
            if r.analysis:
                console.print(f"  [dim]Reason:[/dim] {r.analysis.get('reason', 'N/A')}")
                console.print(f"  [dim]Fix ({r.analysis.get('section', 'N/A')} prompt):[/dim] {r.analysis.get('fix_description', 'N/A')}")
                console.print(f"  [dim]Content:[/dim] {r.analysis.get('fix_content', 'N/A')}")
    
    # Print overall stats
    passed = sum(1 for r in results if r.passed)
    total = len(results)
    pass_rate = (passed / total * 100) if total > 0 else 0
    
    console.print(f"\n[bold]Overall Results:[/bold]")
    console.print(f"Passed: {passed}/{total} ({pass_rate:.1f}%)")
    console.print(f"Average response time: {sum(r.response_time for r in results) / len(results):.2f}s")

def prompt_for_input(section_name: str) -> str:
    """Prompt user to paste a prompt interactively."""
    console.print(f"[bold]Paste {section_name} prompt (blank line to finish):[/bold]")
    lines = []
    while True:
        line = input()
        if line.strip() == "":
            break
        lines.append(line)
    return "\n".join(lines)

def load_prompts(args) -> dict[str, str]:
    """Load prompts based on CLI arguments with priority order."""
    if args.interactive:
        console.print(f"[dim]Loaded prompts from: interactive input[/dim]")
        return {
            "main": prompt_for_input("main"),
            "advanced": prompt_for_input("advanced"),
            "dictionary": prompt_for_input("dictionary")
        }
    
    if args.prompts_dir:
        prompts_dir = Path(args.prompts_dir)
        console.print(f"[dim]Loaded prompts from: {prompts_dir}[/dim]")
        return {
            "main": (prompts_dir / "main.md").read_text() if (prompts_dir / "main.md").exists() else MAIN_PROMPT_DEFAULT,
            "advanced": (prompts_dir / "advanced.md").read_text() if (prompts_dir / "advanced.md").exists() else ADVANCED_PROMPT_DEFAULT,
            "dictionary": (prompts_dir / "dictionary.md").read_text() if (prompts_dir / "dictionary.md").exists() else DICTIONARY_PROMPT_DEFAULT
        }
    
    # Auto-detect prompts directory
    script_dir = Path(__file__).parent
    auto_prompts_dir = script_dir / "prompts"
    if auto_prompts_dir.exists():
        console.print(f"[dim]Loaded prompts from: {auto_prompts_dir} (auto-detected)[/dim]")
        return {
            "main": (auto_prompts_dir / "main.md").read_text() if (auto_prompts_dir / "main.md").exists() else MAIN_PROMPT_DEFAULT,
            "advanced": (auto_prompts_dir / "advanced.md").read_text() if (auto_prompts_dir / "advanced.md").exists() else ADVANCED_PROMPT_DEFAULT,
            "dictionary": (auto_prompts_dir / "dictionary.md").read_text() if (auto_prompts_dir / "dictionary.md").exists() else DICTIONARY_PROMPT_DEFAULT
        }
    
    # Use defaults
    console.print(f"[dim]Loaded prompts from: defaults[/dim]")
    return {
        "main": MAIN_PROMPT_DEFAULT,
        "advanced": ADVANCED_PROMPT_DEFAULT,
        "dictionary": DICTIONARY_PROMPT_DEFAULT
    }

def main():
    parser = argparse.ArgumentParser(description="Run prompt evaluation tests")
    parser.add_argument("--mode", default="llm", choices=["llm", "pipeline"], 
                       help="Test mode (default: llm)")
    parser.add_argument("--max-iterations", type=int, default=5,
                       help="Maximum optimization iterations (default: 5)")
    parser.add_argument("--no-iterate", action="store_true",
                       help="Run single iteration only")
    parser.add_argument("--output-dir", default="results/",
                       help="Output directory (default: results/)")
    parser.add_argument("--verbose", action="store_true",
                       help="Show detailed progress")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of test cases to run (for testing)")
    parser.add_argument("--skip-analysis", action="store_true",
                       help="Skip failure analysis with Claude Opus (faster testing)")
    parser.add_argument("--interactive", action="store_true",
                       help="Prompts user to paste each prompt interactively")
    parser.add_argument("--prompts-dir", type=str,
                       help="Path to directory containing prompt files")
    
    args = parser.parse_args()
    
    # Load prompts early
    initial_prompts = load_prompts(args)
    
    # Check pipeline mode availability
    if args.mode == "pipeline" and not PIPELINE_MODE_AVAILABLE:
        console.print(f"[red]Pipeline mode not available: {PIPELINE_IMPORT_ERROR}[/red]")
        console.print("[yellow]Make sure you're running from the correct directory and server dependencies are installed[/yellow]")
        return 1
    
    # Setup paths - output dir relative to script location
    script_dir = Path(__file__).parent
    test_cases_file = script_dir / "test_cases.md"
    output_dir = script_dir / args.output_dir
    
    # Clean up previous results (keep .gitkeep)
    if output_dir.exists():
        for item in output_dir.iterdir():
            if item.name != ".gitkeep":
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
        console.print(f"[dim]Cleaned previous results[/dim]")
    
    if not test_cases_file.exists():
        console.print(f"[red]Test cases file not found: {test_cases_file}[/red]")
        return 1
    
    # Parse test cases
    console.print("Loading test cases...")
    test_cases = parse_test_cases(test_cases_file)
    console.print(f"Loaded {len(test_cases)} test cases")
    
    # Apply limit if specified
    if args.limit:
        test_cases = test_cases[:args.limit]
        console.print(f"[yellow]Limited to {len(test_cases)} test cases[/yellow]")
    
    # Get AWS region (only needed for LLM mode)
    region = os.getenv("AWS_REGION", "us-west-2")
    
    if args.verbose:
        console.print(f"Mode: {args.mode}")
        if args.mode == "llm":
            console.print(f"Using AWS region: {region}")
        elif args.mode == "pipeline":
            console.print("Using server configuration from .env")
    
    # Run iteration loop
    return run_iteration_loop(
        test_cases=test_cases,
        output_dir=output_dir,
        region=region,
        max_iterations=args.max_iterations,
        no_iterate=args.no_iterate,
        skip_analysis=args.skip_analysis,
        verbose=args.verbose,
        mode=args.mode,
        initial_prompts=initial_prompts
    )

if __name__ == "__main__":
    exit(main())