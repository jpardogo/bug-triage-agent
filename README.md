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
   if it is real, rewrite it with a bug template, inventing nothing, and
   quote the original feedback verbatim next to the rewrite so any
   paraphrasing can be audited.
4. **Design** — if visual, propose a design in Figma following the platform
   design system and brand. *(roadmap)*
5. **Valuation agent** — estimates cost/impact and assigns it to a release.
6. **Advanced phase** — automatic PR for simple, well-scoped bugs, with
   tests and human review. **Merge is always human-only.**

## Guardrails

- Never invent facts: rewrites contain only what the reporter said plus what
  the reproduction harness actually observed.
- Audit trail: every rewrite quotes the original feedback verbatim
  (`### Original feedback (verbatim)`), checked by its own eval gate.
- Discards are proposals. A human approves them.
- Autonomy is earned with eval data, not assumed.

## MVP in this repo

| Piece | Path |
|---|---|
| Demo web app with 5 planted, reproducible bugs | `demo/index.html` |
| Triage + valuation agent (Python, zero dependencies) | `agent/triage.py` |
| Reproduction harness mirroring the demo's logic | `agent/repro.py` |
| Labelled eval dataset (28 reports) | `evals/dataset.json` |
| Eval runner with CI gates | `evals/run_evals.py` |
| Versioned PASS/FAIL rubric (v1.1.0) | `evals/RUBRIC.md` |
| Error analysis: failure modes FM-1…FM-3 | `evals/ERROR_ANALYSIS.md` |
| Agent version (currently 0.2.0) | `VERSION` |
| Version-bump check for agent changes | `evals/check_version_bump.py` |
| Eval suite in CI, one gate per check | `.github/workflows/evals.yml` *(see note below)* |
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

# Run the evals (exits non-zero if a rubric gate fails)
python3 evals/run_evals.py

# Check a PR/range bumps VERSION if it touches agent/
python3 evals/check_version_bump.py origin/main...HEAD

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
Verbatim quote:       13/13 (100%)
```

What "good" means is defined in the versioned rubric
([`evals/RUBRIC.md`](evals/RUBRIC.md), v1.1.0): PASS/FAIL criteria for
triage and rewrites, edge-case rulings, and separate CI gates per important
check — accuracy ≥ 85%, false discard rate ≤ 15%, rewrite completeness
≥ 95%, verbatim quote = 100% — run on every push and PR by the CI workflow
(`.github/workflows/evals.yml`, see the note under Versioning), one step per
gate so a regression cannot hide behind another metric improving.

The misses are the interesting part, and they are kept in the dataset on
purpose. Full open/axial coding in
[`evals/ERROR_ANALYSIS.md`](evals/ERROR_ANALYSIS.md):

- Two real bugs described without any expected keywords ("the little cross
  in the corner…", "the amount keeps going down…") were proposed for
  discard. That 14% false-discard rate is exactly why discards stay
  human-approved, and why the next step is an LLM classifier judged by
  these same evals.
- One vague "website not working since yesterday" report was force-matched
  to the past-date booking bug ("yesterday"). Keyword matching has limits;
  the evals make them visible instead of hiding them.

Failure modes: **FM-1** vocabulary gap → false discard (the dangerous one,
concentrated in exactly the non-technical reports this product serves);
**FM-2** incidental keyword → false bug; **FM-3** (watch) rewrite
faithfulness beyond completeness, once an LLM writes the rewrites.

## Versioning: agent changes must bump `VERSION`

The agent has a version number in the root [`VERSION`](VERSION) file
(currently **0.2.0**), so eval results always belong to a labelled agent
version: "89% accuracy" means agent 0.2.0, not whatever the code happened to
be that day.

The rule is enforced, not left to memory:
[`evals/check_version_bump.py`](evals/check_version_bump.py) inspects the
PR's diff and **fails if the PR touches `agent/` without also changing
`VERSION`** — and the new version must be a valid semantic version greater
than the old one. Changes outside `agent/` (docs, demo, evals, dataset)
need no bump. Bump guidance: PATCH for fixes, MINOR for behaviour or prompt
changes, MAJOR for breaking changes to the pipeline contract.

```bash
python3 evals/check_version_bump.py origin/main...HEAD
# FAIL: agent/ changed but VERSION was not bumped.  -> bump VERSION, push again
```

> **Note — one manual step to switch CI on:** the workflow file
> `.github/workflows/evals.yml` (eval gates + this version gate, one step
> each) is not included in the repo yet. The repo owner must create it
> once from the GitHub web UI: **Add file → Create new file → name it
> `.github/workflows/evals.yml`** and paste the workflow below. Until then
> the gates run locally with the commands above; after that, every push and
> PR gets its green/red marks automatically.

<details>
<summary>Workflow to paste into <code>.github/workflows/evals.yml</code></summary>

```yaml
name: Evals

on:
  push:
  pull_request:

jobs:
  evals:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: "Gate: agent changes bump VERSION"
        env:
          BASE_SHA: ${{ github.event.pull_request.base.sha || github.event.before }}
        run: python3 evals/check_version_bump.py --base "$BASE_SHA" --head HEAD

      - name: "Gate: triage accuracy >= 85%"
        if: always()
        run: python3 evals/run_evals.py --gate accuracy

      - name: "Gate: false discard rate <= 15%"
        if: always()
        run: python3 evals/run_evals.py --gate false-discard

      - name: "Gate: rewrite completeness >= 95%"
        if: always()
        run: python3 evals/run_evals.py --gate rewrite
      - name: "Gate: verbatim quote = 100%"
        if: always()
        run: python3 evals/run_evals.py --gate verbatim
```

</details>

## Roadmap

- LLM classifier behind the same eval contract; grow the labelled dataset.
- Linear/Jira/email intake adapters.
- Headless-browser reproduction against the real app instead of mirrored logic.
- Figma design proposals for visual bugs, human-approved.
- Automatic PRs for simple bugs, tests passing, human review, human merge.

## Status

MVP working end to end. Built as an applied AI product portfolio project by
[Javier Pardo de Santayana](https://github.com/jpardogo).
