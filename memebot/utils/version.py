"""Is there a newer version of the bot to pull? (Ideas #147)"""

from __future__ import annotations

import functools
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


@functools.lru_cache(maxsize=1)
def code_version() -> str:
    """The short git commit this process runs (Ideas #226: stamped on every trade), or "unknown"."""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, timeout=5, capture_output=True,
                             text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    try:   # no git program: read the checkout directly
        head = (REPO / ".git" / "HEAD").read_text().strip()
        if head.startswith("ref:"):
            head = (REPO / ".git" / head.split(" ", 1)[1].strip()).read_text().strip()
        return head[:7] or "unknown"
    except OSError:
        return "unknown"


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
    return (f"{behind} update(s) available: send /update on Telegram, or run `git pull` and then "
            f"`memebot restart`.")


def _git(*args: str, timeout_s: float = 60.0) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    out = subprocess.run(["git", *args], cwd=REPO, env=env, timeout=timeout_s, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip().splitlines()[-1] if (out.stderr or out.stdout).strip()
                           else f"git {args[0]} failed")
    return out.stdout.strip()


def pending_commits(limit: int = 8) -> list[str]:
    """Subjects of the commits `git pull` would bring in (after a fetch), newest first."""
    _git("fetch", "--quiet")
    out = _git("log", "--format=%h %s", f"-{limit}", "HEAD..@{u}")
    return [x for x in out.splitlines() if x.strip()]


@dataclass
class PullResult:
    ok: bool
    message: str
    old: str = ""
    new: str = ""
    deps_changed: bool = False


def pull_update() -> PullResult:
    """`git pull --ff-only`: only ever moves forward to the remote branch. Local edits to tracked files, or a
    branch that has diverged, are left alone and reported instead (nothing is merged or thrown away)."""
    if not (REPO / ".git").exists():
        return PullResult(False, "this copy of the bot isn't a git checkout, so it can't update itself")
    try:
        if _git("status", "--porcelain", "--untracked-files=no"):
            return PullResult(False, "files of the bot were edited on this PC; update by hand (git status shows them)")
        old = _git("rev-parse", "--short", "HEAD")
        _git("pull", "--ff-only", "--quiet", timeout_s=120.0)
        new = _git("rev-parse", "--short", "HEAD")
        deps = old != new and "pyproject.toml" in _git("diff", "--name-only", old, new).splitlines()
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        return PullResult(False, f"git pull failed: {exc}")
    if old == new:
        return PullResult(True, "already up to date", old, new)
    return PullResult(True, f"updated {old} -> {new}", old, new, deps)


def install_deps(timeout_s: float = 600.0) -> str | None:
    """Re-install the package after pyproject.toml changed (new libraries). Returns an error, or None."""
    import sys

    try:
        out = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-e", ".[all]"], cwd=REPO,
                             timeout=timeout_s, capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    if out.returncode != 0:
        return (out.stderr.strip().splitlines() or ["pip failed"])[-1]
    return check_install()


def check_install() -> str | None:
    """Can Python find the bot from outside its folder (as the `memebot` command does)? On Windows, pip rewriting
    memebot.exe while it runs can leave the package uninstalled. The bot itself keeps working (the supervisor
    starts it with `python -m memebot` from this folder); only the `memebot` command breaks."""
    import sys
    import tempfile

    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run([sys.executable, "-c", "import memebot"], cwd=tmp, timeout=60,
                                 capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    if out.returncode == 0:
        return None
    return ("the install broke (No module named 'memebot'); the bot keeps running, but on the PC stop it and run "
            "pip install -e \".[all,dev]\" (until then use `python -m memebot ...` from the bot's folder)")
