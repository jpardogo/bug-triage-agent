# Bug Triage Agent

AI agent pipeline that turns messy, non-technical bug reports into
engineering-ready issues — with evals, guardrails and human-in-the-loop.

## Problem

Employees and customers report issues without technical knowledge or
reporting structure. Teams waste time interpreting, reproducing and
discarding noise.

## Pipeline

1. **Intake** — issues from GitHub (Linear/Jira/email adapters follow the
   same pattern) using a plain-words template
   (`.github/ISSUE_TEMPLATE/bug-report.yml`).
2. **Triage agent** — interprets the report and tries to reproduce it
   against the app (`agent/repro.py`).
3. **Decision** — if it is not a real problem, propose discard with a reason;
   if it is real, rewrite it with a bug template, inventing nothing.
4. **Design** — if visual, propose a design in Figma following the platform
   design system and brand. *(roadmap)*
5. **Valuation agent** — estimates cost/impact and assigns it to a release.
6. **Advanced phase** — automatic PR for simple, well-scoped bugs, with
   tests and human review. **Merge is always human-only.**

## Guardrails

- Never invent facts: rewrites contain only what the reporter said plus what
  the reproduction harness actually observed.
- Discards are proposals. A human approves them.
- Autonomy is earned with eval data, not assumed.

## MVP in this repo

| Piece | Path |
|---|---|
| Demo web app with 5 planted, reproducible bugs | `demo/index.html` |
| Triage + valuation agent (Python, zero dependencies) | `agent/triage.py` |
| Reproduction harness mirroring the demo's logic | `agent/repro.py` |
| Labelled eval dataset (28 reports) | `evals/dataset.json` |
| Eval runner | `evals/run_evals.py` |
| Plain-words GitHub issue template | `.github/ISSUE_TEMPLATE/` |

The planted bugs: case-sensitive search, reusable discount code, booking
appointments in the past, newsletter accepting invalid emails, and a help
modal that cannot be closed.

The classifier is rule-based in the MVP so it runs anywhere and every
decision is auditable. `classify()` in `agent/triage.py` is the seam where
an LLM backend plugs in; the evals are the contract it must keep passing.

## Run it

```bash
# Triage the example dataset
python3 agent/triage.py --dataset evals/dataset.json

# Triage real open issues from GitHub (GITHUB_TOKEN optional for public repos)
python3 agent/triage.py --github jpardogo/bug-triage-agent

# Run the evals
python3 evals/run_evals.py

# Try the demo app: open demo/index.html in a browser
```

## Eval results (MVP, rule-based classifier)

```
Dataset: 28 labelled reports (14 bugs, 9 noise, 5 needs-info)
Triage accuracy:      25/28 (89%)
Bug precision:        12/13 (92%)
Bug recall:           12/14 (86%)
False discard rate:   2/14 (14%)
Rewrite completeness: 13/13 (100%)
```

The misses are the interesting part, and they are kept in the dataset on
purpose:

- Two real bugs described without any expected keywords ("the little cross
  in the corner…", "the amount keeps going down…") were proposed for
  discard. That 14% false-discard rate is exactly why discards stay
  human-approved, and why the next step is an LLM classifier judged by
  these same evals.
- One vague "website not working since yesterday" report was force-matched
  to the past-date booking bug ("yesterday"). Keyword matching has limits;
  the evals make them visible instead of hiding them.

## Roadmap

- LLM classifier behind the same eval contract; grow the labelled dataset.
- Linear/Jira/email intake adapters.
- Headless-browser reproduction against the real app instead of mirrored logic.
- Figma design proposals for visual bugs, human-approved.
- Automatic PRs for simple bugs, tests passing, human review, human merge.

## Status

MVP working end to end. Built as an applied AI product portfolio project by
[Javier Pardo de Santayana](https://github.com/jpardogo).
