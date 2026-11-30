"""Shared helpers for the IPO study: polite keyless downloads, paths and small parsers."""
import json
import os
import subprocess
import sys
import threading
import time

UA = "research-script"
SCRATCH = "/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8ipos"
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261130
_lock = threading.Lock()
_next = [0.0]


def pace(gap=1.0):
    """Start requests at most once per `gap` seconds across threads (a few run at once; replies take seconds)."""
    with _lock:
        now = time.time()
        t = max(now, _next[0])
        _next[0] = t + gap
    time.sleep(max(0.0, t - now))


def raw(*parts):
    """A path under the scratch folder (raw downloads only)."""
    p = os.path.join(SCRATCH, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def get(url, timeout=90, tries=4, accept="application/json"):
    """curl, not urllib: Nasdaq's edge answers Python's HTTP client with 403 but serves curl (same User-Agent).

    Returns (status, body). 400/404/410 are answers (no such symbol), not failures; others are retried slowly.
    """
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-sS", "--compressed", "-m", str(timeout), "-A", UA, "-H", f"Accept: {accept}",
                            "-w", "\n%{http_code}", url], capture_output=True)
        if p.returncode == 0:
            body, _, code = p.stdout.rpartition(b"\n")
            code = int(code or 0)
            if code == 200 or code in (400, 404, 410):
                return code, body
            last = f"HTTP {code}"
            if code == 429:
                time.sleep(120 * (i + 1))
                continue
        else:
            last = p.stderr.decode(errors="replace").strip()[:200]
        time.sleep(20 * (i + 1))
    print(f"FAIL {url}: {last}", file=sys.stderr, flush=True)
    return None, b""


def num(s):
    """'$1,234.50' -> 1234.5; blanks, '--' and 'N/A' -> None."""
    if s is None:
        return None
    t = str(s).replace("$", "").replace(",", "").strip()
    try:
        return float(t)
    except ValueError:
        return None


def mdy(s):
    """'6/29/2010' or '06/29/2010' -> '2010-06-29'; else None."""
    try:
        m, d, y = str(s).strip().split("/")
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    except ValueError:
        return None


def load_json(path):
    with open(path) as f:
        return json.load(f)


def dump_json(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True, default=str)
