#!/usr/bin/env python3
"""Core test runner for prompt evaluation test bed (Mode A - LLM only)."""

import argparse
import json
import os
import re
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
    section_prompts = {
        "main": MAIN_PROMPT_DEFAULT,
        "advanced": ADVANCED_PROMPT_DEFAULT,
        "dictionary": DICTIONARY_PROMPT_DEFAULT
    }
    
    current_section = section_prompts.get(test_case.section, "")
    
    analysis_prompt = f"""A dictation formatting test failed.

**Test ID:** {test_case.id}
**Section:** {test_case.section}
**Category:** {test_case.category}

**Input:** "{test_case.input}"
**Expected:** "{test_case.expected}"
**Actual:** "{actual_output}"

**Current prompt section ({test_case.section}):**
{current_section}

Analyze why this test failed and provide a fix.

Respond with ONLY valid JSON in this exact format:
{{
  "reason": "Brief explanation of why the test failed",
  "section": "{test_case.section}",
  "fix_type": "add_entry|modify_rule|add_rule",
  "fix_description": "Human-readable description of what to change in the {test_case.section} prompt",
  "fix_content": "The exact text to add or modify"
}}"""
    
    try:
        response, _ = call_claude_opus("You are an expert at analyzing dictation formatting failures. Respond only with valid JSON.", analysis_prompt, region)
        # Parse JSON from response
        json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"reason": response, "section": test_case.section, "fix_type": "unknown", "fix_description": "", "fix_content": ""}
    except Exception as e:
        return {"reason": f"Analysis failed: {e}", "section": test_case.section, "fix_type": "error", "fix_description": "", "fix_content": ""}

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

def run_test(test_case: TestCase, combined_prompt: str, region: str) -> TestResult:
    """Run a single test case."""
    try:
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

def save_results(results: List[TestResult], output_dir: Path, iteration: int):
    """Save test results to files."""
    iter_dir = output_dir / f"iteration_{iteration}"
    iter_dir.mkdir(parents=True, exist_ok=True)
    
    # Save prompts
    prompts_dir = iter_dir / "prompts"
    prompts_dir.mkdir(exist_ok=True)
    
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
    
    # Save score.json
    passed_tests = [r.test_case.id for r in results if r.passed]
    failed_tests = [r.test_case.id for r in results if not r.passed]
    
    score_data = {
        "score": len(passed_tests) - len(failed_tests),  # Simple score for first iteration
        "passed": passed_tests,
        "failed": failed_tests,
        "total": len(results),
        "pass_rate": len(passed_tests) / len(results) if results else 0
    }
    
    (iter_dir / "score.json").write_text(json.dumps(score_data, indent=2))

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
    
    args = parser.parse_args()
    
    if args.mode != "llm":
        console.print("[red]Only LLM mode is currently implemented[/red]")
        return 1
    
    # Setup paths - output dir relative to script location
    script_dir = Path(__file__).parent
    test_cases_file = script_dir / "test_cases.md"
    output_dir = script_dir / args.output_dir
    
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
    
    # Get AWS region
    region = os.getenv("AWS_REGION", "us-west-2")
    
    # Combine prompts (using defaults with all sections enabled)
    combined_prompt = combine_prompt_sections(
        main_custom=None,
        advanced_enabled=True,
        advanced_custom=None,
        dictionary_enabled=True,
        dictionary_custom=None
    )
    
    if args.verbose:
        console.print(f"Using AWS region: {region}")
        console.print(f"Combined prompt length: {len(combined_prompt)} characters")
    
    # Run tests
    console.print("Running tests...")
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        if args.verbose:
            console.print(f"Running {test_case.id} ({i}/{len(test_cases)})")
        
        result = run_test(test_case, combined_prompt, region)
        results.append(result)
    
    # Run failure analysis
    results = run_failure_analysis(results, region, args.skip_analysis)
    
    # Save and display results
    save_results(results, output_dir, 1)
    print_summary(results)
    
    console.print(f"\n[green]Results saved to {output_dir}/iteration_1/[/green]")
    
    return 0

if __name__ == "__main__":
    exit(main())