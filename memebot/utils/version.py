"""Is there a newer version of the bot to pull? (Ideas #147)"""

from __future__ import annotations

import functools
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# git, pip and the build scripts pip runs never get these (everything else, e.g. PATH and proxies, passes)
SECRET_ENV = ("MEMEBOT_WALLET_PRIVATE_KEY", "MEMEBOT_WALLET_KEYPAIR_PATH", "TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY",
              "EMAIL_APP_PASSWORD", "JUPITER_API_KEY", "HELIUS_API_KEY", "PUMPPORTAL_API_KEY", "RUGCHECK_API_KEY",
              "HEARTBEAT_URL", "MEMEBOT_TOTP_SECRET")
RISKY = ("pyproject.toml", "requirements.lock", "setup.py", "setup.cfg", ".gitattributes")   # run code at install/start
KEY_ENV = ("MEMEBOT_WALLET_PRIVATE_KEY", "MEMEBOT_WALLET_KEYPAIR_PATH")
LOCK = "requirements.lock"   # the exact libraries, with their files' hashes (built from pyproject.toml, see its top)


def wallet_key_on_this_pc() -> bool:
    """Whether a wallet key is set up here (.env). New code can read it in paper mode too: the mode decides whether
    the bot signs, not whether the key is on the disk (the Oct 26 security review)."""
    return any((os.getenv(k) or "").strip() for k in KEY_ENV)


def _env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SECRET_ENV}
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    return env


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


@functools.lru_cache(maxsize=64)
def describe_commit(short: str) -> str | None:
    """'Oct 10: Hybrid exit on by default' for a commit hash this checkout knows (the report's by-version lines), or
    None (an unknown hash, or no git)."""
    if not short or not all(c in "0123456789abcdef" for c in short):
        return None
    try:
        out = subprocess.run(["git", "log", "-1", "--date=format:%b %d", "--format=%cd: %s", short], cwd=REPO,
                             timeout=5, capture_output=True, text=True, env=_env())
    except (OSError, subprocess.SubprocessError):
        return None
    text = out.stdout.strip() if out.returncode == 0 else ""
    return (text[:77] + "...") if len(text) > 80 else text or None


def installed_commit(timeout_s: float = 10.0) -> str | None:
    """Nov 29 (the owner's doctor said "up to date" and printed no void note the code would print): the commit this
    checkout runs, as ids only: 'a1b2c3d, Nov 26', with the branch it is checked against and how many of its tracked
    files are changed here when there are any ('a1b2c3d, Nov 26; tracks origin/x; 2 files changed here'). None
    without git."""
    if not (REPO / ".git").exists():
        return None
    env = _env()

    def git(*args: str) -> str:
        try:
            out = subprocess.run(["git", *args], cwd=REPO, env=env, timeout=timeout_s, capture_output=True, text=True)
        except (OSError, subprocess.SubprocessError):
            return ""
        return out.stdout.strip() if out.returncode == 0 else ""

    head = git("log", "-1", "--date=format:%b %d", "--format=%h, %cd", "HEAD")
    if not head:
        return None
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    changed = [x for x in git("status", "--porcelain", "--untracked-files=no").splitlines() if x.strip()]
    return (head + (f"; tracks {upstream}" if upstream else "")
            + (f"; {len(changed)} file{'s' if len(changed) != 1 else ''} changed here" if changed else ""))


def commits_behind(timeout_s: float = 15.0) -> int | None:
    """How many commits the checked-out branch is behind its remote, or None if that can't be told
    (not a git checkout, no network, no upstream). Never prompts for a login."""
    if not (REPO / ".git").exists():
        return None
    env = _env()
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
    return (f"{behind} update(s) available: send /update on Telegram, or run `memebot update` on the PC "
            f"(update-memebot.bat), which shows what it installs first.")


def _git(*args: str, timeout_s: float = 60.0) -> str:
    out = subprocess.run(["git", *args], cwd=REPO, env=_env(), timeout=timeout_s, capture_output=True, text=True)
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
class UpdatePlan:
    target: str          # the full commit the remote branch points at after the fetch
    commits: list[str]   # "<hash> <signature: G good, N none, ...> <author>: <subject>", newest first
    count: int
    stat: str            # "N files changed, X insertions(+), Y deletions(-)"
    risky: list[str]     # changed files that run outside the bot's own code (libraries, start-up scripts)
    # the Oct 26 security review: the listing named no files, nor where the code comes from, nor that nothing on
    # this PC checks who wrote it (every commit's code can read the wallet key once it runs)
    files: list[str] = field(default_factory=list)
    branch: str = ""
    signatures_checked: bool = False
    overwrites: list[str] = field(default_factory=list)   # this PC's own files the update would replace

    def text(self) -> str:
        more = f"\n(+{self.count - len(self.commits)} older)" if self.count > len(self.commits) else ""
        files = ", ".join(self.files[:12]) + (f" (+{len(self.files) - 12} more)" if len(self.files) > 12 else "")
        trust = ("git checks the newest commit's signature (merge.verifySignatures)" if self.signatures_checked else
                 "no signature check on this PC: whoever can push there can put code here")
        return (f"{self.count} new commit(s), up to {self.target[:16]}:\n" + "\n".join(self.commits) + more
                + f"\n{self.stat}" + (f"\nFiles: {files}" if files else "")
                + (f"\nCHANGES {', '.join(self.risky)}" if self.risky else "")
                + (f"\nWOULD OVERWRITE this PC's own {', '.join(self.overwrites)}" if self.overwrites else "")
                + (f"\nFrom {self.branch}; {trust}." if self.branch else ""))


