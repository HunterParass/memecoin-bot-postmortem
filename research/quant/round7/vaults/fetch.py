"""Download everything the vault study needs into a scratch folder (never the repo).

Public, keyless, read-only endpoints; about one request a second; generic User-Agent. Nothing is signed or sent.

  list      the vault list (all vaults, open and closed)       stats-data.hyperliquid.xyz/Mainnet/vaults
  details   vaultDetails for every listed vault (~9,500)       api.hyperliquid.xyz/info   (~2.8 hours)
  kamino    Kamino main-market USDC reserve, daily              api.kamino.finance (round 4's source)
  llama     JitoSOL's daily dollar price; DefiLlama yield pools coins.llama.fi, yields.llama.fi

Each source goes in its own folder under --raw. Re-running skips files already there (resume).
Usage: python -I fetch.py --raw <scratch>/r7vaults --what list details kamino llama
"""
import argparse
import datetime as dt
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "research-script/1.0"}
INFO = "https://api.hyperliquid.xyz/info"
_last = [0.0]


def _wait(gap):
    d = time.time() - _last[0]
    if d < gap:
        time.sleep(gap - d)
    _last[0] = time.time()


def http(url, body=None, gap=1.1, tries=6):
    """GET (body None) or POST JSON; retries with backoff on 429/5xx/network errors. Returns bytes or None."""
    for k in range(tries):
        _wait(gap)
        data = json.dumps(body).encode() if body is not None else None
        hdr = dict(UA)
        if data is not None:
            hdr["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=hdr, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(120, 5 * 2 ** k))
                continue
            print("HTTP", e.code, url, file=sys.stderr)
            return None
        except Exception as e:  # network hiccup: back off and retry
            print("ERR", type(e).__name__, url, file=sys.stderr)
            time.sleep(min(120, 5 * 2 ** k))
    return None


def fetch_list(raw):
    out = os.path.join(raw, "hl_list")
    os.makedirs(out, exist_ok=True)
    f = os.path.join(out, "vaults_list.json.gz")
    if os.path.exists(f):
        return
    b = http("https://stats-data.hyperliquid.xyz/Mainnet/vaults")
    if b is None:
        sys.exit("list: failed")
    with gzip.open(f, "wb") as g:
        g.write(b)
    with open(os.path.join(out, "fetched_at.json"), "w") as g:
        json.dump({"list_fetched_ms": int(time.time() * 1000)}, g)
    print("list:", len(json.loads(b)), "vaults")


def fetch_details(raw):
    lst = json.loads(gzip.open(os.path.join(raw, "hl_list", "vaults_list.json.gz")).read())
    out = os.path.join(raw, "hl_details")
    os.makedirs(out, exist_ok=True)
    meta = os.path.join(out, "_started_at.json")
    if not os.path.exists(meta):
        with open(meta, "w") as g:
            json.dump({"details_started_ms": int(time.time() * 1000)}, g)
    addrs = [v["summary"]["vaultAddress"].lower() for v in lst]
    hlp = "0xdfc24b077bc1425ad1dea75bcb6f8158e10df303"
    addrs.sort(key=lambda a: a != hlp)  # HLP first
    failed = []
    t0 = time.time()
    for i, a in enumerate(addrs):
        f = os.path.join(out, a + ".json.gz")
        if os.path.exists(f):
            continue
        b = http(INFO, {"type": "vaultDetails", "vaultAddress": a})
        if b is None or b.strip() in (b"null", b""):
            failed.append(a)
            continue
        with gzip.open(f, "wb") as g:
            g.write(b)
        if i % 250 == 0:
            print(f"details: {i}/{len(addrs)} {time.time() - t0:.0f}s", flush=True)
    with open(os.path.join(out, "_failed.json"), "w") as g:
        json.dump(failed, g)
    with open(os.path.join(out, "_finished_at.json"), "w") as g:
        json.dump({"details_finished_ms": int(time.time() * 1000), "failed": len(failed)}, g)
    print("details: done,", len(failed), "failed")


KAMINO_MAIN = "7u3HeHxYDLhnCoErrtycNokbQYbWGzLs6JSDqGAv5PfF"
KAMINO_USDC = "D6q6wuQSrifJKZYpR1M8R4YawnLDtDsMmWM1NbBmgJ59"


def fetch_kamino(raw):
    out = os.path.join(raw, "kamino")
    os.makedirs(out, exist_ok=True)
    spans = [("2023-05-01", "2024-05-01"), ("2024-05-01", "2025-05-01"), ("2025-05-01", "2025-11-01"),
             ("2025-11-01", "2026-12-01")]
    for a, b in spans:
        f = os.path.join(out, f"usdc_{a}.json")
        if os.path.exists(f):
            continue
        url = (f"https://api.kamino.finance/kamino-market/{KAMINO_MAIN}/reserves/{KAMINO_USDC}/metrics/history"
               f"?env=mainnet-beta&start={a}&end={b}&frequency=day")
        body = http(url, gap=1.3)
        if body is not None:
            with open(f, "wb") as g:
                g.write(body)
        print("kamino", a, b, "ok" if body is not None else "FAILED")


JITOSOL = "solana:J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn"


def fetch_llama(raw):
    out = os.path.join(raw, "llama")
    os.makedirs(out, exist_ok=True)
    for a in ("2023-05-01", "2024-05-01", "2025-05-01", "2026-04-01"):
        f = os.path.join(out, f"jitosol_usd_{a}.json")
        if os.path.exists(f):
            continue
        d = dt.datetime.fromisoformat(a).replace(tzinfo=dt.timezone.utc)
        url = f"https://coins.llama.fi/chart/{JITOSOL}?start={int(d.timestamp())}&span=370&period=1d"
        body = http(url, gap=1.3)
        if body is not None:
            with open(f, "wb") as g:
                g.write(body)
        print("llama jitosol", a, "ok" if body is not None else "FAILED")
    f = os.path.join(out, "pools.json.gz")
    if not os.path.exists(f):
        body = http("https://yields.llama.fi/pools", gap=1.3)
        if body is not None:
            with gzip.open(f, "wb") as g:
                g.write(body)
        print("llama pools", "ok" if body is not None else "FAILED")


def fetch_llama_charts(raw, pools):
    """Yield-claim histories of a few context pools (ids picked from pools.json by context.py)."""
    out = os.path.join(raw, "llama_charts")
    os.makedirs(out, exist_ok=True)
    for p in pools:
        f = os.path.join(out, p + ".json")
        if os.path.exists(f):
            continue
        body = http(f"https://yields.llama.fi/chart/{p}", gap=1.3)
        if body is not None:
            with open(f, "wb") as g:
                g.write(body)
        print("llama chart", p, "ok" if body is not None else "FAILED")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--what", nargs="+", default=["list", "details", "kamino", "llama"])
    ap.add_argument("--pools", nargs="*", default=[])
    a = ap.parse_args()
    for w in a.what:
        {"list": fetch_list, "details": fetch_details, "kamino": fetch_kamino, "llama": fetch_llama,
         "charts": lambda r: fetch_llama_charts(r, a.pools)}[w](a.raw)


if __name__ == "__main__":
    main()
