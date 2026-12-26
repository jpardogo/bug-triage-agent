# Error Analysis — Bug Triage Agent

**Date:** 2026-12-26 · **Dataset:** 28 labelled reports · **Rubric:** v1.0.0
**Baseline:** accuracy 25/28 (89%), bug precision 12/13 (92%),
bug recall 12/14 (86%), false discard rate 2/14 (14%),
rewrite completeness 13/13 (100%).

Method, following the error-analysis-first approach: run realistic reports,
save the full trace, label failures with **open coding** (what went wrong, in
plain words), then **axial coding** (group into failure modes). Skipping this
means measuring what's easy, not what matters.

## Open coding: the 3 misses

| # | Report | Label | Agent said | Open code |
|---|---|---|---|---|
| 25 | "Little cross does nothing" — pressed the little cross in the corner of the pop-up box, nothing happened, had to refresh | `bug` (modal-close-broken) | `noise` | Real bug described in everyday words; no keyword from the registry ("modal", "help", "close", "X button") appears. "Cross", "pop-up box", "refresh" carry the meaning. |
| 26 | "Amount keeps going down" — amount to pay drops every time the apply button is pressed with a voucher | `bug` (discount-reusable) | `noise` | Real bug paraphrased without registry keywords ("discount", "code", "coupon"). "Voucher", "amount keeps going down", "apply button" carry the meaning. |
| 28 | "Website not working" — not working properly since yesterday, please fix ASAP | `needs-info` | `bug` (past-date-booking) | Vague report force-matched on the incidental keyword "yesterday". No area, no action, no observed behaviour — but long enough to pass the minimum-words check. |

No rewrite failures: every rewrite produced contained all template sections
and only reporter facts + reproduction evidence (13/13).

## Axial coding: failure modes

### FM-1 — Vocabulary gap → false discard (2/3 misses, the dangerous one)

Real bugs written the way non-technical users actually write — everyday
words, no product vocabulary — match no keyword and get proposed for
discard. This is the exact population the product exists for, so FM-1 is
not an edge case; it is the core risk. It accounts for the entire 14%
false discard rate.

- **Mitigation today:** discards are proposals; a human approves. The false
  discard rate has its own CI gate (≤ 15%, rubric v1.0.0).
- **Fix path:** LLM classifier behind `classify()` that understands
  paraphrase, judged by this same dataset plus new paraphrased cases.
  Adding more keywords ("cross", "voucher") would overfit these two
  examples and teach the eval nothing.
- **Dataset action:** keep #25/#26 permanently as regression cases; add
  more paraphrased bugs for the other three planted bugs so FM-1 coverage
  is not limited to modal/discount.

### FM-2 — Incidental keyword → false bug (1/3 misses)

A vague report containing one registry keyword by coincidence gets
force-matched to a specific bug, complete with a confident rewrite the
reporter never described. This violates the no-invented-facts guardrail in
spirit: the rewrite is well-formed but about the wrong problem.

- **Mitigation today:** reproduction evidence is required, but the harness
  reproduces the *matched* bug, not the reporter's actual problem — so it
  cannot catch a wrong match.
- **Fix path:** require a minimum match strength / information density
  before a `bug` verdict (e.g. area + action + observed behaviour, per the
  rubric's `needs-info` criteria), or an LLM judge checking "does this
  report actually describe this bug?" before rewriting.
- **Dataset action:** keep #28; add vague reports containing incidental
  keywords for other areas ("searching for answers since yesterday…").

### FM-3 — (Watch) Rewrite quality beyond completeness

Completeness is 100%, but that only checks sections exist. It does not
check faithfulness (no invented facts) beyond construction. As soon as an
LLM writes rewrites, FM-3 becomes real: fluent, complete, subtly invented.

- **Fix path:** LLM-as-judge aligned against human labels (measure TPR/TNR,
  watch position bias), or reference comparisons against the reporter's
  words. Cheapest first: code checks → reference comparison → LLM judge.

## What this analysis changes

1. **Autonomy stays where it is.** A 14% false discard rate, concentrated
   in exactly the non-technical reports the product serves, means discards
   remain human-approved. Autonomy is earned with eval data.
2. **Next step is the LLM classifier**, evaluated on FM-1/FM-2 cases first,
   not on aggregate accuracy. A model that raises accuracy by fixing easy
   cases while keeping FM-1 is not progress.
3. **Gates are separate** (accuracy / false discard / rewrite) so fixing
   FM-2 by calling more things `needs-info` cannot silently worsen FM-1.
4. **Dataset growth is targeted:** paraphrased bugs (FM-1) and
   keyword-bearing vague reports (FM-2), labelled against rubric v1.0.0.

## Trace log

```
Dataset: 28 labelled reports (14 bugs, 9 noise, 5 needs-info)
Triage accuracy:      25/28 (89%)
Bug precision:        12/13 (92%)
Bug recall:           12/14 (86%)
False discard rate:   2/14 (14%)
Rewrite completeness: 13/13 (100%)

Misses:
  #25 labelled bug, agent said noise — Little cross does nothing
  #26 labelled bug, agent said noise — Amount keeps going down
  #28 labelled needs-info, agent said bug — Website not working
```
