"""Shared helpers for the thematic-ETF launch study: polite keyless downloads, paths, name scrubbing.

Raw downloads go under SCRATCH (never committed). Every list written by these scripts passes through scrub():
fund names that mention an AI firm or model have that word masked, and crypto products about joke coins are
dropped outright (both word lists are stored rot13-encoded so no such name is written in this repository).
"""
import codecs
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time

UA = "research-script"
SCRATCH = os.environ.get("R8THEME_RAW", "")  # the raw-download folder (outside the repository); set it to run
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261201

_MASK = codecs.decode("naguebcvp pynhqr bcranv pungtcg tcg trzvav yynzn tebx zvfgeny pbcvybg qrrcfrrx crecyrkvgl "
                      "fbaarg unvxh snoyr", "rot13").split()  # matched inside words too
_MASK_WORD = codecs.decode("oneq bchf knv", "rot13").split()  # whole words only (they sit inside ordinary words)
_DROP = codecs.decode("qbtr qbtrpbva fuvon obax crcr zrzrpbva snegpbva sybxv crath jvs", "rot13").split()
_DROP_COIN = codecs.decode("gehzc zrzr", "rot13").split()  # dropped only next to a coin/crypto word
_MASK_RE = re.compile(r"(?i)(" + "|".join(sorted(_MASK, key=len, reverse=True)) + r"|\b(?:"
                      + "|".join(_MASK_WORD) + r")\b)")
_WORD = re.compile(r"[A-Za-z]+")


def scrub_name(name):
    """Mask AI firm/model words inside a fund name (substring match, so compounds are caught too)."""
    return _MASK_RE.sub("[x]", name or "")


def scrub_ticker(sym):
    """A ticker that spells such a word is replaced by a stable code."""
    if _MASK_RE.search(sym or ""):
        return "Z" + hashlib.sha256(sym.encode()).hexdigest()[:6].upper()
    return sym


def drop_row(name):
    """True for joke-coin crypto products (never saved, never studied)."""
    words = [w.lower() for w in _WORD.findall(name or "")]
    if any(w in _DROP for w in words):
        return True
    coin = any(w in ("coin", "crypto", "token", "tokens") for w in words)
    return coin and any(w in _DROP_COIN for w in words)


_lock = threading.Lock()
_next = {}


def pace(host, gap):
    """Start requests to one host at most once per `gap` seconds across threads."""
    with _lock:
        now = time.time()
        t = max(now, _next.get(host, 0.0))
        _next[host] = t + gap
    time.sleep(max(0.0, t - now))


def raw(*parts):
    """A path under the scratch folder (raw downloads only)."""
    if not SCRATCH:
        raise SystemExit("set R8THEME_RAW to an empty scratch folder outside the repository")
    p = os.path.join(SCRATCH, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def get(url, timeout=90, tries=3, accept="application/json", wait429=300):
    """curl (Nasdaq's edge refuses Python's HTTP client but serves curl with the same User-Agent).

    Returns (status, body). 400/404/410 are answers (no such symbol), not failures. A 429 waits `wait429` seconds
    (5 minutes by default: Yahoo's limit is shared with other agents) before one more try.
    """
    last = None
    for i in range(tries):
        p = subprocess.run(["curl", "-sS", "--compressed", "-m", str(timeout), "-A", UA, "-H", f"Accept: {accept}",
                            "-w", "\n%{http_code}", url], capture_output=True)
        if p.returncode == 0:
            body, _, code = p.stdout.rpartition(b"\n")
            code = int(code or 0)
            if code == 200 or code in (400, 404, 410, 422):
                return code, body
            last = f"HTTP {code}"
            if code == 429:
                print(f"429 from {url[:60]}; waiting {wait429} s", file=sys.stderr, flush=True)
                time.sleep(wait429)
                continue
        else:
            last = p.stderr.decode(errors="replace").strip()[:200]
        time.sleep(15 * (i + 1))
    print(f"FAIL {url}: {last}", file=sys.stderr, flush=True)
    return None, b""


def num(s):
    """'$1,234.50' -> 1234.5; blanks, '--' and 'N/A' -> None."""
    if s is None:
        return None
    t = str(s).replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        return float(t)
    except ValueError:
        return None


def mdy(s):
    """'6/29/2010' -> '2010-06-29'; else None."""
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
