#!/usr/bin/env python3
"""Focused check for R52-T007: extracts the published firstDateOfMonth code block
from content/snippets/js/s/first-last-date-of-month.md, parses the literal
comment expectations (YYYY-MM-DD shorthand for the returned Date), executes the
block in Node.js under both the default timezone and TZ=America/New_York,
verifies intermediate getFullYear()/getMonth() values, and confirms that a
deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/first-last-date-of-month.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)
CALL_RE = re.compile(r"^(firstDateOfMonth\((.+?)\));\s*//\s*'([^']+)'\s*$")


def extract_first_date_block(markdown_text: str) -> tuple[str, list[tuple[str, str, str]]]:
    for match in CODE_FENCE_RE.finditer(markdown_text):
        block = match.group(1)
        if "const firstDateOfMonth" in block:
            cases: list[tuple[str, str, str]] = []
            for line in block.splitlines():
                call_match = CALL_RE.match(line.strip())
                if call_match:
                    expr, arg, expected_date = call_match.groups()
                    cases.append((expr, arg, expected_date))
            if not cases:
                raise RuntimeError("No annotated firstDateOfMonth(...) calls found")
            return block, cases
    raise RuntimeError(f"No firstDateOfMonth ```js block found in {SNIPPET_PATH}")


def run_node(
    script: str, check: bool = True, tz: str | None = None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if tz is not None:
        env["TZ"] = tz
    return subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=check,
    )


def get_version(cmd: list[str]) -> str:
    res = subprocess.run(cmd, text=True, capture_output=True, check=True)
    return res.stdout.strip()


def main() -> int:
    markdown_text = SNIPPET_PATH.read_text(encoding="utf-8")
    code_block, cases = extract_first_date_block(markdown_text)

    assertions = []
    for expr, arg, expected_date in cases:
        assertions.append(
            f"""{{
  const inputDate = {arg};
  const outDate = {expr};
  assert.ok(outDate instanceof Date, 'Expected a Date instance');
  const actual = formatLocal(outDate);
  assert.strictEqual(actual, {json.dumps(expected_date)}, `Expected {expr} to be {expected_date}, got ${{actual}}`);
  results.push({{
    expression: {json.dumps(expr)},
    intermediate: {{ year: inputDate.getFullYear(), monthIndex: inputDate.getMonth() }},
    expected: {json.dumps(expected_date)},
    actual,
  }});
}}"""
        )

    positive_script = f"""import assert from 'node:assert/strict';
{code_block}

const formatLocal = d => {{
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${{y}}-${{m}}-${{day}}`;
}};

const results = [];
{chr(10).join(assertions)}
console.log(JSON.stringify(results));
"""

    default_results = json.loads(run_node(positive_script, check=True).stdout.strip())
    ny_results = json.loads(
        run_node(positive_script, check=True, tz="America/New_York").stdout.strip()
    )

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    first_expr, _, _ = cases[0]
    negative_script = f"""import assert from 'node:assert/strict';
{code_block}
const formatLocal = d => `${{d.getFullYear()}}-${{String(d.getMonth() + 1).padStart(2, '0')}}-${{String(d.getDate()).padStart(2, '0')}}`;
assert.strictEqual(formatLocal({first_expr}), '2015-08-11');
"""
    neg_proc = run_node(negative_script, check=False, tz="America/New_York")
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T007",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases_default_tz": default_results,
        "cases_america_new_york": ny_results,
        "negative_check": {
            "expression": first_expr,
            "deliberate_wrong_expected": "2015-08-11",
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(
        f"R52-T007 check passed ({len(ny_results)} cases verified in default TZ and TZ=America/New_York, negative check failed non-zero)."
    )
    for item in ny_results:
        print(
            f"  [America/New_York] {item['expression']} (intermediate={item['intermediate']}) -> {item['actual']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
