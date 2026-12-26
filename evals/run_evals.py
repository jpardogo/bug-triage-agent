"""Evals for the Bug Triage Agent.

Runs the agent over a labelled dataset of non-technical reports and measures:
- triage accuracy        : verdict matches the human label
- bug precision / recall : of reports called bugs, how many really are;
                           of real bugs, how many were caught
- false discard rate     : real bugs wrongly proposed for discard
                           (the dangerous error — hence human-in-the-loop)
- rewrite completeness   : required template sections present in rewrites
- verbatim quote         : original title + body quoted word for word in
                           the rewrite, so paraphrasing can be audited

Autonomy rule: the agent only earns more autonomy (e.g. auto-discarding
noise) when these numbers stay above agreed thresholds on a growing dataset.
Until then, discards are proposals a human approves, and merge is human-only.

Gates (rubric v1.1.0, evals/RUBRIC.md) — one gate per important check, so a
regression in one cannot hide behind another metric improving:
- triage accuracy        >= 85%  (baseline 89%)
- false discard rate     <= 15%  (baseline 14%)
- rewrite completeness   >= 95%  (baseline 100%)
- verbatim quote         =  100%  (audit trail; no exceptions)
Exits non-zero if a selected gate fails. CI runs each gate as its own step
(.github/workflows/evals.yml).

Usage: python3 evals/run_evals.py [--gate accuracy|false-discard|rewrite|verbatim|all]
                                   [--no-gates]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))
from triage import Report, classify  # noqa: E402

REQUIRED_SECTIONS = ["## Bug:", "### Original feedback (verbatim)",
                     "### Steps to reproduce", "### Expected behaviour",
                     "### Actual behaviour", "### Reproduction evidence"]


GATES = {
    "accuracy": ("Triage accuracy", ">=", 0.85),
    "false-discard": ("False discard rate", "<=", 0.15),
    "rewrite": ("Rewrite completeness", ">=", 0.95),
    "verbatim": ("Verbatim quote", ">=", 1.00),
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Bug Triage Agent evals")
    ap.add_argument("--gate", choices=[*GATES, "all"], default="all",
                    help="enforce only this gate (default: all)")
    ap.add_argument("--no-gates", action="store_true",
                    help="report metrics without failing on gates")
    args = ap.parse_args()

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
    # Verbatim audit trail: original title and every body line must appear
    # word for word in the rewrite (blockquote prefixes aside).
    def quotes_verbatim(row, r) -> bool:
        lines = [row["title"], *row["body"].splitlines()]
        return bool(r.rewrite) and all(
            line in r.rewrite for line in lines if line.strip())
    verbatim = sum(1 for row, r in called_bug if quotes_verbatim(row, r))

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
    print(f"Verbatim quote:       {pct(verbatim, len(called_bug))}")

    misses = [(row, r) for row, r in results if r.verdict != row["label"]]
    if misses:
        print("\nMisses:")
        for row, r in misses:
            print(f"  #{row['id']} labelled {row['label']}, "
                  f"agent said {r.verdict} — {row['title']}")

    values = {
        "accuracy": correct / len(dataset) if dataset else 0.0,
        "false-discard": false_discards / len(bugs) if bugs else 0.0,
        "rewrite": complete / len(rewrites) if rewrites else 0.0,
        "verbatim": verbatim / len(called_bug) if called_bug else 0.0,
    }
    selected = list(GATES) if args.gate == "all" else [args.gate]
    print("\nGates (rubric v1.1.0):")
    failed = []
    for name in selected:
        label, op, threshold = GATES[name]
        value = values[name]
        ok = value >= threshold if op == ">=" else value <= threshold
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}: "
              f"{100 * value:.0f}% (gate {op} {100 * threshold:.0f}%)")
        if not ok:
            failed.append(name)
    if failed and not args.no_gates:
        print(f"\nEval gate(s) failed: {', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
