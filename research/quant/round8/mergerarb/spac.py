"""B: SPAC trust arbitrage, exactly as PLAN.md section 4 (with its amendments). The engine shared by fit and score.

Per SPAC: dates from filings (IPO, vote V, completion D), the actual traded price (Yahoo's split-adjusted close
turned back with its split events), the trust value per share (TPS) from XBRL known at each day, the decision day T.
"""
import bisect
import datetime as dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import universe as U  # noqa: E402

D = dt.date.fromisoformat
BUY_COST = 0.005      # 0.25% half-spread + $1 on a $400 position
SELL_COST = 0.005
TAX_KEEP = 0.79       # trust interest kept after the 21% US corporate tax
TPS_LO, TPS_HI = 9.50, 11.50
GUARD = 0.98          # exit by sale when close(T) < 0.98 x the estimated redemption value
FALLBACK_TPS = 10.0
METHOD3_FROM = dt.date(2021, 9, 30)
REPORT_FORMS = {"10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT"}
TRUST_US = ["us-gaap:AssetsHeldInTrustNoncurrent", "us-gaap:AssetsHeldInTrust", "us-gaap:AssetsHeldInTrustCurrent"]
FLOW_WORDS = ("Withdraw", "Deposit", "Proceeds", "Interest", "Income", "Payment", "Extension", "Transfer",
              "Redeem", "Redemption", "Dividend", "Gain", "Loss", "Change", "Increase", "Decrease")
DELIST_ENDS = {"15-12B", "15-12G", "15-15D"}
SHARE_WORDS = ("Redempt", "Redeem", "Conversion", "SubjectTo")
SHARE_EXCLUDE = ("Redeemed", "Redemptions", "Authorized", "Issued", "Weighted", "Average", "Forfeit", "Exercis",
                 "Granted", "Withdraw", "Tender", "Elect", "Sold", "Sale", "Purchase", "Increase", "Decrease",
                 "Period", "Converted", "Founder", "Sponsor", "ClassB", "Warrant", "Right", "Unit", "Private",
                 "NonRedeemable", "Nonredeemable", "NotSubject", "Income", "Loss", "Earnings")


def unsplit(dates, close, splits):
    """Actual traded price: Yahoo's close times the ratio (numerator/denominator) of every later split."""
    f = np.ones(len(dates))
    for sd, num, den in splits:
        for i, d in enumerate(dates):
            if d < sd:
                f[i] *= num / den
    return close * f


def instant(facts, tag, unit):
    """{end date: (value, earliest filed date)} of instant facts from 10-Q/10-K filings."""
    out = {}
    for start, end, val, form, filed in facts.get(tag, {}).get(unit, []):
        if start is not None or form not in REPORT_FORMS or val is None:
            continue
        e, f = D(end), D(filed)
        if e not in out or f < out[e][1]:
            out[e] = (float(val), f)
    return out


def tps_series(facts):
    """Kept TPS values: sorted list of (quarter end, value, filed, method)."""
    by = {}
    m1 = instant(facts, "us-gaap:TemporaryEquityRedemptionPricePerShare", "USD/shares")
    for e, (v, f) in m1.items():
        by.setdefault(e, []).append((1, v, f))
    sh = instant(facts, "us-gaap:TemporaryEquitySharesOutstanding", "shares")
    car = instant(facts, "us-gaap:TemporaryEquityCarryingAmountAttributableToParent", "USD")
    for e in set(sh) & set(car):
        if sh[e][0] > 0:
            by.setdefault(e, []).append((2, car[e][0] / sh[e][0], max(sh[e][1], car[e][1])))
    trust_tags = TRUST_US + sorted(t for t in facts if not t.startswith("us-gaap:")
                                   and ("HeldInTrust" in t or "TrustAccount" in t)
                                   and not any(w in t.split(":")[1] for w in FLOW_WORDS))
    for t in trust_tags:
        tr = instant(facts, t, "USD")
        for e in set(tr) & set(sh):
            if sh[e][0] > 0 and e >= METHOD3_FROM:  # Amendment 5: earlier, only part of the shares sat there
                by.setdefault(e, []).append((3, tr[e][0] / sh[e][0], max(tr[e][1], sh[e][1])))
    # Amendment 3: company tags for the redeemable shares, used only where (1)-(3) give nothing
    co = sorted(t for t in facts if not t.startswith("us-gaap:") and any(w in t for w in SHARE_WORDS)
                and not any(w in t.split(":")[1] for w in SHARE_EXCLUDE))
    for t in co:
        for e, (v, f) in instant(facts, t, "USD/shares").items():
            by.setdefault(e, []).append((4, v, f))
    for t in co:
        cs = instant(facts, t, "shares")
        for num_tags, method in ((["us-gaap:TemporaryEquityCarryingAmountAttributableToParent"], 5),
                                 (trust_tags, 6)):
            for nt in num_tags:
                nu = instant(facts, nt, "USD")
                for e in set(nu) & set(cs):
                    if cs[e][0] > 0:
                        by.setdefault(e, []).append((method, nu[e][0] / cs[e][0], max(nu[e][1], cs[e][1])))
    out = []
    for e, cands in by.items():
        for method, v, f in sorted(cands, key=lambda x: x[0]):
            if TPS_LO <= v <= TPS_HI:
                out.append((e, v, f, method))
                break
    return sorted(out)


