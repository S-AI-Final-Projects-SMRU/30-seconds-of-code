#!/usr/bin/env python3
"""Focused check for R52-T010: extracts the published isEmpty code block from
content/snippets/js/s/collection-is-empty.md, executes it in Node.js against
every documented expectation, verifies that a temporary one-operation mutant
(removing `!` from `!Object.keys(val).length`) fails non-zero, and confirms
that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/collection-is-empty.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)
CALL_RE = re.compile(r"^(isEmpty\(.+?\));\s*//\s*(true|false)\s*$")


def extract_example(markdown_text: str) -> tuple[str, list[tuple[str, bool]]]:
    match = CODE_FENCE_RE.search(markdown_text)
    if not match:
        raise RuntimeError(f"No ```js code block found in {SNIPPET_PATH}")
    code_block = match.group(1)

    cases: list[tuple[str, bool]] = []
    for line in code_block.splitlines():
        call_match = CALL_RE.match(line.strip())
        if call_match:
            expr, expected_str = call_match.groups()
            cases.append((expr, expected_str == "true"))

    if not cases:
        raise RuntimeError("No annotated isEmpty(...) calls found in code block")

    return code_block, cases


def run_node(script: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=check,
    )


def get_version(cmd: list[str]) -> str:
    res = subprocess.run(cmd, text=True, capture_output=True, check=True)
    return res.stdout.strip()


def build_test_script(code_block: str, cases: list[tuple[str, bool]]) -> str:
    assertions = []
    for expr, expected in cases:
        expected_js = "true" if expected else "false"
        assertions.append(
            f"""{{
  const actual = {expr};
  assert.strictEqual(actual, {expected_js}, `Expected {expr} to be {expected_js}, got ${{actual}}`);
  results.push({{ expression: {json.dumps(expr)}, expected: {expected_js}, actual }});
}}"""
        )

    return f"""import assert from 'node:assert/strict';
{code_block}
const results = [];
{chr(10).join(assertions)}
console.log(JSON.stringify(results));
"""


def main() -> int:
    markdown_text = SNIPPET_PATH.read_text(encoding="utf-8")
    code_block, cases = extract_example(markdown_text)

    positive_script = build_test_script(code_block, cases)
    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Temporary in-memory one-operation mutant: remove `!` from `!Object.keys(val).length`
    if "!Object.keys(val).length" not in code_block:
        raise RuntimeError("Expected '!Object.keys(val).length' in published code block")
    mutant_code = code_block.replace("!Object.keys(val).length", "Object.keys(val).length", 1)
    mutant_script = build_test_script(mutant_code, cases)
    mutant_proc = run_node(mutant_script, check=False)
    if mutant_proc.returncode == 0:
        raise RuntimeError("One-operation mutant unexpectedly passed all assertions")

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    first_expr, first_expected = cases[0]
    wrong_js = "false" if first_expected else "true"
    negative_script = f"""import assert from 'node:assert/strict';
{code_block}
assert.strictEqual({first_expr}, {wrong_js});
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T010",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "mutant_check": {
            "mutation": "!Object.keys(val).length -> Object.keys(val).length",
            "exit_code": mutant_proc.returncode,
            "killed_as_expected": True,
        },
        "negative_check": {
            "expression": first_expr,
            "deliberate_wrong_expected": not first_expected,
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(
        f"R52-T010 check passed ({len(results)} cases verified, one-operation mutant killed, negative check failed non-zero)."
    )
    for item in results:
        print(f"  {item['expression']} -> expected={item['expected']}, actual={item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
