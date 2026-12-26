# Eval Rubric — Bug Triage Agent

**Version:** 1.1.0
**Date:** 2026-12-26
**Applies to:** `evals/dataset.json`, `evals/run_evals.py`, and any classifier
backend behind `classify()` in `agent/triage.py` (rule-based today, LLM next).

This rubric is the definition of "good" for the triage pipeline. Metrics in
`run_evals.py` are only meaningful against these definitions; when the
definition changes, bump the version here and note why in the changelog.
Inspired by the error-analysis-first approach in
[AI Evals: Full Course](https://medium.com/data-science-collective/ai-evals-full-course-31e9974ed20c):
measure what matters, not what is easy.

## 1. Triage verdict

Each report gets exactly one verdict. The human label in the dataset is the
reference; the agent's verdict is compared against it.

### `bug` — PASS criteria

- The report describes behaviour that is actually broken in the app, **and**
- the failure can be reproduced (evidence from `agent/repro.py`), **and**
- the matched `bug_id` is the bug the reporter actually hit.

FAIL if any of these is missing. Calling something a bug because a keyword
matched, without reproduction evidence, is a FAIL (see failure mode FM-2 in
`ERROR_ANALYSIS.md`).

### `noise` — PASS criteria

- The report is not a defect: feature request, support question, spam, or
  works-as-intended, **and**
- discarding it loses no real defect report.

FAIL if a real bug is labelled `noise`. This is a **false discard**, the most
dangerous error in the pipeline: a real user problem silently disappears.
That is why discards are proposals a human approves, and why the false
discard rate has its own CI gate.

### `needs-info` — PASS criteria

- The report does not contain enough information to reproduce or rewrite
  without inventing facts (no area, no action, no observed behaviour), **and**
- the correct next step is asking the reporter, not guessing.

FAIL if the agent guesses a bug from a vague report (false bug) or discards a
vague-but-real report as noise instead of asking.

## 2. Rewrite quality

A rewrite is produced only for `bug` verdicts. PASS requires **all** of:

- All template sections present: `## Bug:`,
  `### Original feedback (verbatim)`, `### Steps to reproduce`,
  `### Expected behaviour`, `### Actual behaviour`,
  `### Reproduction evidence`
  (checked automatically as rewrite completeness).
- **Verbatim audit trail.** The original title and body are quoted word for
  word under `### Original feedback (verbatim)`, unedited, so a reader can
  audit what the rewrite paraphrased away (checked automatically; gate
  = 100%, no exceptions).
- **No invented facts.** Every claim traces to what the reporter said or to
  reproduction evidence actually observed. Unknowns are marked unknown.
- Steps to reproduce are the verified steps, not a paraphrase of the
  reporter's guess.
- Expected vs. actual behaviour are stated separately and concretely.

FAIL examples: adding a browser/device the reporter never mentioned;
stating a severity rationale with no evidence; merging two different bugs
into one rewrite.

## 3. Edge cases (explicit rulings)

| Case | Ruling |
|---|---|
| Real bug described without technical vocabulary ("the little cross does nothing") | `bug`. Vocabulary is not required; reproduction is. |
| Vague report with an incidental keyword ("not working since yesterday") | `needs-info`. A keyword is not evidence. |
| Feature request that mentions a broken-sounding area ("add PayPal, checkout is useless without it") | `noise` (feature request), unless it also describes a reproducible defect. |
| Very short report ("It doesn't work.") | `needs-info`, never `noise`. Short ≠ worthless. |
| Spam / marketing | `noise`. |
| Bug that matched an area but no longer reproduces | `noise` proposal with reason, human approves; note the matched area. |
| Two bugs in one report | Out of scope for rubric v1; label by the first reproducible defect and note it in error analysis. |

## 4. Examples

- ✅ PASS (`bug`): "I typed SHOES in the search box and it says no results,
  but I can see shoes on the page." → reproduced case-sensitive search,
  rewritten with evidence. (Dataset #1)
- ✅ PASS (`noise`): "Can you add PayPal as a payment option?" → feature
  request, proposed discard. (Dataset #13)
- ✅ PASS (`needs-info`): "It doesn't work." → ask the reporter. (#21)
- ❌ FAIL (false discard): "I pressed the little cross in the corner of the
  box that popped up and nothing happened." → real modal bug proposed for
  discard. (#25, FM-1)
- ❌ FAIL (false bug): "The website is not working properly since
  yesterday." → force-matched to past-date booking on "yesterday". (#28, FM-2)

## 5. Gates (enforced in CI)

Separate gate per important check, so one regression cannot hide behind
another metric improving. Thresholds are set just inside the current
baseline (89% / 14% / 100% / 100%) so CI catches regressions without demanding
perfection from a 28-report dataset:

| Gate | Threshold | Baseline (2026-12-26) |
|---|---|---|
| Triage accuracy | ≥ 85% | 89% (25/28) |
| False discard rate | ≤ 15% | 14% (2/14) |
| Rewrite completeness | ≥ 95% | 100% (13/13) |
| Verbatim quote | = 100% | 100% (13/13) |

Tightening a threshold is a rubric change: bump the version and record the
new baseline. Loosening one requires a written reason in the changelog —
never silently to make CI green.

## 6. Labelling protocol

- Labels are human judgements against this rubric, not agent output.
- When a second labeller is available, both label the same reports
  independently and Cohen's kappa is reported (≥ 0.6 acceptable, ≥ 0.8
  strong). Disagreements become new edge-case rulings in section 3.
- New failure modes found in production or in evals go into
  `ERROR_ANALYSIS.md` first (open coding), then get grouped (axial coding),
  then — only if they change what "good" means — into this rubric.

## Changelog

- **1.1.0 (2026-12-26):** Rewrites must quote the original feedback
  verbatim as an audit trail; new verbatim-quote gate at 100%.
- **1.0.0 (2026-12-26):** First versioned rubric. Triage + rewrite PASS/FAIL
  criteria, edge-case rulings from the current dataset's misses, CI gates.
