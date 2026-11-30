"""Download Deribit's public, keyless inputs into the scratch folder (never the repo), gently (~1 request a second).

Stages (each writes into its own new folder under the scratch root):
  instruments  expired BTC and ETH option lists from history.deribit.com, reduced to a small CSV
  delivery     daily delivery (settlement) prices, btc_usd and eth_usd
  dvol         DVOL (30-day implied volatility index), BTC and ETH, daily
  trades       trades of the option instruments near each target strike on each monthly sale day (PLAN.md section 5)
Usage: python -I fetch_deribit.py <scratch-root> <stage> [...]
Only prices, sizes and timestamps are saved; no account, key or personal data is involved.
"""
import csv
import datetime as dt
import json
import os
import ssl
import sys
import time
import urllib.parse
import urllib.request

UA = "research-script/1.0"
HIST = "https://history.deribit.com/api/v2/public/"
LIVE = "https://www.deribit.com/api/v2/public/"
CA = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"
CTX = ssl.create_default_context(cafile=CA if os.path.exists(CA) else None)
START = dt.date(2019, 1, 1)
LAST_SALE = dt.date(2026, 10, 31)   # the last cycle is the Oct 2026 expiry -> the Nov 27, 2026 expiry
TARGETS = {"BTC": [("C", 1.10), ("C", 1.00), ("P", 1.00)], "ETH": [("C", 1.10)]}
N_NEAR = 3


def get(base, method, params, out=None, tries=6):
    url = base + method + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r:
                body = r.read()
            time.sleep(1.0)
            if out:
                with open(out, "wb") as f:
                    f.write(body)
            return json.loads(body)
        except Exception as e:  # network hiccups and 429s: back off and retry
            print(f"retry {i + 1}: {method} {params}: {e}", file=sys.stderr)
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def newdir(root, name):
    d = os.path.join(root, name)
    if os.path.exists(d) and os.listdir(d):
        sys.exit(f"refusing: {d} is not empty")
    os.makedirs(d, exist_ok=True)
    return d


def stage_instruments(root):
    d = newdir(root, "deribit_instruments")
    for cur in ("BTC", "ETH"):
        raw = os.path.join(d, f"{cur}_raw.json")
        res = get(HIST, "get_instruments", {"currency": cur, "kind": "option", "expired": "true"}, out=raw)["result"]
        with open(os.path.join(d, f"{cur}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["instrument_name", "expiration_ms", "strike", "option_type", "min_trade_amount",
                        "contract_size", "tick_size"])
            for x in res:
                w.writerow([x["instrument_name"], x["expiration_timestamp"], x["strike"], x["option_type"],
                            x.get("min_trade_amount"), x.get("contract_size"), x.get("tick_size")])
        os.remove(raw)   # 80 MB each; the CSV keeps what is needed
        print(cur, len(res), "instruments")


def stage_delivery(root):
    d = newdir(root, "deribit_delivery")
    for idx in ("btc_usd", "eth_usd"):
        recs, off = [], 0
        while True:
            r = get(LIVE, "get_delivery_prices", {"index_name": idx, "offset": off, "count": 1000})["result"]
            recs += r["data"]
            off += len(r["data"])
            if not r["data"] or off >= r["records_total"]:
                break
        with open(os.path.join(d, f"{idx}.json"), "w") as f:
            json.dump(recs, f)
        print(idx, len(recs), "delivery prices")


def stage_dvol(root):
    d = newdir(root, "deribit_dvol")
    end = int(dt.datetime(2026, 11, 30, tzinfo=dt.timezone.utc).timestamp() * 1000)
    for cur in ("BTC", "ETH"):
        rows, hi = [], end
        while True:
            r = get(LIVE, "get_volatility_index_data", {"currency": cur, "start_timestamp": 1546300800000,
                                                        "end_timestamp": hi, "resolution": 86400})["result"]
            rows += r["data"]
            if not r.get("continuation") or not r["data"]:
                break
            hi = r["continuation"]
        with open(os.path.join(d, f"{cur}.json"), "w") as f:
            json.dump(rows, f)
        print(cur, len(rows), "DVOL days")


def monthly_expiries(inst_csv):
    """The last Friday-08:00-UTC option expiry of each month (Deribit's monthly expiry)."""
    by_month = {}
    with open(inst_csv) as f:
        for row in csv.DictReader(f):
            t = dt.datetime.fromtimestamp(int(row["expiration_ms"]) / 1000, dt.timezone.utc)
            if t.weekday() == 4 and t.hour == 8:
                k = (t.year, t.month)
                by_month[k] = max(by_month.get(k, t.date()), t.date())
    return sorted(by_month.values())


def stage_trades(root):
    d = newdir(root, "deribit_trades")
    inst_dir = os.path.join(root, "deribit_instruments")
    for cur, targets in TARGETS.items():
        with open(os.path.join(root, "deribit_delivery", f"{cur.lower()}_usd.json")) as f:
            deliv = {r["date"]: r["delivery_price"] for r in json.load(f)}
        inst = list(csv.DictReader(open(os.path.join(inst_dir, f"{cur}.csv"))))
        exps = monthly_expiries(os.path.join(inst_dir, f"{cur}.csv"))
        sales = [e for e in exps if START <= e <= LAST_SALE]
        for sale in sales:
            nxt = [e for e in exps if e > sale and (e.year, e.month) != (sale.year, sale.month)][0]
            s0 = deliv.get(sale.isoformat())
            if s0 is None:
                print(cur, sale, "no delivery price: skipped")
                continue
            t0 = int(dt.datetime(sale.year, sale.month, sale.day, 8, tzinfo=dt.timezone.utc).timestamp() * 1000)
            t1 = t0 + 24 * 3600 * 1000
            t_noon = t0 + 4 * 3600 * 1000
            code = nxt.strftime("%d%b%y").upper().lstrip("0")
            for typ, m in targets:
                cands = [x for x in inst if x["option_type"] == ("call" if typ == "C" else "put")
                         and x["instrument_name"].split("-")[1] == code]
                cands.sort(key=lambda x: abs(float(x["strike"]) - m * s0))
                for x in cands[:N_NEAR]:
                    name = x["instrument_name"]
                    out = os.path.join(d, f"{sale.isoformat()}_{name}.json")
                    if os.path.exists(out):
                        continue
                    trades, start = [], t0
                    while True:
                        r = get(HIST, "get_last_trades_by_instrument_and_time",
                                {"instrument_name": name, "start_timestamp": start, "end_timestamp": t1,
                                 "count": 1000, "sorting": "asc"})["result"]
                        trades += r["trades"]
                        if not r.get("has_more") or not r["trades"] or r["trades"][-1]["timestamp"] >= t_noon:
                            break
                        start = r["trades"][-1]["timestamp"] + 1
                    keep = [{k: t[k] for k in ("timestamp", "price", "amount", "iv", "index_price", "mark_price",
                                               "direction")} for t in trades]
                    with open(out, "w") as f:
                        json.dump({"sale": sale.isoformat(), "expiry": nxt.isoformat(), "s0": s0,
                                   "instrument": name, "strike": float(x["strike"]), "type": typ, "target": m,
                                   "trades": keep}, f)
            print(cur, sale, "->", nxt, "done", flush=True)


if __name__ == "__main__":
    root = sys.argv[1]
    for st in sys.argv[2:]:
        globals()[f"stage_{st}"](root)
