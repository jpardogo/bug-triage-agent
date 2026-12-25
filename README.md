# Bug Triage Agent

AI agent pipeline that turns messy, non-technical bug reports into engineering-ready issues.

## Problem
Employees and customers report issues without technical knowledge or reporting structure. Teams waste time interpreting, reproducing and discarding noise.

## Pipeline
1. Intake: issues from GitHub, Linear, Jira or email with a simple template.
2. Triage agent: interprets the report and tries to reproduce it in the app/web.
3. Decision: if it is not a real problem, discard with a reason. If it is real, rewrite it with a bug template, inventing nothing.
4. Design: if visual, propose a design in Figma following the platform design system and brand.
5. Valuation agent: estimates cost/impact and assigns it to a release.
6. Advanced phase: automatic PR for simple, well-scoped bugs, with tests and human review. Merge is always human-only.

## Guardrails
- Never invent facts not present in the report or reproduction.
- Human-in-the-loop for discards, design proposals and merges.
- Autonomy is earned with eval data, not assumed.

## Evals
- Triage precision on a labelled dataset of good/bad reports.
- False discard rate.
- Rewrite quality against the bug template.

## MVP
GitHub Issues intake, demo web app, triage + rewrite + evals. Then Linear/Jira/email, Figma proposals and PRs.

## Status
In progress. Built as an applied AI product portfolio project.
