"""The search: every variant is in REG (the registry is the count). Stage 1 scores them on the CHOOSE weeks only
(Aug 10-30), at 2 s and at 3 s latency. `python search.py choose` prints that. `python search.py check NAME...`
scores the named ones on the check weeks (Aug 31 - Sep 13); the names checked are logged in out/checked.json.

The choosing score, fixed before stage 1 ran: the average of the mean and the mean without the top 1%, over the
2 s and the 3 s latency, on the choose weeks; and each of the 3 choose weeks must be up at 2 s."""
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

REG: dict = {}           # name -> (params overrides, position cap or None)


def reg(name, cap=None, **kw):
    assert name not in REG, name
    REG[name] = (kw, cap)


# filters (features: lc.features, the tape up to the triggering trade)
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
    "85% to 99% in 15 s or less": lambda f: f["climb85_s"] <= 15,
    "85% to 99% in 60 s or less": lambda f: f["climb85_s"] <= 60,
    "85% to 99% in more than 5 s": lambda f: f["climb85_s"] > 5,
    "85% to 99% in more than 15 s": lambda f: f["climb85_s"] > 15,
    "not 15% under its high at first look": lambda f: not f["under15"],
    "20+ SOL of buys in the last 60 s": lambda f: f["buysol60"] >= 20,
}

reg("BASE 99% stop20 tp1.7 agent294")
for x in (0.97, 0.98, 0.985, 0.995, 0.997):
    reg(f"entry {x:g}", x=x)
for d in (None, 0.10, 0.15, 0.30):
    reg(f"curve stop {d}", curve_drop=d)
for t in (30, 60, 120, 300):
    reg(f"curve time stop {t} s", curve_time=float(t))
for x in (1.3, 1.4, 1.5, 2.0, 2.5):
    reg(f"tp {x:g}", tps=((x, 1.0),))
reg("no tp (agent only)", tps=())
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

# ---- stage 2: combinations of what stage 1 chose (added after stage 1 was read; counted)
STAGE2: dict = {}


def reg2(name, cap=None, **kw):
    reg(name, cap, **kw)
    STAGE2[name] = 1


def score(coins, name, lat=2.0):
    kw, cap = REG[name]
    rows = lc.run(coins, lc.params(**{"lat": lat, **kw}))
    if cap:
        rows = lc.cap_positions(rows, cap)
    return rows


def stat(rows):
    wk = defaultdict(list)
    for r in rows:
        wk[qlab.week_of(r["day"])].append(r["ret"])
    return {"n": len(rows), "mean": lc.mean(rows), "wo": lc.wo_top(rows),
            "weeks": [round(sum(v) / len(v), 2) for _, v in sorted(wk.items())]}


def choose(names=None):
    coins = [c for c in data.load() if c["day"] <= data.CHOOSE_TO]
    res = {}
    print(f"{'variant':52s} {'n':>5s} {'mean2':>7s} {'wo2':>7s} {'mean3':>7s} {'wo3':>7s} {'SCORE':>7s}  weeks(2 s)")
    for name in (names or REG):
        a, b = stat(score(coins, name, 2.0)), stat(score(coins, name, 3.0))
        s = (a["mean"] + a["wo"] + b["mean"] + b["wo"]) / 4
        res[name] = {"lat2": a, "lat3": b, "score": s}
        print(f"{name:52s} {a['n']:5d} {a['mean']:+7.2f} {a['wo']:+7.2f} {b['mean']:+7.2f} {b['wo']:+7.2f} {s:+7.2f}  {a['weeks']}",
              flush=True)
    p = OUT / "choose.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(res)
    p.write_text(json.dumps(old, indent=1))


def check(names):
    coins = [c for c in data.load() if c["day"] > data.CHOOSE_TO]
    p = OUT / "checked.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    print(f"{'variant':52s} {'n':>5s} {'mean2':>7s} {'wo2':>7s} {'mean3':>7s} {'wo3':>7s}  weeks(2 s)")
    for name in names:
        a, b = stat(score(coins, name, 2.0)), stat(score(coins, name, 3.0))
        old[name] = {"lat2": a, "lat3": b}
        print(f"{name:52s} {a['n']:5d} {a['mean']:+7.2f} {a['wo']:+7.2f} {b['mean']:+7.2f} {b['wo']:+7.2f}  {a['weeks']}")
    p.write_text(json.dumps(old, indent=1))


import stage2  # noqa: E402,F401  (registers the combinations)

if __name__ == "__main__":
    if sys.argv[1] == "choose":
        choose(sys.argv[2:] or None)
    elif sys.argv[1] == "choose2":
        choose(list(STAGE2))
    elif sys.argv[1] == "check":
        check(sys.argv[2:])
    elif sys.argv[1] == "count":
        print(len(REG))
