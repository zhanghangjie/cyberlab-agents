#!/usr/bin/env python3
"""Proposed PreToolUse/PostToolUse hook: warn or block at 80% diff budget.

NOT ENABLED. This file is inert until a human adds a hooks entry to
.claude/settings.json (see README.md). It cannot undo a write; use it only
as defense-in-depth behind staged agent calls.

Environment:
  CYBERLAB_DIFF_BASE    git ref used as diff base (default: origin/main)
  CYBERLAB_DIFF_BUDGET  changed-line budget; <=0 disables the check
"""
from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    raw_budget = os.environ.get("CYBERLAB_DIFF_BUDGET", "0").strip()
    try:
        budget = int(raw_budget)
    except ValueError:
        print("diff-budget: CYBERLAB_DIFF_BUDGET must be an integer", file=sys.stderr)
        return 2
    if budget <= 0:
        return 0

    base = os.environ.get("CYBERLAB_DIFF_BASE", "origin/main").strip() or "origin/main"
    try:
        completed = subprocess.run(
            ["git", "diff", "--numstat", base],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"diff-budget: cannot compute diff against {base!r}: {exc}", file=sys.stderr)
        return 2

    changed = 0
    for line in completed.stdout.splitlines():
        fields = line.split("\t", 2)
        if len(fields) < 3:
            continue
        try:
            changed += int(fields[0]) + int(fields[1])
        except ValueError:
            continue

    threshold = budget * 80 // 100
    if changed >= threshold:
        print(
            f"diff-budget: {changed}/{budget} changed lines reached 80% "
            f"({threshold}); stop and report before further edits",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
