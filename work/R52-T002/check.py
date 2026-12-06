#!/usr/bin/env python3
"""Focused check for R52-T002: extracts the published startsWithSubstring
code block from content/snippets/js/s/string-starts-or-ends-with-substring.md,
executes it with Node.js, verifies every documented input/expected output,
and confirms that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/string-starts-or-ends-with-substring.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)
CALL_RE = re.compile(r"^(startsWithSubstring\((.+?)\));\s*//\s*(.+?)\s*$")


def extract_example(markdown_text: str) -> tuple[str, list[tuple[str, str, str]]]:
    for match in CODE_FENCE_RE.finditer(markdown_text):
        block = match.group(1)
        if "const startsWithSubstring" in block:
            cases: list[tuple[str, str, str]] = []
            for line in block.splitlines():
                call_match = CALL_RE.match(line.strip())
                if call_match:
                    expr, args, expected_js = call_match.groups()
                    cases.append((expr, args, expected_js))
            if not cases:
                raise RuntimeError("No annotated startsWithSubstring(...) calls found")
            return block, cases

    raise RuntimeError(f"No startsWithSubstring ```js block found in {SNIPPET_PATH}")


def run_node(script: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "-e", script],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=check,
    )


def get_version(cmd: list[str]) -> str:
    res = subprocess.run(cmd, text=True, capture_output=True, check=True)
    return res.stdout.strip()


def main() -> int:
    markdown_text = SNIPPET_PATH.read_text(encoding="utf-8")
    code_block, cases = extract_example(markdown_text)

    assertions = []
    for expr, args, expected_js in cases:
        assertions.append(
            f"""{{
  const actual = {expr};
  const expected = {expected_js};
  assert.strictEqual(actual, expected, `Expected {expr} to be ${{expected}}, got ${{actual}}`);
  results.push({{ args: {json.dumps(args)}, expression: {json.dumps(expr)}, expected: expected === undefined ? null : expected, actual: actual === undefined ? null : actual, is_undefined: actual === undefined }});
}}"""
        )

    positive_script = f"""const assert = require('node:assert/strict');
{code_block}
const results = [];
{chr(10).join(assertions)}
console.log(JSON.stringify(results));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    first_expr, _, first_expected_js = cases[0]
    wrong_js = "'WRONG_VALUE'" if first_expected_js != "'WRONG_VALUE'" else "undefined"
    negative_script = f"""const assert = require('node:assert/strict');
{code_block}
assert.strictEqual({first_expr}, {wrong_js});
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T002",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": first_expr,
            "deliberate_wrong_expected": wrong_js,
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T002 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        val = "undefined" if item["is_undefined"] else repr(item["actual"])
        print(f"  {item['expression']} -> {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
