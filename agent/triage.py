"""Bug Triage Agent — MVP.

Pipeline
--------
1. Intake      : reports from a local dataset (default) or the GitHub API.
2. Triage      : interpret a non-technical report and try to reproduce it
                 against the demo app's known behaviour (agent/repro.py).
3. Decision    : real bug  -> rewrite with the bug template, inventing nothing.
                 noise     -> propose discard with a reason (human approves).
4. Valuation   : second agent estimates cost/impact and assigns a release.

Guardrails
----------
- Never invent facts: the rewrite only contains what the reporter said plus
  what the reproduction harness actually observed.
- Audit trail: every rewrite quotes the original feedback verbatim, so a
  reader can see exactly what was paraphrased away.
- Discards are *proposals*. A human approves them (human-in-the-loop).
- Merge is always human-only; this agent never merges anything.

The classifier is rule-based in the MVP so it runs anywhere with zero
dependencies and its decisions are fully auditable. `classify()` is the seam
where an LLM backend plugs in later; the evals in evals/ are the contract it
must keep passing before it earns more autonomy.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from repro import BUG_REGISTRY, reproduce  # noqa: E402

# --------------------------------------------------------------------------
# Intake
# --------------------------------------------------------------------------

@dataclass
class Report:
    id: str
    title: str
    body: str
    source: str = "local"


def load_local(path: str) -> list[Report]:
    data = json.loads(Path(path).read_text())
    return [Report(id=str(r["id"]), title=r["title"], body=r["body"]) for r in data]


def load_github(owner: str, repo: str) -> list[Report]:
    """Read open issues from GitHub. Uses GITHUB_TOKEN if present (optional
    for public repos). Same Report shape as local mode, so the rest of the
    pipeline does not care where a report came from. Linear/Jira/email
    intake adapters follow this exact pattern."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{owner}/{repo}/issues?state=open&per_page=100",
        headers={"Accept": "application/vnd.github+json"},
    )
    if token := os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as resp:  # noqa: S310 - fixed GitHub host
        issues = json.loads(resp.read())
    return [
        Report(id=str(i["number"]), title=i["title"], body=i.get("body") or "",
               source="github")
        for i in issues if "pull_request" not in i
    ]


# --------------------------------------------------------------------------
# Triage agent
# --------------------------------------------------------------------------

# Signals that a report is not a bug at all. Checked before bug matching so
# e.g. "can you add PayPal?" is never force-matched to a planted bug.
NOISE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(feature request|can you add|could you add|would be nice|please add|"
     r"suggestion|i wish|add support for)\b", "feature request, not a bug"),
    (r"\b(how do i|how can i|where is|where can i|question)\b",
     "support question, not a bug"),
    (r"\b(works as intended|by design|expected behaviou?r)\b",
     "works as intended"),
    (r"\b(spam|buy now|free money|crypto giveaway|seo services)\b", "spam"),
]

# A report with almost no information cannot be reproduced or rewritten
# without inventing facts, so it goes back to the reporter instead.
MIN_WORDS = 6


@dataclass
class TriageResult:
    report: Report
    verdict: str                      # "bug" | "noise" | "needs-info"
    bug_id: str | None = None
    reason: str = ""
    reproduced: bool = False
    evidence: str = ""
    rewrite: str = ""
    valuation: dict = field(default_factory=dict)


def classify(report: Report) -> TriageResult:
    text = f"{report.title} {report.body}".lower()

    for pattern, reason in NOISE_PATTERNS:
        if re.search(pattern, text):
            return TriageResult(report, "noise", reason=reason)

    if len(text.split()) < MIN_WORDS:
        return TriageResult(
            report, "needs-info",
            reason="report has too little information to reproduce; "
                   "ask the reporter what they did and what happened",
        )

    # Match against known app behaviour, then actually reproduce it.
    best, best_score = None, 0
    for bug in BUG_REGISTRY:
        score = sum(1 for kw in bug["keywords"] if kw in text)
        if score > best_score:
            best, best_score = bug, score

    if best is None or best_score == 0:
        return TriageResult(
            report, "noise",
            reason="could not reproduce any known failure from this report; "
                   "propose discard pending human approval",
        )

    ok, evidence = reproduce(best["id"])
    if not ok:
        return TriageResult(
            report, "noise", bug_id=best["id"], evidence=evidence,
            reason="matched a known area but the failure no longer reproduces",
        )

    result = TriageResult(report, "bug", bug_id=best["id"],
                          reproduced=True, evidence=evidence)
    result.rewrite = rewrite(report, best, evidence)
    result.valuation = valuate(best)
    return result


def _verbatim_quote(report: Report) -> str:
    """Original feedback as a Markdown blockquote, word for word.

    Title and body are quoted exactly as received (every line prefixed
    with "> "), never edited, trimmed or paraphrased, so the rewrite can
    be audited against what the reporter actually said."""
    lines = [report.title, "", *report.body.splitlines()]
    return "\n".join(f"> {line}" if line else ">" for line in lines)


def rewrite(report: Report, bug: dict, evidence: str) -> str:
    """Rewrite with the bug template. Only reporter facts + observed
    evidence; anything unknown is marked as such, never invented. The
    original feedback is quoted verbatim next to the rewrite."""
    return f"""## Bug: {bug['title']}

**Area:** {bug['area']}
**Severity:** {bug['severity']}

### Original feedback (verbatim)
{_verbatim_quote(report)}

### Steps to reproduce (verified by triage agent)
{chr(10).join(f'{i}. {s}' for i, s in enumerate(bug['steps'], 1))}

### Expected behaviour
{bug['expected']}

### Actual behaviour
{bug['actual']}

### Reproduction evidence
{evidence}
"""


# --------------------------------------------------------------------------
# Valuation agent
# --------------------------------------------------------------------------

def valuate(bug: dict) -> dict:
    """Estimate cost/impact and assign a release. Deterministic in the MVP;
    an LLM estimator plugs in here, judged by the same evals."""
    cost = {"S": "0.5 day", "M": "1-2 days", "L": "3-5 days"}[bug["size"]]
    release = {"critical": "hotfix", "high": "next release",
               "medium": "next release", "low": "backlog"}[bug["severity"]]
    return {"estimated_cost": cost, "impact": bug["severity"],
            "assigned_release": release}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Bug Triage Agent")
    ap.add_argument("--dataset", default="evals/dataset.json",
                    help="local JSON dataset of reports")
    ap.add_argument("--github", metavar="OWNER/REPO",
                    help="read open issues from GitHub instead")
    args = ap.parse_args()

    reports = (load_github(*args.github.split("/")) if args.github
               else load_local(args.dataset))

    for report in reports:
        r = classify(report)
        print(f"\n=== #{report.id} [{r.verdict}] {report.title}")
        if r.verdict == "bug":
            print(r.rewrite)
            print("Valuation:", json.dumps(r.valuation))
        else:
            print(f"Proposed action: {r.verdict} — {r.reason}")
            print("(human approval required before discarding)")


if __name__ == "__main__":
    main()
