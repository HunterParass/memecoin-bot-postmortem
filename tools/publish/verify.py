"""Check a repository's WHOLE history (every blob, every commit message, every author) before it is made public.

Prints rule names, counts and paths only, never the matched text. Exit code 0 = clean, 1 = something to fix.

    python3 tools/publish/verify.py <path to repo or repo.git> [--owner-email you@users.noreply.github.com]

Known fake test values (the secret-leak tests feed the redactor fake keys on purpose) are allowed only in the test
files listed in FAKE_OK, and only when they look fake.
"""
import argparse
import collections
import hashlib
import re
import subprocess
import sys

H = "AD" + "HD"
BLOCK = {   # any hit fails the check
    "anthropic_key": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "openai_like_key": r"\bsk-[A-Za-z0-9]{32,}\b",
    "telegram_bot_token": r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b",
    "rpc_api_key": r"api[-_]?key=[A-Za-z0-9\-]{20,}",
    "private_key_block": r"BEGIN [A-Z ]*PRIVATE KEY",
    "solana_secret_array": r"\[\s*\d{1,3}(?:\s*,\s*\d{1,3}){63}\s*\]",
    "aws_key": r"\bAKIA[0-9A-Z]{16}\b",
    "github_token": r"\bgh[pousr]_[A-Za-z0-9]{36}\b",
    "windows_user_path": r"(?i)[A-Z]:(?:\\\\|\\)Users(?:\\\\|\\)(?!(?:you|user|username|me|name)\b)[^\\\s\"'<>|:*?]+",
    "private_net_example": r"\b100\.101\.\d{1,3}\.\d{1,3}\b",
    "health_term_in_notes": r"\b" + H + r"\b|i-have-" + H.lower(),
}
# private words (a school name and a student number) kept only as SHA-256 prefixes, so this file never holds them
PRIVATE_WORD_HASHES = {"81194b52eca62cf2", "e0cdf5c6fe721bdb"}
WORD = re.compile(r"[A-Za-z0-9]{4,20}")


def private_words(txt: str) -> int:
    return sum(1 for w in WORD.findall(txt) if hashlib.sha256(w.lower().encode()).hexdigest()[:16] in PRIVATE_WORD_HASHES)
FAKE_OK = {   # rule -> test files where a fake value is expected
    "anthropic_key": {"tests/test_secret_leaks.py"},
    "telegram_bot_token": {"tests/test_secret_leaks.py"},
    "rpc_api_key": {"tests/test_review_oct19b.py", "tests/test_telegram_doctor_nov21.py"},
}
FAKE_LOOK = re.compile(r"(?i)x{4,}|fake|test|dummy|example|abc|1234|0000|aaaa|redact|secret")


def git(repo, *args, inp=None):
    return subprocess.run(["git", "-C", repo, *args], input=inp, capture_output=True, check=False, text=inp is not None or True,
                          errors="replace").stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--owner-email", help="every commit's author and committer must be this address")
    ap.add_argument("--allow-health-notes", action="store_true", help="the owner chose to keep the health term")
    a = ap.parse_args()
    rx = {k: re.compile(v) for k, v in BLOCK.items() if not (a.allow_health_notes and k == "health_term_in_notes")}
    fails = collections.defaultdict(collections.Counter)

    # 1. paths ever present
    names = git(a.repo, "log", "--all", "--format=", "--name-only")
    for p in set(names.split("\n")):
        if p.startswith("Second" + "Brain/"):
            fails["notes_vault_path"][p] += 1
        if ("i-have-" + H.lower()) in p and not a.allow_health_notes:
            fails["health_term_in_notes"][p] += 1

    # 2. every blob
    objs = git(a.repo, "rev-list", "--objects", "--all").splitlines()
    paths = {}
    for ln in objs:
        sha, _, p = ln.partition(" ")
        if p:
            paths.setdefault(sha, set()).add(p)
    checks = git(a.repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                 inp="\n".join(paths)).splitlines()
    blobs = [c.split()[0] for c in checks if len(c.split()) == 3 and c.split()[1] == "blob"]
    proc = subprocess.Popen(["git", "-C", a.repo, "cat-file", "--batch"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)
    for sha in blobs:
        proc.stdin.write((sha + "\n").encode())
        proc.stdin.flush()
        hdr = proc.stdout.readline().split()
        data = proc.stdout.read(int(hdr[2]))
        proc.stdout.read(1)
        if b"\x00" in data[:8192]:
            continue
        txt = data.decode("utf-8", "replace")
        for k, r in rx.items():
            ms = [m.group(0) for m in r.finditer(txt)]
            if k == "health_term_in_notes" and not ("the owner" in txt or "owner's" in txt):
                ms = []
            for p in paths[sha]:
                bad = [m for m in ms if not (p in FAKE_OK.get(k, set()) and FAKE_LOOK.search(m))]
                if bad:
                    fails[k][p] += len(bad)
        n = private_words(txt)
        if n:
            for p in paths[sha]:
                fails["private_word"][p] += n
    proc.stdin.close()

    # 3. commit messages and identities
    log = git(a.repo, "log", "--all", "--format=%H%x00%an%x00%ae%x00%cn%x00%ce%x00%B%x01")
    idents = collections.Counter()
    for rec in log.split("\x01"):
        f = rec.strip("\n").split("\x00")
        if len(f) < 6:
            continue
        idents[(f[2], f[4])] += 1
        for k, r in rx.items():
            if r.search(f[5]):
                fails[k]["(commit message)"] += 1
        if private_words(f[5]) or private_words(f[1] + " " + f[2] + " " + f[3] + " " + f[4]):
            fails["private_word"]["(commit message or identity)"] += 1
    n_commits = sum(idents.values())
    print(f"commits: {n_commits}; blobs checked: {len(blobs)}; distinct author/committer emails: "
          f"{len({e for pair in idents for e in pair})}")
    if a.owner_email:
        other = sum(n for (ae, ce), n in idents.items() if ae != a.owner_email or ce != a.owner_email)
        if other:
            fails["identity_not_owner"]["(commits)"] = other
    if not fails:
        print("CLEAN: nothing to fix")
        return 0
    for k, c in fails.items():
        print(f"FIX {k}: {sum(c.values())} hit(s) in {len(c)} place(s)")
        for p, n in c.most_common(8):
            print(f"     {n:5d}  {p}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