class Cash:
    """T-bill index on the trading calendar, for growing TPS and for idle cash."""

    def __init__(self, cal, rf):
        self.cal = cal
        self.idx = C.cash_index(cal, rf)

    def at(self, d):
        i = bisect.bisect_right(self.cal, d) - 1
        return self.idx[max(i, 0)]

    def grow(self, a, b, keep=TAX_KEEP):
        """Trust growth from date a to date b at keep x the T-bill rate."""
        if b <= a:
            return 1.0
        return (self.at(b) / self.at(a)) ** keep


def tps_known(series, t, cash):
    """TPS a trader could know on day t: the latest kept value filed before t, grown to t; else $10.00."""
    best = None
    for e, v, f, m in series:
        if f < t and (best is None or e > best[0]):
            best = (e, v)
    if best is None:
        return 10.0
    return best[1] * cash.grow(best[0], t)


def tps_at(series, v_date, cash):
    """TPS at the vote: the latest kept value with a quarter end before V, grown to V; None if there is none."""
    prior = [(e, v) for e, v, f, m in series if e < v_date]
    if not prior:
        return None
    e, v = max(prior)
    return v * cash.grow(e, v_date)


def build(cal, rf):
    """Every SPAC in the universe with its filing dates, ticker, usability and (if usable) its daily price series
    on the trading calendar. Returns (list of SPAC dicts, coverage counts)."""
    sb = U.subs("subs_spac")
    xb = {}
    for name in ("xbrl", "xbrl2"):  # xbrl2: Amendment 3's company share tags, merged in
        path = os.path.join(C.SCRATCH, name, "facts.jsonl")
        if os.path.exists(path):
            for line in open(path):
                r = json.loads(line)
                xb.setdefault(r["cik"], {}).update(r["facts"])
    cash = Cash(cal, rf)
    out = []
    for u in U.spacs():
        s = sb.get(u["cik"])
        rec = {"cik": u["cik"], "name": u["name"], "ipo": D(u["ipo"]), "status": "no_filings", "usable": False}
        out.append(rec)
        if not s or s.get("missing"):
            continue
        fl = sorted((D(d), f, set((it or "").split(","))) for f, d, it in s["filings"])
        ipo = rec["ipo"]
        d506 = [d for d, f, it in fl if d > ipo and f.startswith("8-K") and "5.06" in it]
        rec["ticker"] = U.common_ticker(s.get("tickers"))
        if d506:
            dd = min(d506)
            votes = [d for d, f, it in fl if dd - dt.timedelta(days=45) <= d <= dd and f.startswith("8-K")
                     and "5.07" in it]
            rec["D"] = dd
            if votes:
                rec["V"] = max(votes)
            else:
                k = bisect.bisect_left(cal, dd)
                rec["V"] = cal[max(k - 3, 0)]
            k = bisect.bisect_left(cal, rec["V"])
            rec["T"] = cal[max(k - 6, 0)]
            rec["status"] = "merged"
        elif s.get("sic") == "6770" and rec["ticker"] and not any(f in DELIST_ENDS for d, f, it in fl if d > ipo):
            rec["status"] = "pending"
            rec["T"] = None
        else:
            rec["status"] = "liquidated_or_other"
        if not rec["ticker"]:
            rec["status"] += "_no_ticker"
            continue
        if rec["status"] not in ("merged", "pending"):
            continue  # no 8-K 5.06 and no longer a listed SPAC: cannot enter (PLAN section 4)
        y = C.yahoo("yahoo_spac", rec["ticker"])
        if not y:
            rec["why"] = "no_yahoo_history"
            continue
        price = unsplit(y["dates"], y["close"], y["splits"])
        last = rec["T"] or C.END
        win = [(d, p) for d, p in zip(y["dates"], price) if ipo <= d <= last]
        pre = [p for d, p in win if d < last] if rec["T"] else [p for d, p in win]
        if len(pre) < 20:
            rec["why"] = "fewer_than_20_closes"
            continue
        if min(pre) < 5 or max(pre) > 50:
            rec["why"] = "prices_outside_5_50"
            continue
        rec["usable"] = True
        rec["px"] = dict(win)
        rec["tps"] = tps_series(xb.get(u["cik"], {}))
        if rec["T"]:
            rec["tps_v"] = tps_at(rec["tps"], rec["V"], cash)
    return out, cash


