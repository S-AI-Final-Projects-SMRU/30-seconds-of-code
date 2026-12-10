#!/usr/bin/env python3
"""Focused check for R52-T007: extracts the published firstDateOfMonth code block
from content/snippets/js/s/first-last-date-of-month.md, executes it in Node.js,
verifies the worked example, boundary case, and intermediate getFullYear()/getMonth()
values, and confirms that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/first-last-date-of-month.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)


def extract_first_date_block(markdown_text: str) -> str:
    for match in CODE_FENCE_RE.finditer(markdown_text):
        block = match.group(1)
        if "const firstDateOfMonth" in block:
            return block
    raise RuntimeError(f"No firstDateOfMonth ```js block found in {SNIPPET_PATH}")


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
    code_block = extract_first_date_block(markdown_text)

    positive_script = f"""import assert from 'node:assert/strict';
{code_block}

const formatLocal = d => {{
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${{y}}-${{m}}-${{day}}`;
}};

const workedInput = new Date('2015-08-11');
assert.strictEqual(workedInput.getFullYear(), 2015);
assert.strictEqual(workedInput.getMonth(), 7);
const workedOut = formatLocal(firstDateOfMonth(workedInput));
assert.strictEqual(workedOut, '2015-08-01');

const boundaryInput = new Date('2015-01-01');
assert.strictEqual(boundaryInput.getFullYear(), 2015);
assert.strictEqual(boundaryInput.getMonth(), 0);
const boundaryOut = formatLocal(firstDateOfMonth(boundaryInput));
assert.strictEqual(boundaryOut, '2015-01-01');

console.log(JSON.stringify([
  {{
    name: "worked fixture new Date('2015-08-11')",
    intermediate: {{ year: workedInput.getFullYear(), monthIndex: workedInput.getMonth() }},
    expected: '2015-08-01',
    actual: workedOut,
  }},
  {{
    name: "boundary fixture new Date('2015-01-01')",
    intermediate: {{ year: boundaryInput.getFullYear(), monthIndex: boundaryInput.getMonth() }},
    expected: '2015-01-01',
    actual: boundaryOut,
  }},
]));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    negative_script = f"""import assert from 'node:assert/strict';
{code_block}
const formatLocal = d => `${{d.getFullYear()}}-${{String(d.getMonth() + 1).padStart(2, '0')}}-${{String(d.getDate()).padStart(2, '0')}}`;
assert.strictEqual(formatLocal(firstDateOfMonth(new Date('2015-08-11'))), '2015-08-11');
"""
    neg_proc = run_node(negative_script, check=False)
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
        "cases": results,
        "negative_check": {
            "expression": "firstDateOfMonth(new Date('2015-08-11'))",
            "deliberate_wrong_expected": "2015-08-11",
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T007 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['name']} (intermediate={item['intermediate']}) -> {item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
