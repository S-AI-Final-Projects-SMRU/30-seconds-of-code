#!/usr/bin/env python3
"""Focused check for R52-T003: extracts the published JS code blocks from
content/snippets/js/s/date-range-generator.md, executes them with Node.js,
verifies worked, boundary, and comparison outputs, and confirms that a
deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/date-range-generator.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)


def extract_blocks(markdown_text: str) -> list[str]:
    blocks = [m.group(1) for m in CODE_FENCE_RE.finditer(markdown_text)]
    if len(blocks) < 2:
        raise RuntimeError(f"Expected at least 2 ```js code blocks in {SNIPPET_PATH}")
    return blocks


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
    blocks = extract_blocks(markdown_text)
    published_code = "\n\n".join(blocks)

    positive_script = f"""import assert from 'node:assert/strict';
{published_code}

const toIsoDates = arr => arr.map(d => d.toISOString().slice(0, 10));

const genWorked = toIsoDates([...dateRange('2021-06-01', '2021-06-04')]);
assert.deepStrictEqual(genWorked, ['2021-06-01', '2021-06-02', '2021-06-03']);

const genBoundary = toIsoDates([...dateRange('2021-06-01', '2021-06-01')]);
assert.deepStrictEqual(genBoundary, []);

const arrWorked = toIsoDates(dateRangeArray('2021-06-01', '2021-06-04'));
assert.deepStrictEqual(arrWorked, genWorked);

const arrBoundary = toIsoDates(dateRangeArray('2021-06-01', '2021-06-01'));
assert.deepStrictEqual(arrBoundary, []);

const firstLazy = dateRange('2021-06-01', '2021-06-04').next().value.toISOString().slice(0, 10);
assert.strictEqual(firstLazy, '2021-06-01');

console.log(JSON.stringify([
  {{ name: 'dateRange worked', expected: ['2021-06-01', '2021-06-02', '2021-06-03'], actual: genWorked }},
  {{ name: 'dateRange boundary (start === end)', expected: [], actual: genBoundary }},
  {{ name: 'dateRangeArray worked', expected: ['2021-06-01', '2021-06-02', '2021-06-03'], actual: arrWorked }},
  {{ name: 'dateRangeArray boundary (start === end)', expected: [], actual: arrBoundary }},
  {{ name: 'dateRange lazy first().value', expected: '2021-06-01', actual: firstLazy }},
]));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    negative_script = f"""import assert from 'node:assert/strict';
{published_code}
const toIsoDates = arr => arr.map(d => d.toISOString().slice(0, 10));
assert.deepStrictEqual(toIsoDates([...dateRange('2021-06-01', '2021-06-04')]), ['2021-06-01']);
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T003",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": "[...dateRange('2021-06-01', '2021-06-04')]",
            "deliberate_wrong_expected": ["2021-06-01"],
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T003 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['name']} -> {item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