def close_on(px, d):
    """The last close on or before d (None before the first)."""
    ks = [k for k in px if k <= d]
    return px[max(ks)] if ks else None


def exit_plan(sp, cash):
    """(exit kind, value per share, cash date) for a merged SPAC; None for pending ones."""
    if not sp["T"]:
        return None
    cT = close_on(sp["px"], sp["T"])
    tv = sp.get("tps_v") or FALLBACK_TPS  # Amendment 5: no XBRL value -> the same $10.00 as the entry signal
    if cT < GUARD * tv:
        return ("sale", cT * (1 - SELL_COST), sp["T"], cT, tv)
    return ("redeem", tv, sp["D"], cT, tv)


def entry_day(sp, cash, y, start, stop, days=None):
    """First trading day t in [start, stop] (and before T) with close <= TPS_known(t) x (1 - y)."""
    last = sp["T"] or C.END
    for d in sorted(sp["px"]):
        if d < start or d > stop or (sp["T"] and d >= last):
            continue
        if days is not None and d not in days:
            continue
        if sp["px"][d] <= tps_known(sp["tps"], d, cash) * (1 - y):
            return d
    return None


def position_values(sp, t0, cal, cash, exit_mode="primary"):
    """Daily value (per $1 invested at t0's close, costs included) of a position, on calendar days t0..end.
    exit_mode: primary (PLAN: redeem unless the guard trips; marked at min(close, TPS known that day), Amendment 5),
    sale (always sell at close(T); market marks), best (the better of the two at T; market marks).
    Returns (list of (date, value)), info dict."""
    px = sp["px"]
    shares = 1 / (px[t0] * (1 + BUY_COST))
    plan = exit_plan(sp, cash)
    cap = exit_mode == "primary"
    vals = []
    i0 = bisect.bisect_left(cal, t0)
    last_px = px[t0]

    def mark(d, p):
        return min(p, tps_known(sp["tps"], d, cash)) if cap else p

    if plan is None:  # pending: marked to the last close
        for d in cal[i0:]:
            last_px = px.get(d, last_px)
            vals.append((d, shares * mark(d, last_px)))
        return vals, {"kind": "open", "exit_value": vals[-1][1], "end": cal[-1]}
    kind, xv, xdate, cT, tv = plan
    if exit_mode == "sale":
        kind, xv, xdate = "sale", cT * (1 - SELL_COST), sp["T"]
    elif exit_mode == "best" and cT * (1 - SELL_COST) > tv:
        kind, xv, xdate = "sale", cT * (1 - SELL_COST), sp["T"]
    for d in cal[i0:]:
        if d < sp["T"]:
            last_px = px.get(d, last_px)
            vals.append((d, shares * mark(d, last_px)))
        elif d <= xdate:
            vals.append((d, shares * xv))
        else:
            break
    if not vals:
        vals.append((t0, shares * xv))
    return vals, {"kind": kind, "exit_value": shares * xv, "end": xdate, "cT": cT, "tps_v": tv}


def pooled(positions, cal, rf_daily, start, end):
    """Equal weight among open positions each day; T-bills on days with none. positions: list of value lists.
    Returns daily index on cal[start..end] and the count of open positions per day."""
    i_s, i_e = bisect.bisect_left(cal, start), bisect.bisect_right(cal, end)
    days = cal[i_s:i_e]
    pos = {d: k for k, d in enumerate(days)}
    nd = len(days)
    ssum = np.zeros(nd)
    cnt = np.zeros(nd)
    for vals in positions:
        prev = 1.0
        for d, v in vals:
            k = pos.get(d)
            if k is not None:
                ssum[k] += v / prev - 1
                cnt[k] += 1
            prev = v
    idx = np.ones(nd)
    rfs = sorted(rf_daily)
    for k in range(1, nd):
        if cnt[k] > 0:
            r = ssum[k] / cnt[k]
        else:
            j = bisect.bisect_right(rfs, days[k - 1]) - 1
            r = rf_daily[rfs[max(j, 0)]]
        idx[k] = idx[k - 1] * (1 + r)
    return days, idx, cnt


def trades(spacs, cal, cash, y, start, stop, exit_mode="primary"):
    """One trade per usable SPAC: its first qualifying day in [start, stop]."""
    out = []
    for sp in spacs:
        if not sp["usable"]:
            continue
        t0 = entry_day(sp, cash, y, start, stop)
        if t0 is None:
            continue
        vals, info = position_values(sp, t0, cal, cash, exit_mode)
        out.append({"cik": sp["cik"], "name": sp["name"], "ticker": sp["ticker"], "t0": t0, "price": sp["px"][t0],
                    "tps_known": tps_known(sp["tps"], t0, cash), "vals": vals, **info})
    return out
