"""Is there a newer version of the bot to pull? (Ideas #147)"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def commits_behind(timeout_s: float = 15.0) -> int | None:
    """How many commits the checked-out branch is behind its remote, or None if that can't be told
    (not a git checkout, no network, no upstream). Never prompts for a login."""
    if not (REPO / ".git").exists():
        return None
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        subprocess.run(["git", "fetch", "--quiet"], cwd=REPO, env=env, timeout=timeout_s,
                       capture_output=True, check=True)
        out = subprocess.run(["git", "rev-list", "--count", "HEAD..@{u}"], cwd=REPO, env=env, timeout=timeout_s,
                             capture_output=True, text=True, check=True)
        return int(out.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def update_line(behind: int | None) -> str | None:
    if not behind:
        return None
    return f"{behind} update(s) available: stop the bot, run `git pull`, then start it again."
