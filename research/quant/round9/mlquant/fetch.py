"""Download what the study needs from data.binance.vision (keyless; one connection, one request at a time, at most
four a second; User-Agent "research-script").

Usage (R9ML_SCRATCH must be set):
  python -I fetch.py aggsizes   # listing only: monthly aggregated-trade file sizes per candidate (universe pre-filter)
  python -I fetch.py rank       # 4-hour candles of month M-1 for each month's pre-filtered candidates
  python -I fetch.py members    # members' 4-hour candles, funding and metrics (needs universe.json from universe.py)
  python -I fetch.py spot       # BTC, ETH, SOL spot daily candles (public spot market-data host)
Re-running skips files already on disk, so an interrupted run can simply be restarted.
"""
import json
import os
import subprocess
import sys
import urllib.parse
import zipfile
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import UA, VISION, get, raw_dir, s3_list
from universe import candidates, month_add

LAST_DAY = date(2026, 11, 30)  # the last complete UTC day before this study ran
RATE = "4/s"


def curl_batch(jobs, label, streams=1):
    """Download (url, dest) pairs not yet on disk with curl (keep-alive, rate-limited; with streams=2, two processes
    at half the rate each, so never more than four requests a second in all), then check each zip; a broken file is
    deleted (a rerun fetches it again). Returns counts."""
    todo = [(u, d) for u, d in jobs if not (os.path.exists(d) and os.path.getsize(d) > 0)]
    print(f"{label}: {len(jobs)} files, {len(todo)} to fetch", flush=True)
    rate = RATE if streams == 1 else f"{240 // streams}/m"
    for i in range(0, len(todo), 2000):
        chunk = todo[i:i + 2000]
        procs = []
        for k in range(streams):
            cfg = raw_dir("curlcfg") / f"{label}_{k}.cfg"
            with open(cfg, "w") as f:
                for u, d in chunk[k::streams]:
                    f.write(f'url = "{urllib.parse.quote(u, safe=":/?=&")}"\noutput = "{d}.part"\n')
            procs.append(subprocess.Popen(["curl", "--silent", "--show-error", "--fail", "--retry", "4",
                                           "--retry-delay", "15", "--rate", rate, "-A", UA, "-K", str(cfg)]))
        for pr in procs:
            pr.wait()
        for u, d in chunk:
            p = d + ".part"
            if os.path.exists(p):
                try:
                    zipfile.ZipFile(p).testzip()
                    os.rename(p, d)
                except zipfile.BadZipFile:
                    os.remove(p)
        print(f"{label}: {min(i + 2000, len(todo))}/{len(todo)} attempted", flush=True)
    have = sum(os.path.exists(d) for _, d in jobs)
    print(f"{label}: {have}/{len(jobs)} on disk", flush=True)
    return have, len(jobs)


def aggsizes():
    syms = json.loads((raw_dir("listing") / "symbols.json").read_text())
    out = raw_dir("listing") / "aggsizes.json"
    have = json.loads(out.read_text()) if out.exists() else {}
    cands = candidates(syms)
    print(len(cands), "candidates after name exclusions", flush=True)
    for i, s in enumerate(cands, 1):
        if s in have:
            continue
        rows = s3_list(f"data/futures/um/monthly/aggTrades/{s}/", sizes=True)
        have[s] = {k.rsplit("-aggTrades-", 1)[1][:7]: n for k, n in rows if "-aggTrades-" in k and k.endswith(".zip")}
        if i % 50 == 0:
            out.write_text(json.dumps(have))
            print(i, flush=True)
    out.write_text(json.dumps(have))


def kl_job(s, m):
    d = raw_dir("kl4h")
    return (f"{VISION}/data/futures/um/monthly/klines/{s}/4h/{s}-4h-{m}.zip", str(d / f"{s}-4h-{m}.zip"))


def rank():
    pre = json.loads((raw_dir("listing") / "prefilter.json").read_text())
    jobs = sorted({kl_job(s, month_add(m, -1)) for m, ss in pre.items() for s in ss})
    curl_batch(jobs, "rank", streams=2)


