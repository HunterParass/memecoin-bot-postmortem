"""The search around the auditor's version (the rule on the scanner's own 5-s clock). Every variant is in REG (the
registry is the count). `python search_poll.py choose [names]` scores them on the CHOOSE weeks only (Aug 10-30);
`python search_poll.py check NAME...` scores the named ones on the check weeks (Aug 31 - Sep 13) and logs them in
out/poll_checked.json.

The scanner's 5-s grid has no meaningful phase (the bot's clock isn't tied to :00, :05...), so each variant is
scored on all 5 phases and pooled: 5 times the looks on the same coins, less luck from where a look happens to fall.

The choosing score, the same as search.py's and fixed before this ran: the average of the mean and the mean without
the top 1%, over the 2 s and the 3 s latency, on the choose weeks; each of the 3 choose weeks up at 2 s."""
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
PERIOD, LAG = 5.0, 1.0
REG: dict = {}           # name -> (params overrides, position cap or None)


def reg(name, cap=None, **kw):
    assert name not in REG, name
    REG[name] = (kw, cap)


F = {
    "no sell in the last 5 s": lambda f: f["sells5"] == 0,
    "a sell in the last 5 s": lambda f: f["sells5"] >= 1,
    "4+ trades in the last 5 s": lambda f: f["n5"] >= 4,
    "8+ trades in the last 5 s": lambda f: f["n5"] >= 8,
    "20+ trades in the last 60 s": lambda f: f["n60"] >= 20,
    "40+ trades in the last 60 s": lambda f: f["n60"] >= 40,
    "80+ trades in the last 60 s": lambda f: f["n60"] >= 80,
    "buy share 60 s under 0.7": lambda f: f["buyshare60"] < 0.7,
    "buy share 60 s 0.6+": lambda f: f["buyshare60"] >= 0.6,
    "buy share 60 s under 0.9": lambda f: f["buyshare60"] < 0.9,
    "85% to the look in 15 s or less": lambda f: f["climb85_s"] <= 15,
    "85% to the look in 60 s or less": lambda f: f["climb85_s"] <= 60,
    "85% to the look in more than 5 s": lambda f: f["climb85_s"] > 5,
    "85% to the look in more than 15 s": lambda f: f["climb85_s"] > 15,
    "not 15% under its high at first look": lambda f: not f["under15"],
    "20+ SOL of buys in the last 60 s": lambda f: f["buysol60"] >= 20,
}
LADDERS = {
    "half 1.4 / half 1.8": ((1.4, 0.5), (1.8, 0.5)),
    "half 1.5 / half 2.0": ((1.5, 0.5), (2.0, 0.5)),
    "half 1.3 / half 1.7": ((1.3, 0.5), (1.7, 0.5)),
    "half 1.5 / half 2.5": ((1.5, 0.5), (2.5, 0.5)),
    "half 1.7 / half 2.5": ((1.7, 0.5), (2.5, 0.5)),
    "half 1.7 / half agent": ((1.7, 0.5),),
    "half 1.5 / half agent": ((1.5, 0.5),),
    "thirds 1.4 / 1.7 / 2.2": ((1.4, 1 / 3), (1.7, 1 / 3), (2.2, 1 / 3)),
}

reg("POLL BASE 5-s look 99% stop20 tp1.7 agent294")
for x in (0.97, 0.98, 0.985, 0.995, 0.997):
    reg(f"entry {x:g}", x=x)
for per in (2.0, 3.0, 10.0):
    reg(f"a look every {per:g} s", _period=per)
for lag in (0.0, 2.0, 3.0):
    reg(f"the look sees to {lag:g} s ago", _lag=lag)
for d in (None, 0.10, 0.15, 0.30):
    reg(f"curve stop {d}", curve_drop=d)
for t in (30, 60, 120, 300):
    reg(f"curve time stop {t} s", curve_time=float(t))
for x in (1.3, 1.4, 1.5, 2.0, 2.5):
    reg(f"tp {x:g}", tps=((x, 1.0),))
reg("no tp (agent only)", tps=())
for k, v in LADDERS.items():
    reg(f"ladder {k}", tps=v)
for a in (60, 120, 180, 240, 270):
    reg(f"agent sale from g+{a} s", agent_from=float(a))
for s in (0.6, 0.7, 0.8):
    reg(f"pool stop {s:g}x", pool_stop=s)
for k, fn in F.items():
    reg(f"filter: {k}", filt=fn)
reg("night too", night=True)
reg("1 position at most", cap=1)
reg("2 positions at most", cap=2)

STAGE2: dict = {}


def reg2(name, cap=None, **kw):
    reg(name, cap, **kw)
    STAGE2[name] = 1


def rows_of(coins, name, lat=2.0, phases=range(5)):
    """The variant's trades on each phase of the grid: [(phase, rows)]."""
    kw, cap = REG[name]
    kw = dict(kw)
    period, lag = kw.pop("_period", PERIOD), kw.pop("_lag", LAG)
    out = []
    for ph in phases:
        if ph >= period:
            continue
        rows = lc.run(coins, lc.params(**{"lat": lat, "poll": (period, float(ph), lag), **kw}))
        if cap:
            rows = lc.cap_positions(rows, cap)
        out.append((ph, rows))
    return out


def stat(byphase):
    rows = [r for _, v in byphase for r in v]
    wk = defaultdict(list)
    for r in rows:
        wk[qlab.week_of(r["day"])].append(r["ret"])
    # the mean without the top 1%: by phase, then averaged (a jackpot coin is in every phase)
    wo = sum(lc.wo_top(v) for _, v in byphase) / len(byphase)
    return {"n": len(rows) / len(byphase), "mean": lc.mean(rows), "wo": wo,
            "weeks": [round(sum(v) / len(v), 2) for _, v in sorted(wk.items())],
            "phases": [round(lc.mean(v), 2) for _, v in byphase]}


def table(coins, names, path):
    res = {}
    print(f"{'variant':50s} {'n/ph':>5s} {'mean2':>7s} {'wo2':>7s} {'mean3':>7s} {'wo3':>7s} {'SCORE':>7s}  weeks(2 s)  phases(2 s)")
    for name in names:
        a, b = stat(rows_of(coins, name, 2.0)), stat(rows_of(coins, name, 3.0))
        s = (a["mean"] + a["wo"] + b["mean"] + b["wo"]) / 4
        res[name] = {"lat2": a, "lat3": b, "score": s}
        print(f"{name:50s} {a['n']:5.0f} {a['mean']:+7.2f} {a['wo']:+7.2f} {b['mean']:+7.2f} {b['wo']:+7.2f} {s:+7.2f}  "
              f"{a['weeks']}  {a['phases']}", flush=True)
    old = json.loads(path.read_text()) if path.exists() else {}
    old.update(res)
    path.write_text(json.dumps(old, indent=1))


import stage2_poll  # noqa: E402,F401  (registers the combinations)

if __name__ == "__main__":
    if sys.argv[1] == "choose":
        table([c for c in data.load() if c["day"] <= data.CHOOSE_TO], sys.argv[2:] or [n for n in REG if n not in STAGE2],
              OUT / "poll_choose.json")
    elif sys.argv[1] == "choose2":
        table([c for c in data.load() if c["day"] <= data.CHOOSE_TO], list(STAGE2), OUT / "poll_choose.json")
    elif sys.argv[1] == "check":
        table([c for c in data.load() if c["day"] > data.CHOOSE_TO], sys.argv[2:], OUT / "poll_checked.json")
    elif sys.argv[1] == "count":
        print(len(REG))