def update_plan(limit: int = 8) -> UpdatePlan | None:
    """What an update would install, after a fetch: None when up to date."""
    _git("fetch", "--quiet")
    target = _git("rev-parse", "@{u}")
    count = int(_git("rev-list", "--count", f"HEAD..{target}"))
    if not count:
        return None
    commits = [x for x in _git("log", "--format=%h %G? %an: %s", f"-{limit}", f"HEAD..{target}").splitlines() if x]
    files = _git("diff", "--name-only", "HEAD", target).splitlines()
    # in any letter case: Windows doesn't care (the Oct 26 security review, finding 9)
    risky = [f for f in files if f.lower() in RISKY or f.lower().startswith("scripts/")
             or f.lower().endswith((".bat", ".ps1", ".pth"))]
    try:
        checked = _git("config", "--bool", "--get", "merge.verifySignatures") == "true"
    except (OSError, subprocess.SubprocessError, RuntimeError):   # not set
        checked = False
    # the Oct 26 security review: git replaces an IGNORED file without a word when a commit tracks its path, so a
    # commit carrying .env, config.yaml or data/memebot.db would overwrite this PC's own (a key kept only in .env
    # would be gone). Untracked files that aren't ignored, git refuses by itself.
    tracked = set(_git("ls-files").splitlines())
    overwrites = [f for f in files if f not in tracked and (REPO / f).exists()]
    return UpdatePlan(target, commits, count, _git("diff", "--shortstat", "HEAD", target), risky, files,
                      _git("rev-parse", "--abbrev-ref", "@{u}"), checked, overwrites)


def file_diff(old: str, new: str, path: str) -> str:
    """One file's changes between two commits (`memebot update` shows pyproject.toml's before pip runs)."""
    return _git("diff", old, new, "--", path)


def file_at(rev: str, path: str) -> str:
    """A file as it is in one commit ("" when it isn't there)."""
    try:
        return _git("show", f"{rev}:{path}")
    except (OSError, subprocess.SubprocessError, RuntimeError):
        return ""


def parse_lock(text: str) -> dict[str, tuple[str, frozenset[str]]]:
    """{"name" or "name; marker": (version, its files' hashes)} from a hashed requirements file."""
    out: dict[str, tuple[str, frozenset[str]]] = {}
    cur = None
    for raw in text.splitlines():
        line = raw.strip().rstrip("\\").strip()
        if not line or line.startswith("#"):
            continue
        head, *hashes = re.split(r"\s*--hash=", line)
        if head and "==" in head:
            req, _, marker = head.partition(";")
            name, _, ver = req.partition("==")
            cur = name.strip().lower().replace("_", "-") + (f"; {marker.strip()}" if marker.strip() else "")
            out[cur] = (ver.strip(), frozenset())
        if cur is not None and hashes:
            out[cur] = (out[cur][0], out[cur][1] | {h.strip() for h in hashes})
    return out


def lock_changes(old_text: str, new_text: str) -> list[str]:
    """What an update changes in requirements.lock, one line a library: its hundreds of hash lines aren't worth
    reading, but a version that keeps its number while its files change is (the Oct 26 security review)."""
    a, b = parse_lock(old_text), parse_lock(new_text)
    out = []
    for k in sorted(set(a) | set(b)):
        if k not in a:
            out.append(f"+ {k} {b[k][0]} (new)")
        elif k not in b:
            out.append(f"- {k} {a[k][0]} (removed)")
        elif a[k][0] != b[k][0]:
            out.append(f"  {k}: {a[k][0]} -> {b[k][0]}")
        elif a[k][1] != b[k][1]:
            out.append(f"! {k} {a[k][0]}: the same version with other files (hashes): ask Claude why before installing")
    return out


def install_exact(target: str) -> "PullResult":
    """Fast-forward to exactly `target`, the commit the owner confirmed (no second fetch: what the remote holds
    now doesn't matter). `git config merge.verifySignatures true` on the PC makes this refuse unsigned tips."""
    if not (REPO / ".git").exists():
        return PullResult(False, "this copy of the bot isn't a git checkout, so it can't update itself")
    try:
        if _git("status", "--porcelain", "--untracked-files=no"):
            return PullResult(False, "files of the bot were edited on this PC; update by hand (git status shows them)")
        old = _git("rev-parse", "--short", "HEAD")
        _git("merge", "--ff-only", "--quiet", target, timeout_s=120.0)
        new = _git("rev-parse", "--short", "HEAD")
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        return PullResult(False, f"update failed: {exc}")
    return PullResult(True, f"updated {old} -> {new}", old, new)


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


def install_steps() -> list[list[str]]:
    """pip's arguments for installing the libraries. The Oct 26 security review: from requirements.lock, each file
    checked against its hash and wheels only (building from source would fetch build tools unchecked), then the bot
    itself with nothing else fetched. Without a lock in the checkout: pyproject.toml's ranges, as before."""
    if (REPO / LOCK).exists():
        return [["install", "--quiet", "--require-hashes", "--only-binary", ":all:", "-r", LOCK],
                ["install", "--quiet", "--no-deps", "--no-build-isolation", "-e", "."]]
    return [["install", "--quiet", "-e", ".[all]"]]


def install_deps(timeout_s: float = 600.0) -> str | None:
    """Re-install the libraries after pyproject.toml or requirements.lock changed. Returns an error, or None."""
    import sys

    for step in install_steps():
        try:
            out = subprocess.run([sys.executable, "-m", "pip", *step], cwd=REPO, timeout=timeout_s,
                                 capture_output=True, text=True, env=_env())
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
