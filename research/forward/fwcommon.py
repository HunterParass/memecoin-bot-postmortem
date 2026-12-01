"""Shared helpers for the four registered forward reads (research/forward/REGISTER.md).

- guard(): the read-date lock. A forward read refuses to run before its read date, and a historical (validation) run
  refuses any window that reaches 2026-12-01, the registration day: nothing after it may be read early.
- Gentle, keyless HTTP with the generic User-Agent "research-script" (never changed to get around a limit).
- safe(): masks a ticker that contains an AI model's name, so no such name is ever written to a file or printed. The
  words are stored hex-encoded on purpose (so they are not written out in this file either).
- newdir(): one new folder per source under the scratch root (never the root itself).
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

REGISTERED = date(2026, 12, 1)  # registration day: no data at or after 00:00 UTC of this day before its read date
UA = "research-script"
# downloads go here (outside the repository); set FORWARD_SCRATCH to the session's scratch folder
SCRATCH = Path(os.environ.get("FORWARD_SCRATCH", str(Path(tempfile.gettempdir()) / "forward_scratch")))

_WORDS = ("636c61756465,616e7468726f706963,6f707573,736f6e6e6574,6861696b75,6661626c65,677074,63686174677074,"
          "6f70656e6169,67656d696e69,62617264,6c6c616d61,67726f6b,6d69737472616c,6d69787472616c,646565707365656b,"
          "7177656e,636f70696c6f74,6173747261")
BANNED = tuple(bytes.fromhex(h).decode() for h in _WORDS.split(","))


def safe(name) -> str:
    """The ticker as is, or 'MASKED-<hash>' if it contains a banned word (case-insensitive)."""
    s = str(name)
    if any(w in s.lower() for w in BANNED):
        return "MASKED-" + hashlib.sha256(s.encode()).hexdigest()[:8]
    return s


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def guard(mode: str, window_end: date, not_before: date | None = None) -> None:
    """Stop unless the run is allowed. mode 'historical': the data must end before the registration day.
    mode 'forward': today (UTC) must be on or after the read's date."""
    if mode == "historical":
        if window_end >= REGISTERED:
            sys.exit(f"refused: a historical run must end before {REGISTERED} (asked {window_end})")
        return
    if mode == "forward":
        if not_before is None or today_utc() < not_before:
            sys.exit(f"refused: this read may not run before {not_before} (today is {today_utc()})")
        return
    sys.exit(f"unknown mode {mode}")


def newdir(root: Path, name: str) -> Path:
    """A per-source folder under root (resumable: an existing folder of the same source is reused)."""
    if root.resolve() == SCRATCH.resolve() and not name:
        raise ValueError("never write into the scratch root itself")
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    return d


_last = [0.0]


def get(url: str, tries: int = 5, gap: float = 1.05, ok404: bool = False, timeout: int = 120, data=None,
        headers=None):
    """Bytes of url (None on 404 when ok404), at least `gap` seconds after the previous request. 418/429 back off
    hard (minutes); the User-Agent is never changed."""
    for i in range(tries):
        w = _last[0] + gap - time.time()
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
        u = urllib.parse.quote(url, safe=":/?&=%.-_~,")
        h = {"User-Agent": UA}
        if headers:
            h.update(headers)
        req = urllib.request.Request(u, data=data, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            if e.code in (418, 429):
                print(f"rate limited ({e.code}): waiting {5 * (i + 1)} minutes", file=sys.stderr, flush=True)
                time.sleep(300 * (i + 1))
                continue
            if e.code >= 500:
                time.sleep(10 * (i + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"retry {i + 1}: {e}", file=sys.stderr, flush=True)
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed after {tries} tries: {url}")


def curl(url: str, tries: int = 4, gap: float = 2.0, timeout: int = 150, accept: str = "application/json"):
    """Bytes of url via curl (Nasdaq's API answers curl but not Python's own client), at least `gap` seconds apart."""
    for i in range(tries):
        w = _last[0] + gap - time.time()
        if w > 0:
            time.sleep(w)
        _last[0] = time.time()
        r = subprocess.run(["curl", "-s", "-m", str(timeout), "-A", UA, "-H", f"Accept: {accept}",
                            "-w", "\n%{http_code}", url], capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        if r.returncode == 0 and code == b"200":
            return body
        if code in (b"429", b"418"):
            print("rate limited: waiting 5 minutes", file=sys.stderr, flush=True)
            time.sleep(300)
            continue
        print(f"retry {i + 1}: curl {r.returncode} HTTP {code.decode(errors='replace')}", file=sys.stderr, flush=True)
        time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed: {url}")


TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
            "{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")


def fetch_treasury(root: Path, years) -> Path:
    """The US Treasury's daily bill-rate CSV, one file a year, into root/treasury/."""
    d = newdir(root, "treasury")
    for y in years:
        f = d / f"bills-{y}.csv"
        if not f.exists() or f.stat().st_size == 0:
            f.write_bytes(get(TREASURY.format(y=y), gap=1.2))
    return d
