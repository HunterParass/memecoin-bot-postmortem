"""Download Yahoo daily histories (close, volume, dividends, splits) into a scratch folder, gently (~1.5 s a request).

Used only for prices before Nasdaq's 10-year window (before Nov 28, 2016) and for the SPY/AGG/MUB benchmarks.
Usage: python -I fetch_yahoo.py <out-folder> <ticker,ticker,...|@file-with-one-ticker-a-line>
Each ticker is saved as <out-folder>/<ticker>.json (raw chart JSON); tickers already saved are skipped (resume).
A "no data" answer is saved too (it is a result: the symbol has no history on Yahoo).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

END = 1796083200  # 2026-11-30 00:00 UTC


def main(d, spec):
    os.makedirs(d, exist_ok=True)
    tickers = [x.strip() for x in open(spec[1:]) if x.strip()] if spec.startswith("@") else spec.split(",")
    fails = 0
    for i, t in enumerate(tickers):
        out = os.path.join(d, t.replace("^", "_").replace("/", "_") + ".json")
        if os.path.exists(out):
            continue
        for k in range(4):
            host = f"query{1 + k % 2}.finance.yahoo.com"
            url = f"https://{host}/v8/finance/chart/{t}?period1=0&period2={END}&interval=1d&events=div,split"
            try:
                body = net.get(url, tries=1, pause=1.5, ok404=True)
            except RuntimeError:
                time.sleep(30 * (k + 1))
                continue
            if body is None:  # 404: Yahoo's answer for an unknown or delisted symbol
                body = json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}).encode()
            try:
                json.loads(body)["chart"]
            except Exception:
                time.sleep(30 * (k + 1))
                continue
            with open(out, "wb") as f:
                f.write(body)
            fails = 0
            break
        else:
            print("gave up:", t, file=sys.stderr, flush=True)
            fails += 1
            if fails >= 5:  # rate-limited: stop rather than hammer a shared service
                sys.exit("stopping: 5 symbols in a row failed")
        if i % 50 == 0:
            print(i, len(tickers), time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
