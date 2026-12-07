#!/usr/bin/env python3
"""Focused check for R52-T004: extracts the published addMultipleListeners
code block from content/snippets/js/s/add-remove-multiple-event-listeners-single-element.md,
executes it in Node.js using EventTarget with addEventListener spies, verifies
the worked example, the published empty-array call, and the 'once per entry'
invariant across 6 bounded variations, and confirms that a deliberate wrong
expectation fails non-zero.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SNIPPET_PATH = (
    REPO_ROOT
    / "content/snippets/js/s/add-remove-multiple-event-listeners-single-element.md"
)
EVIDENCE_PATH = Path(__file__).resolve().parent / "evidence.json"

CODE_FENCE_RE = re.compile(r"```js\n(.*?)\n```", re.DOTALL)


def extract_add_block(markdown_text: str) -> str:
    for match in CODE_FENCE_RE.finditer(markdown_text):
        block = match.group(1)
        if "const addMultipleListeners" in block:
            return block
    raise RuntimeError(f"No addMultipleListeners ```js block found in {SNIPPET_PATH}")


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
    add_block = extract_add_block(markdown_text)

    positive_script = f"""import assert from 'node:assert/strict';

const logs = [];
const origLog = console.log;
console.log = (...args) => logs.push(args.join(' '));

const spyTarget = () => {{
  const el = new EventTarget();
  const addCalls = [];
  const origAdd = el.addEventListener.bind(el);
  el.addEventListener = (type, listener, options, useCapture) => {{
    addCalls.push(type);
    return origAdd(type, listener, options, useCapture);
  }};
  return {{ el, addCalls }};
}};

const {{ el: fixtureEl, addCalls: fixtureAddCalls }} = spyTarget();
const {{ el: emptyEl, addCalls: emptyAddCalls }} = spyTarget();
let queryCount = 0;
const document = {{
  querySelector: () => (queryCount++ === 0 ? fixtureEl : emptyEl),
}};

{add_block}

// 1. Worked published call: ['click', 'mousedown'] registers 2 listeners
assert.deepStrictEqual(fixtureAddCalls, ['click', 'mousedown']);
fixtureEl.dispatchEvent(new Event('click'));
fixtureEl.dispatchEvent(new Event('mousedown'));
fixtureEl.dispatchEvent(new Event('keydown'));
assert.deepStrictEqual(logs, ['hello!', 'hello!']);

// 2. Published empty-array call: [] makes 0 addEventListener calls
assert.deepStrictEqual(emptyAddCalls, []);
emptyEl.dispatchEvent(new Event('click'));
emptyEl.dispatchEvent(new Event('mousedown'));
assert.deepStrictEqual(logs, ['hello!', 'hello!']);

// Helper to test 'once per entry' invariant on fresh spied EventTarget instances
const runVariation = (name, types, dispatchTypes, options) => {{
  const {{ el, addCalls }} = spyTarget();
  const calls = [];
  const typesSnapshot = [...types];
  const fn = (e) => calls.push(e.type);
  addMultipleListeners(el, types, fn, options);
  assert.deepStrictEqual(types, typesSnapshot, `${{name}}: types must not be mutated`);
  assert.strictEqual(addCalls.length, types.length, `${{name}}: expected one addEventListener call per entry`);
  assert.deepStrictEqual(addCalls, types, `${{name}}: addEventListener types must match input`);
  for (const t of dispatchTypes) el.dispatchEvent(new Event(t));
  return {{ calls, addCallCount: addCalls.length }};
}};

const variations = [
  {{
    name: 'single event type',
    types: ['click'],
    dispatch: ['click', 'mousedown'],
    expected: ['click'],
  }},
  {{
    name: 'three distinct event types',
    types: ['click', 'mousedown', 'focus'],
    dispatch: ['click', 'mousedown', 'focus', 'blur'],
    expected: ['click', 'mousedown', 'focus'],
  }},
  {{
    name: 'duplicate event type deduplicated by EventTarget',
    types: ['click', 'click'],
    dispatch: ['click'],
    expected: ['click'],
  }},
  {{
    name: 'once option fires only on first dispatch',
    types: ['click'],
    dispatch: ['click', 'click'],
    options: {{ once: true }},
    expected: ['click'],
  }},
  {{
    name: 'capture boolean option',
    types: ['keydown'],
    dispatch: ['keydown', 'keyup'],
    options: true,
    expected: ['keydown'],
  }},
  {{
    name: 'empty types boundary',
    types: [],
    dispatch: ['click', 'mousedown', 'focus'],
    expected: [],
  }},
];

const results = [
  {{
    name: 'worked published fixture (click + mousedown, ignore keydown)',
    addCallCount: fixtureAddCalls.length,
    expected: ['hello!', 'hello!'],
    actual: [...logs],
  }},
  {{
    name: 'published empty-array call ([])',
    addCallCount: emptyAddCalls.length,
    expected: [],
    actual: [],
  }},
];

for (const v of variations) {{
  const {{ calls, addCallCount }} = runVariation(v.name, v.types, v.dispatch, v.options);
  assert.deepStrictEqual(calls, v.expected, `Variation "${{v.name}}" failed`);
  results.push({{ name: v.name, types: v.types, addCallCount, dispatch: v.dispatch, expected: v.expected, actual: calls }});
}}

console.log = origLog;
console.log(JSON.stringify(results));
"""

    pos_proc = run_node(positive_script, check=True)
    results = json.loads(pos_proc.stdout.strip())

    # Negative check: confirm that a deliberate wrong expectation fails non-zero.
    negative_script = f"""import assert from 'node:assert/strict';
const logs = [];
console.log = (...args) => logs.push(args.join(' '));
const fixtureEl = new EventTarget();
const document = {{ querySelector: () => fixtureEl }};
{add_block}
fixtureEl.dispatchEvent(new Event('click'));
assert.deepStrictEqual(logs, ['wrong']);
"""
    neg_proc = run_node(negative_script, check=False)
    if neg_proc.returncode == 0:
        raise RuntimeError("Negative check unexpectedly passed on deliberate wrong expectation")

    evidence = {
        "task": "R52-T004",
        "snippet": str(SNIPPET_PATH.relative_to(REPO_ROOT)),
        "tool_versions": {
            "python": sys.version.split()[0],
            "node": get_version(["node", "--version"]),
            "npm": get_version(["npm", "--version"]),
        },
        "cases": results,
        "negative_check": {
            "expression": "fixtureEl.dispatchEvent(new Event('click'))",
            "deliberate_wrong_expected": ["wrong"],
            "exit_code": neg_proc.returncode,
            "passed_as_expected": True,
        },
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(f"R52-T004 check passed ({len(results)} cases verified, negative check failed non-zero as expected).")
    for item in results:
        print(f"  {item['name']} (addCalls={item['addCallCount']}) -> {item['actual']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