def members():
    uni = json.loads((raw_dir("listing") / "universe.json").read_text())
    syms = json.loads((raw_dir("listing") / "symbols.json").read_text())
    kl, fund, met = set(), set(), set()
    dk, dfu, dme = raw_dir("kl4h"), raw_dir("funding"), raw_dir("metrics")
    for m, ss in uni.items():
        for s in ss:
            months = set(syms[s]["kl_months"])
            for k in (-2, -1, 0):
                mm = month_add(m, k)
                if mm in months:
                    kl.add(kl_job(s, mm))
                if k >= -1:
                    fund.add((f"{VISION}/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{mm}.zip",
                              str(dfu / f"{s}-fundingRate-{mm}.zip")))
            if m == "2026-11":  # no monthly candle file yet: the daily files
                for day in range(1, 31):
                    ds = f"2026-11-{day:02d}"
                    kl.add((f"{VISION}/data/futures/um/daily/klines/{s}/4h/{s}-4h-{ds}.zip",
                            str(dk / f"{s}-4h-{ds}.zip")))
            y, mo = map(int, m.split("-"))
            first = date(y, mo, 1) - timedelta(days=8)
            last = min(date(y + (mo == 12), mo % 12 + 1, 1) - timedelta(days=1), LAST_DAY)
            d = first
            while d <= last:
                met.add((s, d.isoformat()))
                d += timedelta(days=1)
    curl_batch(sorted(kl), "kl4h", streams=2)
    curl_batch(sorted(fund), "funding", streams=2)
    # metrics: only days the archive lists (one listing per symbol), to avoid a flood of 404s
    lp = raw_dir("listing") / "metrics_listed.json"
    listed = {s: set(v) for s, v in json.loads(lp.read_text()).items()} if lp.exists() else {}  # a rerun reuses it
    for s in sorted({s for s, _ in met} - set(listed)):
        keys = s3_list(f"data/futures/um/daily/metrics/{s}/")
        listed[s] = {k.rsplit("-metrics-", 1)[1][:10] for k in keys if k.endswith(".zip")}
    # oldest days first, so the development years are complete before the scored years
    jobs = [(f"{VISION}/data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip", str(dme / f"{s}-metrics-{d}.zip"))
            for d, s in sorted((d, s) for s, d in met if d in listed[s])]
    print(f"metrics: {len(met)} member-days wanted, {len(jobs)} listed in the archive", flush=True)
    (raw_dir("listing") / "metrics_listed.json").write_text(json.dumps({s: sorted(v) for s, v in listed.items()}))
    curl_batch(jobs, "metrics", streams=3)


def spot():
    d = raw_dir("spot")
    for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        rows, start = [], 1577836800000  # 2020-01-01
        while True:
            b = get(f"https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1d&startTime={start}&limit=1000")
            part = json.loads(b)
            rows += part
            if len(part) < 1000:
                break
            start = part[-1][0] + 86400000
        (d / f"{s}-1d.json").write_text(json.dumps(rows))
        print(s, len(rows), "daily rows", flush=True)


def other():
    """Comparison only: US Treasury bill rates (2024-2026) and SPY's daily closes (Nasdaq's public quote API)."""
    d = raw_dir("treasury")
    base = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv"
    for y in (2024, 2025, 2026):
        b = get(f"{base}/{y}/all?type=daily_treasury_bill_rates&field_tdr_date_value={y}&page&_format=csv")
        (d / f"bills_{y}.csv").write_bytes(b)
    d = raw_dir("spy")
    # Nasdaq's quote API did not answer this script (no reply in minutes); stockanalysis.com's public API did
    b = get("https://stockanalysis.com/api/symbol/e/spy/history?range=5Y&period=Daily")
    (d / "SPY_sa.json").write_bytes(b)
    print("treasury and SPY saved", flush=True)


if __name__ == "__main__":
    {"aggsizes": aggsizes, "rank": rank, "members": members, "spot": spot, "other": other}[sys.argv[1]]()
