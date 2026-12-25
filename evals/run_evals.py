"""Evals for the Bug Triage Agent.

Runs the agent over a labelled dataset of non-technical reports and measures:
- triage accuracy        : verdict matches the human label
- bug precision / recall : of reports called bugs, how many really are;
                           of real bugs, how many were caught
- false discard rate     : real bugs wrongly proposed for discard
                           (the dangerous error — hence human-in-the-loop)
- rewrite completeness   : required template sections present in rewrites

Autonomy rule: the agent only earns more autonomy (e.g. auto-discarding
noise) when these numbers stay above agreed thresholds on a growing dataset.
Until then, discards are proposals a human approves, and merge is human-only.

Usage: python3 evals/run_evals.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))
from triage import Report, classify  # noqa: E402

REQUIRED_SECTIONS = ["## Bug:", "### What the reporter said",
                     "### Steps to reproduce", "### Expected behaviour",
                     "### Actual behaviour", "### Reproduction evidence"]


def main() -> int:
    dataset = json.loads((ROOT / "evals" / "dataset.json").read_text())
    results = []
    for row in dataset:
        r = classify(Report(id=str(row["id"]), title=row["title"],
                            body=row["body"]))
        results.append((row, r))

    correct = sum(1 for row, r in results if r.verdict == row["label"])
    bugs = [(row, r) for row, r in results if row["label"] == "bug"]
    called_bug = [(row, r) for row, r in results if r.verdict == "bug"]
    true_pos = sum(1 for row, r in called_bug if row["label"] == "bug"
                   and r.bug_id == row.get("bug_id"))
    false_discards = sum(1 for row, r in bugs if r.verdict == "noise")
    rewrites = [r.rewrite for _, r in called_bug if r.rewrite]
    complete = sum(1 for w in rewrites
                   if all(s in w for s in REQUIRED_SECTIONS))

    def pct(n: int, d: int) -> str:
        return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "n/a"

    print(f"Dataset: {len(dataset)} labelled reports "
          f"({len(bugs)} bugs, "
          f"{sum(1 for r in dataset if r['label'] == 'noise')} noise, "
          f"{sum(1 for r in dataset if r['label'] == 'needs-info')} needs-info)")
    print(f"Triage accuracy:      {pct(correct, len(dataset))}")
    print(f"Bug precision:        {pct(true_pos, len(called_bug))}")
    print(f"Bug recall:           {pct(true_pos, len(bugs))}")
    print(f"False discard rate:   {pct(false_discards, len(bugs))}")
    print(f"Rewrite completeness: {pct(complete, len(rewrites))}")

    misses = [(row, r) for row, r in results if r.verdict != row["label"]]
    if misses:
        print("\nMisses:")
        for row, r in misses:
            print(f"  #{row['id']} labelled {row['label']}, "
                  f"agent said {r.verdict} — {row['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
