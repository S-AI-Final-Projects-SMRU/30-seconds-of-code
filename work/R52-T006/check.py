#!/usr/bin/env python3
"""Focused check for R52-T006: extracts the published hasClass code block from
content/snippets/js/s/html-element-test-add-remove-toggle-class.md, executes it
in Node.js with a DOMTokenList-compatible classList fixture, verifies the worked
and boundary cases, and confirms that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = (
    REPO_ROOT / "content/snippets/js/s/html-element-test-add-remove-toggle-class.md"
)
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)
CALL_RE = re.compile(r"^(hasClass\(.+?\));\s*//\s*(true|false)\s*$")


def extract_has_class_block(markdown_text: str) -> tuple[str, list[tuple[str, bool]]]:
    for match in CODE_FENCE_RE.finditer(markdown_text):
        block = match.group(1)
        if "const hasClass" in block:
            cases: list[tuple[str, bool]] = []
            for line in block.splitlines():
                call_match = CALL_RE.match(line.strip())
                if call_match:
                    expr, expected_str = call_match.groups()
                    cases.append((expr, expected_str == "true"))
            if not cases:
                raise RuntimeError("No annotated hasClass(...) calls found")
            return block, cases
    raise RuntimeError(f"No hasClass ```js block found in {SNIPPET_PATH}")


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


def main() -> int:
    markdown_text = SNIPPET_PATH.read_text(encoding="utf-8")
    code_block, cases = extract_has_class_block(markdown_text)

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

    fixture_setup = """
const makeTokenList = initial => {
  const set = new Set(initial);
  return {
    contains: token => set.has(token),
    toArray: () => [...set],
  };
};
const elements = {
  'p.special': { classList: makeTokenList(['special']) },
  'p': { classList: makeTokenList([]) },
};
const document = {
  querySelector: selector => elements[selector] || null,
};
"""

    positive_script = f"""import assert from 'node:assert/strict';
{fixture_setup}
{code_block}
const results = [];
{chr(10).join(assertions)}
console.log(JSON.stringify(results));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    first_expr, first_expected = cases[0]
    wrong_js = "false" if first_expected else "true"
    negative_script = f"""import assert from 'node:assert/strict';
{fixture_setup}
{code_block}
assert.strictEqual({first_expr}, {wrong_js});
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T006",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": first_expr,
            "deliberate_wrong_expected": not first_expected,
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T006 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['expression']} -> expected={item['expected']}, actual={item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
