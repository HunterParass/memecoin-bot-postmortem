"""Build the daily panel (PLAN.md sections 3-4): per trust and trading day, price, high, low, volume, coin per share,
the coin's 16:00 New York price in dollars, NAV and P/NAV; plus each coin's and perp's 16:00 prices, hourly perp
highs and funding. Data checks go to checks.json here (counts only, no returns). The panel is pickled to scratch.

Usage: python -I -B prepare.py <scratch-root>
"""
import datetime as dt
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

# Amendment 4: first date Yahoo shows unscaled, and the ex-distribution day (ETHE kept the mini shares' value)
SPINOFF = {"GBTC": (dt.date(2024, 7, 30), None), "ETHE": (dt.date(2024, 7, 23), dt.date(2024, 7, 18))}
SPINOFF_FIX = C.FIX


def main(root):
    checks = {}
    anchors = C.load_json_here("anchors.json")
    spy, _, _ = C.load_yahoo(os.path.join(root, "yahoo_spy", "SPY.json"))
    cal = sorted(spy)
    checks["calendar"] = [cal[0], cal[-1], len(cal)]

    # coins: 16:00 New York price in dollars on every calendar trading day
    usdc = C.load_hourly(os.path.join(root, "binance_spot"), "USDCUSDT")
    coin_px, perp_px, perp_hourly, funding = {}, {}, {}, {}
    usdc_missing = 0
    usd_per_usdt = {}
    for day in cal:
        u = C.price_at(usdc, day)
        if u is None:
            usdc_missing += 1 if day >= dt.date(2018, 12, 15) else 0
            u = 1.0
        usd_per_usdt[day] = 1.0 / u
    checks["usdc_hours_missing_after_dec2018"] = usdc_missing
    for coin in C.COINS:
        sym = coin + "USDT"
        hs = C.load_hourly(os.path.join(root, "binance_spot"), sym)
        px = {}
        miss = 0
        for day in cal:
            p = C.price_at(hs, day)
            if p is None:
                miss += 1
                continue
            px[day] = p * usd_per_usdt[day]
        coin_px[coin] = px
        hp = C.load_hourly(os.path.join(root, "binance_perp"), sym)
        perp_hourly[coin] = hp
        perp_px[coin] = {day: C.price_at(hp, day) for day in cal if C.price_at(hp, day) is not None}
        funding[coin] = C.load_funding(os.path.join(root, "binance_funding"), sym)
        checks.setdefault("coins", {})[coin] = {
            "spot_hours": len(hs), "spot_first_day": min(px) if px else None, "spot_days_missing_in_span":
            sum(1 for x in cal if px and min(px) <= x <= max(px) and x not in px),
            "perp_hours": len(hp), "perp_first_day": min(perp_px[coin]) if perp_px[coin] else None,
            "funding_rows": len(funding[coin]),
            "funding_first": dt.datetime.fromtimestamp(funding[coin][0][0] / 1000, C.UTC).date()
            if funding[coin] else None,
            "funding_last": dt.datetime.fromtimestamp(funding[coin][-1][0] / 1000, C.UTC).date()
            if funding[coin] else None}

    panel = {}
    spin = {}
    calset = set(cal)
    for t, (ysym, cik, coin, a12, s1) in C.TRUSTS.items():
        rows, divs, splits = C.load_yahoo(os.path.join(root, "yahoo", ysym + ".json"))
        a = anchors[t]
        anc = [(C.d(e), h) for e, h, _ in a["anchors"]]
        listed = C.d(a12) if a12 else None
        hfun = C.interp_h(anc, a["first_stated_fee"], listed)
        ck = {"yahoo_rows": len(rows), "first": min(rows), "last": max(rows),
              "rows_off_calendar": sum(1 for x in rows if x not in calset), "divs": divs,
              "splits": splits}
        # split continuity: the close's day-on-day ratio around each Yahoo split (1 means split-adjusted)
        days = sorted(rows)
        cont = []
        for sd, ratio in splits:
            before = [x for x in days if x < sd]
            after = [x for x in days if x >= sd]
            if before and after:
                cont.append((sd, ratio, round(rows[after[0]]["close"] / rows[before[-1]]["close"], 3)))
        ck["split_day_close_ratio"] = cont
        if SPINOFF_FIX and t in SPINOFF:
            # Amendment 4: Yahoo scales prices before the Jul 2024 mini-trust spin-offs down by a factor f
            unadj_from, ex_day = SPINOFF[t]
            if t == "GBTC":
                # GBTC traded as an ETF at NAV from Feb to Jul 2024: its measured P/NAV there is f
                h_all = C.interp_h(anc, a["first_stated_fee"])
                w = [rows[x]["close"] / (h_all(x) * coin_px[coin][x]) for x in days
                     if dt.date(2024, 2, 1) <= x <= dt.date(2024, 7, 29) and coin_px[coin].get(x)]
                spin["f"] = sorted(w)[len(w) // 2]
                spin["f_window_days"] = len(w)
            f = spin["f"]
            rows = {x: ({**v, "close": v["close"] / f, "high": v["high"] / f, "low": v["low"] / f}
                        if x < unadj_from else v) for x, v in rows.items()}
            if ex_day is not None:
                # the spun-off share of coins (from the anchors around the spin-off, net of the fee)
                (e0, h0), (e1, h1) = [(e, h) for e, h in anc if e in (dt.date(2024, 6, 30), dt.date(2024, 9, 30))]
                share = 1 - (h1 / h0) / (1 - a["first_stated_fee"] / 365) ** (e1 - e0).days
                spin[t + "_share"] = share
                h_ex = hfun(ex_day) * coin_px[coin][ex_day]
                divs = sorted(divs + [(ex_day, share * h_ex)])
                hfun0 = hfun

                def hfun(x, hfun0=hfun0, ex_day=ex_day, share=share):
                    return hfun0(x) * (1 - share if x >= ex_day else 1.0)
            ck["spinoff_fix"] = {"f": f, "unadjusted_from": unadj_from, "ex_day": ex_day, "divs": divs}
        out = {}
        for day in days:
            if day not in calset:
                continue
            r = dict(rows[day])
            r["h"] = hfun(day)
            cp = coin_px[coin].get(day)
            r["coin"] = cp
            r["ratio"] = r["close"] / (r["h"] * cp) if cp else None
            out[day] = r
        # bad prints: one-day P/NAV spikes (PLAN.md section 10)
        spikes = 0
        dd = [x for x in sorted(out) if out[x]["ratio"]]
        for i in range(1, len(dd) - 1):
            r0, r1, r2 = (out[dd[j]]["ratio"] for j in (i - 1, i, i + 1))
            if abs(r1 / r0 - 1) > 0.25 and abs(r1 / r2 - 1) > 0.25 and abs(r2 / r0 - 1) < 0.10:
                out[dd[i]]["spike"] = True
                spikes += 1
        bad = sum(1 for x in dd if not 0.1 <= out[x]["ratio"] <= 20)
        ck.update({"days_with_nav": len(dd), "first_day_with_nav": dd[0] if dd else None, "spikes": spikes,
                   "ratio_out_of_bounds_days": bad, "zero_volume_days": sum(1 for x in out if not out[x]["volume"])})
        checks.setdefault("trusts", {})[t] = ck
        panel[t] = {"rows": out, "divs": divs, "coin": coin, "listed": listed}
        print(t, ck["first"], ck["last"], "nav days", len(dd), "spikes", spikes, "oob", bad,
              "split ratios", cont, flush=True)

    tb = C.load_tbills(os.path.join(root, "treasury"))
    checks["tbill_days"] = [min(tb), max(tb), len(tb)]
    data = {"cal": cal, "panel": panel, "coin_px": coin_px, "perp_px": perp_px, "perp_hourly": perp_hourly,
            "funding": funding, "tbill": tb, "spy": {k: v["close"] for k, v in spy.items()},
            "spy_adj": C.load_yahoo_adj(os.path.join(root, "yahoo_spy", "SPY.json"))}
    os.makedirs(os.path.join(root, "work"), exist_ok=True)
    with open(os.path.join(root, "work", f"panel{C.SUFFIX}.pkl"), "wb") as f:
        pickle.dump(data, f)
    C.save_json(checks, "checks.json")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1])
