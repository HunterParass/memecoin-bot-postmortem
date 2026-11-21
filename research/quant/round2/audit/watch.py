"""Wait until any of the three round-2 agents' files (outside cache/) is new or changed, then print what changed.
python watch.py [max_seconds]"""

import sys
import time
from pathlib import Path

W = Path("/home/user/ClaudeBot/.claude/worktrees")
DIRS = [W / "agent-a5c74e6d6c6f8543f/research/quant/round2/stack",
        W / "agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad",
        W / "agent-af7df5a04c0c52d68/research/quant/round2/live"]
EXT = {".py", ".md", ".txt", ".json", ".csv"}


def snap():
    out = {}
    for d in DIRS:
        for p in d.rglob("*"):
            if p.is_file() and p.suffix in EXT and "cache" not in p.parts and "__pycache__" not in p.parts:
                st = p.stat()
                out[str(p)] = (st.st_size, st.st_mtime)
    return out


s0 = snap()
t0 = time.time()
limit = float(sys.argv[1]) if len(sys.argv) > 1 else 1500
least = float(sys.argv[2]) if len(sys.argv) > 2 else 0      # wait at least this long, then report every change
while time.time() - t0 < limit:
    time.sleep(20)
    s1 = snap()
    if s1 != s0 and time.time() - t0 >= least:
        time.sleep(30)
        s1 = snap()
        break
print(time.strftime("%H:%M:%S", time.gmtime()))
for k in sorted(set(s0) | set(s1)):
    if s0.get(k) != s1.get(k):
        print("new" if k not in s0 else "changed", k, s1.get(k, ("gone",))[0])
