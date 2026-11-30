"""Download Yahoo daily histories (close, dividends, splits) into a scratch folder, gently (~1.5 s a request).

Usage: python -I fetch_yahoo.py <scratch-root> <folder> <ticker,ticker,...|@file-with-one-ticker-a-line>
Each ticker is saved as <folder>/<ticker>.json (raw chart JSON); tickers already saved are skipped (resume).
A "no data" answer is saved too (it is a result: the symbol has no history on Yahoo).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

END = int(time.time())


def main(root, name, spec):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    if spec.startswith("@"):
        tickers = [x.strip() for x in open(spec[1:]) if x.strip()]
    else:
        tickers = spec.split(",")
    for i, t in enumerate(tickers):
        out = os.path.join(d, t.replace("^", "_").replace("/", "_") + ".json")
        if os.path.exists(out):
            continue
        for k in range(8):
            host = f"query{1 + k % 2}.finance.yahoo.com"
            url = f"https://{host}/v8/finance/chart/{t}?period1=0&period2={END}&interval=1d&events=div,split"
            try:
                body = net.get(url, tries=1, pause=1.5, ok404=True)
            except RuntimeError:
                time.sleep(20 * (k + 1))
                continue
            if body is None:  # 404: Yahoo's answer for an unknown or delisted symbol
                body = json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}).encode()
            try:
                json.loads(body)["chart"]
            except Exception:
                time.sleep(20 * (k + 1))
                continue
            with open(out, "wb") as f:
                f.write(body)
            break
        else:
            print("gave up:", t, file=sys.stderr)
        if i % 100 == 0:
            print(name, i, len(tickers), time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
