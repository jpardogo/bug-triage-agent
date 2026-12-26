"""Version-bump check for the Bug Triage Agent.

Rule: any change that touches the agent itself (``agent/``) must also bump
the agent version in the root ``VERSION`` file, in the same PR/commit range.
That way every agent behaviour change is labelled with a new version number,
and the eval results can always be tied to the exact agent version that
produced them. Forgetting the bump turns this check red instead of silently
shipping an unlabelled agent change.

Changes outside ``agent/`` (docs, demo, evals, dataset) do not require a
bump. Bumping ``VERSION`` on its own is always allowed.

When git refs are available the check also validates that ``VERSION`` is a
semantic version (``MAJOR.MINOR.PATCH``) and strictly greater than the
version at the base ref. Bump guidance: PATCH for fixes, MINOR for behaviour
changes (new classification logic, prompt changes), MAJOR for breaking
changes to the pipeline contract.

Usage:
    # PR / CI: compare against the PR base
    python3 evals/check_version_bump.py --base <base-sha> --head HEAD

    # Any git range (three-dot = changes since the merge base)
    python3 evals/check_version_bump.py origin/main...HEAD

    # No git history available: feed the changed-file list instead
    git diff --name-only origin/main...HEAD | \
        python3 evals/check_version_bump.py --changed-files -

Exits 0 when the rule holds (or there is nothing to compare against, e.g.
the very first push), 1 when ``agent/`` changed without a valid bump.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_PATH = "VERSION"
AGENT_PREFIX = "agent/"
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def parse_semver(text: str) -> tuple[int, int, int] | None:
    match = SEMVER_RE.match(text.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True
    )


def changed_files_from_git(base: str, head: str) -> list[str] | None:
    """Changed paths in base...head, or None if there is no base to compare."""
    if not base or set(base) == {"0"}:
        return None  # first push / no base commit: nothing to compare against
    result = git("diff", "--name-only", f"{base}...{head}")
    if result.returncode != 0:
        print(f"FAIL: could not diff {base}...{head}:\n{result.stderr.strip()}")
        raise SystemExit(1)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def version_at(ref: str) -> tuple[int, int, int] | None:
    """VERSION contents at a git ref, or None if absent/unparseable there."""
    if not ref or set(ref) == {"0"}:
        return None
    result = git("show", f"{ref}:{VERSION_PATH}")
    if result.returncode != 0:
        return None
    return parse_semver(result.stdout)


def main() -> int:
    ap = argparse.ArgumentParser(description="Agent version-bump check")
    ap.add_argument("range", nargs="?", metavar="BASE...HEAD",
                    help="git range to inspect (default: --base/--head)")
    ap.add_argument("--base", help="base ref/sha (e.g. the PR base)")
    ap.add_argument("--head", default="HEAD", help="head ref/sha (default: HEAD)")
    ap.add_argument("--changed-files", metavar="PATH",
                    help="read changed paths from PATH ('-' for stdin) "
                         "instead of running git diff")
    args = ap.parse_args()

    base = args.base
    head = args.head
    if args.range:
        for sep in ("...", ".."):
            if sep in args.range:
                base, _, head = args.range.partition(sep)
                head = head or "HEAD"
                break
        else:
            ap.error("range must look like BASE...HEAD")

    if args.changed_files:
        text = (sys.stdin.read() if args.changed_files == "-"
                else Path(args.changed_files).read_text())
        changed = [line.strip() for line in text.splitlines() if line.strip()]
    elif base:
        changed = changed_files_from_git(base, head)
        if changed is None:
            print("SKIP: no base commit to compare against "
                  "(first push?) — version check not applicable.")
            return 0
    else:
        ap.error("give a BASE...HEAD range, --base, or --changed-files")

    agent_changes = [p for p in changed if p.startswith(AGENT_PREFIX)]
    version_changed = VERSION_PATH in changed

    if not agent_changes:
        print("PASS: no agent/ changes in this range; no version bump needed.")
        return 0

    print("Agent changes detected:")
    for path in agent_changes:
        print(f"  - {path}")

    if not version_changed:
        print("\nFAIL: agent/ changed but VERSION was not bumped.")
        print("Bump the version in the root VERSION file in this same PR "
              "(PATCH for fixes, MINOR for behaviour/prompt changes, "
              "MAJOR for breaking pipeline changes), so eval results stay "
              "tied to a labelled agent version.")
        return 1

    version_file = ROOT / VERSION_PATH
    current = parse_semver(version_file.read_text()) if version_file.exists() else None
    if current is None:
        print(f"\nFAIL: {VERSION_PATH} must contain a semantic version "
              "like 0.2.0 (MAJOR.MINOR.PATCH).")
        return 1

    previous = version_at(base) if base else None
    if previous is not None and current <= previous:
        fmt = lambda v: ".".join(str(n) for n in v)  # noqa: E731
        print(f"\nFAIL: VERSION changed but did not increase "
              f"({fmt(previous)} -> {fmt(current)}). "
              "The new agent version must be greater than the old one.")
        return 1

    print(f"\nPASS: VERSION bumped to {'.'.join(str(n) for n in current)} "
          "alongside the agent/ changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
