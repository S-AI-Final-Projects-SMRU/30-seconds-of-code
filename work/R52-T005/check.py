#!/usr/bin/env python3
"""Focused check for R52-T005: extracts the published heapsort code block from
content/snippets/js/s/heapsort.md, executes it in Node.js strict ESM mode,
verifies worked, boundary, immutability, repeatability, and zero-global-leak
assertions, and confirms that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/heapsort.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)


def extract_code(markdown_text: str) -> str:
    match = CODE_FENCE_RE.search(markdown_text)
    if not match:
        raise RuntimeError(f"No ```js code block found in {SNIPPET_PATH}")
    return match.group(1)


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
    code_block = extract_code(markdown_text)

    positive_script = f"""import assert from 'node:assert/strict';
{code_block}

const worked = heapsort([6, 3, 4, 1]);
assert.deepStrictEqual(worked, [1, 3, 4, 6]);

const empty = heapsort([]);
assert.deepStrictEqual(empty, []);

const original = [6, 3, 4, 1];
const sortedCopy = heapsort(original);
assert.deepStrictEqual(original, [6, 3, 4, 1]);
assert.deepStrictEqual(sortedCopy, [1, 3, 4, 6]);

const repeat = heapsort([6, 3, 4, 1]);
assert.deepStrictEqual(repeat, worked);

const leakedGlobalI = 'i' in globalThis;
assert.strictEqual(leakedGlobalI, false);

console.log(JSON.stringify([
  {{ name: 'worked example heapsort([6, 3, 4, 1])', expected: [1, 3, 4, 6], actual: worked }},
  {{ name: 'empty boundary heapsort([])', expected: [], actual: empty }},
  {{ name: 'input immutability', expected: [6, 3, 4, 1], actual: original }},
  {{ name: 'repeatability', expected: [1, 3, 4, 6], actual: repeat }},
  {{ name: 'no global i leak', expected: false, actual: leakedGlobalI }},
]));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    negative_script = f"""import assert from 'node:assert/strict';
{code_block}
assert.deepStrictEqual(heapsort([6, 3, 4, 1]), [1, 3, 6, 4]);
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T005",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": "heapsort([6, 3, 4, 1])",
            "deliberate_wrong_expected": [1, 3, 6, 4],
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T005 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['name']} -> {item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
