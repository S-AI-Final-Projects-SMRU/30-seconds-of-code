#!/usr/bin/env python3
"""Focused check for R52-T009: extracts the Equality comparison JS code block
from content/snippets/js/s/object-comparison.md, executes it in Node.js,
verifies worked, alias-reference boundary, and shared-reference vs separate-copy
observations, and confirms that a deliberate wrong expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = REPO_ROOT / "content/snippets/js/s/object-comparison.md"
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)


def extract_equality_block(markdown_text: str) -> str:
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
    code_block = extract_equality_block(markdown_text)

    positive_script = f"""import assert from 'node:assert/strict';
{code_block}

const distinctEqual = a === b;
assert.strictEqual(distinctEqual, false);

const aliasEqual = a === ref;
assert.strictEqual(aliasEqual, true);

// Demonstrate zero-copy alias vs separate allocation:
ref.age = 27;
assert.strictEqual(a.age, 27);
assert.strictEqual(b.age, 26);

console.log(JSON.stringify([
  {{ name: 'a === b (separate allocations)', expected: false, actual: distinctEqual }},
  {{ name: 'a === ref (shared reference, zero copy)', expected: true, actual: aliasEqual }},
  {{ name: 'a.age after ref.age = 27', expected: 27, actual: a.age }},
  {{ name: 'b.age remains independent', expected: 26, actual: b.age }},
]));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    negative_script = f"""import assert from 'node:assert/strict';
{code_block}
assert.strictEqual(a === b, true);
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T009",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": "a === b",
            "deliberate_wrong_expected": True,
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T009 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['name']} -> {item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
