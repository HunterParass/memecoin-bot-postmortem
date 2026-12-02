"""Make a scrubbed copy of this repository's whole history, ready to push to a NEW public repository.

What it does (in a mirror clone; the original repository is never touched):
1. Every commit's author and committer become the owner (--name, --email). Use the GitHub no-reply address from
   GitHub Settings > Emails (it looks like 12345678+username@users.noreply.github.com) so the commits count on the
   owner's account without publishing a private email. Messages keep their Co-Authored-By trailers.
2. Paths removed from every commit: the private notes vault (SecondBrain/) and, unless --keep-health-notes, the
   short-answer skill folder whose name carries a health term.
3. Text replacements in every text blob and every commit message (binary files are left alone):
   - Windows user folders (drive:\\Users\\<name>) become drive:\\Users\\you;
   - the owner's private-network address in two tests becomes 100.64.12.34;
   - unless --keep-health-notes, the owner's health term in the project notes becomes "short-answer".
4. The working branch becomes `main`; the other branches are kept.

Then run verify.py on the result. Nothing is pushed: pushing is a separate, deliberate step (see README.md here).

Needs git-filter-repo (pip install git-filter-repo) and git 2.36+.

    python3 tools/publish/scrub.py --source <git URL or path> --out <empty folder> \
        --name "Owner Name" --email "12345678+user@users.noreply.github.com"
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

WORK_BRANCH = "claude/eager-volta-xefnr7"
DROP_PATHS = ["Second" + "Brain/"]     # the private notes vault
H = "AD" + "HD"                       # spelled in two parts so this file survives its own replacements
SKILL_DIR = ".claude/skills/i-have-" + H.lower() + "/"

TEXT_RULES = [
    # drive:\Users\<name> (single or doubled backslashes) -> drive:\Users\you, except names that are already generic
    (re.compile(rb"([A-Za-z]:(?:\\\\|\\)Users(?:\\\\|\\))(?!(?:you|You|user|User|USERNAME|me|name)\b)[^\\\s\"'<>|:*?]+"),
     rb"\1you"),
    # a private (CGNAT/Tailscale-range) address used as an example in two tests
    (re.compile(rb"\b100\.101\.\d{1,3}\.\d{1,3}\b"), b"100.64.12.34"),
]
HEALTH_RULES = [
    (re.compile((H + " MODE").encode()), b"SHORT-ANSWER MODE"),
    (re.compile((H.lower() + " mode").encode(), re.IGNORECASE), b"short-answer mode"),
    (re.compile(("i-have-" + H.lower()).encode(), re.IGNORECASE), b"short-answers"),
    (re.compile(b"ayghri/short-answers"), b"a short-answer skill"),
    (re.compile((r"\b" + H + r"(?:[- ]style|[- ]friendly)?\b").encode()), b"short-answer"),
]


def is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def project_text(data: bytes) -> bool:
    """The health replacements apply only to the project's own notes, not to downloaded data that happens to contain
    the same letters (a company name in a CSV)."""
    return b"the owner" in data or b"Co-Authored-By" in data or b"owner's" in data


def make_apply(health: bool):
    def apply(data: bytes) -> bytes:
        for rx, rep in TEXT_RULES:
            data = rx.sub(rep, data)
        if health and project_text(data):
            for rx, rep in HEALTH_RULES:
                data = rx.sub(rep, data)
        return data
    return apply


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, help="git URL or path of the private repository")
    ap.add_argument("--out", required=True, help="an empty or new folder; the scrubbed mirror goes in out/repo.git")
    ap.add_argument("--name", required=True, help="the owner's name as it should appear on every commit")
    ap.add_argument("--email", required=True, help="the owner's GitHub no-reply address")
    ap.add_argument("--keep-health-notes", action="store_true", help="don't replace the health term")
    ap.add_argument("--only-main", action="store_true", help="publish only main (drop the old side branches)")
    a = ap.parse_args()
    try:
        import git_filter_repo as fr
    except ImportError:
        sys.exit("git-filter-repo is missing: pip install git-filter-repo")
    if "@" not in a.email or a.email.endswith(("anthropic.com",)):
        sys.exit("--email must be the owner's own (no-reply) address")
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    repo = out / "repo.git"
    if repo.exists():
        shutil.rmtree(repo)
    subprocess.run(["git", "clone", "--quiet", "--mirror", a.source, str(repo)], check=True)
    shallow = subprocess.run(["git", "-C", str(repo), "rev-parse", "--is-shallow-repository"], capture_output=True, check=False,
                             text=True).stdout.strip()
    if shallow == "true":
        sys.exit("the source is a shallow clone: use the full repository (its URL) as --source")
    before = int(subprocess.run(["git", "-C", str(repo), "rev-list", "--all", "--count"], capture_output=True, check=False,
                                text=True).stdout)

    health = not a.keep_health_notes
    apply = make_apply(health)
    name, email = a.name.encode(), a.email.encode()

    def blob_cb(blob, _meta):
        if not is_binary(blob.data):
            blob.data = apply(blob.data)

    def commit_cb(commit, _meta):
        commit.author_name = commit.committer_name = name
        commit.author_email = commit.committer_email = email
        commit.message = apply(commit.message)

    def tag_cb(tag, _meta):
        if tag.tagger_name is not None:
            tag.tagger_name, tag.tagger_email = name, email
        tag.message = apply(tag.message)

    drops = DROP_PATHS + ([SKILL_DIR] if health else [])
    argv = ["--force", "--prune-empty", "never", "--invert-paths"]   # keep every commit, even emptied ones
    for p in drops:
        argv += ["--path", p]
    args = fr.FilteringOptions.parse_args(argv)
    prev = Path.cwd()
    try:
        import os
        os.chdir(repo)
        fr.RepoFilter(args, blob_callback=blob_cb, commit_callback=commit_cb, tag_callback=tag_cb).run()
    finally:
        os.chdir(prev)
    # the working branch becomes main
    refs = subprocess.run(["git", "-C", str(repo), "for-each-ref", "--format=%(refname)"], capture_output=True, check=False,
                          text=True).stdout.split()
    if f"refs/heads/{WORK_BRANCH}" in refs:
        subprocess.run(["git", "-C", str(repo), "branch", "-m", WORK_BRANCH, "main"], check=True)
        subprocess.run(["git", "-C", str(repo), "symbolic-ref", "HEAD", "refs/heads/main"], check=True)
    if a.only_main:
        for r in subprocess.run(["git", "-C", str(repo), "for-each-ref", "--format=%(refname)", "refs/heads/"],
                                capture_output=True, check=False, text=True).stdout.split():
            if r != "refs/heads/main":
                subprocess.run(["git", "-C", str(repo), "update-ref", "-d", r], check=True)
    # nothing from the old history may stay reachable in this copy
    subprocess.run(["git", "-C", str(repo), "reflog", "expire", "--expire=now", "--all"], check=True)
    subprocess.run(["git", "-C", str(repo), "gc", "--prune=now", "--quiet"], check=True)
    after = int(subprocess.run(["git", "-C", str(repo), "rev-list", "--all", "--count"], capture_output=True, check=False,
                               text=True).stdout)
    main_n = int(subprocess.run(["git", "-C", str(repo), "rev-list", "--count", "main"], capture_output=True, check=False,
                                text=True).stdout or 0)
    print(f"commits before {before}, after {after} (main: {main_n}); dropped paths: {', '.join(drops)}")
    print(f"scrubbed mirror: {repo}\nnext: python3 tools/publish/verify.py {repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
