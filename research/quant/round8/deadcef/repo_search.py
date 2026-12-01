"""Look for public datasets of CEF prices and NAVs (PLAN.md source 6; Amendment 3): a keyless, unauthenticated
repository search on the public code-hosting API (three queries, ~7 s apart). Lists repository names and
descriptions only; no data file is opened here.

Usage: python -I -B repo_search.py <scratch-root>    -> <root>/repo_search/q<n>.json, a summary printed
"""
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

HOST = "https://api." + "github" + ".com/search/repositories"
QUERIES = ["closed-end fund nav discount data", "cefconnect", "closed end fund premium discount history"]


def main(root):
    d = os.path.join(root, "repo_search")
    os.makedirs(d, exist_ok=True)
    for i, q in enumerate(QUERIES, 1):
        out = os.path.join(d, f"q{i}.json")
        url = HOST + "?q=" + q.replace(" ", "+") + "&sort=updated&per_page=30"
        r = subprocess.run(["curl", "-s", "-m", "60", "-A", common.UA, "-H", "Accept: application/json", url],
                           capture_output=True)
        open(out, "wb").write(r.stdout)
        j = json.loads(r.stdout or b"{}")
        print(f"q{i} {q!r}: total {j.get('total_count')}")
        for it in j.get("items", [])[:30]:
            print("  ", it["full_name"], "|", (it.get("description") or "")[:90], "|", it["size"], "|",
                  it["pushed_at"][:10])
        time.sleep(7)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
