"""research/history_research.py (Ideas #400, Nov 15): every research component on the old history's one replay. Each
section on synthetic buys, read against the registered script's own reading of the same rows; the day-block interval
against the studies'; and the command end to end on synthetic day files: labelled, blinded, no verdict file written.
No network."""

import gzip
import importlib.util
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("history_research", RESEARCH / "history_research.py")
hr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hr)
hb, nt, pw, bt, el, wp = hr.hb, hr.nt, hr.pw, hr.bt, hr.el, hr.wp
G = hb.GRAD_PRICE_SOL
DAY = 86400.0
D0 = hb.utc("2026-08-10")          # a Monday


def row(ts, ret, **kw):
    """A buy as history_research.buys_of makes it."""
    r = {"ts": ts, "trig": ts - 60, "day": hr.day_of(ts), "night": nt.is_night(ts), "ret": ret, "ret_book": ret,
         "fixed": ret, "ref": ret, "grad": True, "vol": 40.0, "src": "dune", "exit": ts + 600, "scored": True,
         "sold30": False}
    r.update(kw)
    return r


def book():
    from memebot.cli import boost_book
    from memebot.config import Config

    return boost_book(Config(), None, api=None)


def trade(i, ts, ret, b=None, grad=True, vol=40.0, fee=False, alts=(None, None), policy=None, exit_s=600.0):
    """A closed shadow trade bought at `ts` (its trigger a minute before); `alts`: the 87.5% and 90% variants' results
    ("none" for no buy); `policy`: its result under the hybrid, sold at g+30."""
    from memebot.strategy.boost import FILL_MODEL, ShadowTrade

    g = ts + 300 if grad else None
    t = ShadowTrade(f"M{i:05d}", "M", ts - 60, 0.62 * G, 0.62, ts - 1800, traded=True, exit_ts=ts + exit_s,
                    ret_pct=ret, graduated_at=g, fill_model=FILL_MODEL, decision="bought", entry_ts=ts,
                    entry_price=0.86 * G, features={"tape_vol_5m_sol": vol, "tape_n_trades": 30, "tape_src": "dune",
                                                     "rule_check": "creator fee" if fee else "pass"})
    for name, x in zip(el.ALTS, alts):
        if x == "none":
            t.variants[name] = {"ret": None, "reason": "never reached the entry level on the curve"}
        elif x is not None:
            t.variants[name] = {"ret": x, "reason": "sold", "grad": grad, "entry_frac": 0.9, "to_grad_s": 200.0}
    if policy is not None and b is not None:
        t.policy_key, t.policy_ret_pct, t.policy_src = b.policy_key, policy, "candles"
        t.policy_reason = "hybrid exit: 0.95x at 30s, under 1.1x"
    return t


def test_the_day_block_is_the_studies_own():
    rnd = random.Random(1)
    rows = [{"day": hr.day_of(D0 + d * DAY), "ret": rnd.gauss(-5 if k % 3 == 0 else 3, 20), "s": k % 3 == 0}
            for d in range(15) for k in range(20)]
    p, ci = hr.block(rows, lambda r: r["s"])
    p2, ci2, _ = pw.day_block(rows, lambda r: r["s"], draws=2000)
    assert abs(p - p2) < 1e-9 and abs(ci[0] - ci2[0]) < 2.0 and abs(ci[1] - ci2[1]) < 2.0
    m, mci = hr.block(rows, lambda r: r["s"], diff=False)
    m2, mci2 = pw.mean_block(rows, lambda r: r["s"], draws=2000)
    assert abs(m - m2) < 1e-9 and abs(mci[0] - mci2[0]) < 2.0 and abs(mci[1] - mci2[1]) < 2.0
    assert hr.block(rows, lambda r: True) == (None, None)       # no REST side: no difference


def nights(night_ret, n_days=22):
    rnd = random.Random(2)
    rows = []
    for d in range(n_days):
        rows += [row(D0 + d * DAY + h * 3600, night_ret + rnd.gauss(0, 4)) for h in (1, 3, 4, 5)]
        rows += [row(D0 + d * DAY + h * 3600, 5 + rnd.gauss(0, 4)) for h in (8, 10, 12, 14, 16, 18, 20)]
    return rows


def test_the_night_section_reads_as_the_night_test(monkeypatch):
    monkeypatch.setattr(nt, "DRAWS", 500)      # the registered cross-check's pure-Python draws are slow
    lose = nights(-20)
    lines = hr.night_section(lose)
    assert hr.LABEL in lines[0] and "22 qualifying nights" in lines[1]
    assert any("would read: PASS" in x for x in lines) and any("the skip saved" in x for x in lines)
    assert nt.night_test(lose, 0)[0].startswith("PASS")          # the registered reading of the same rows
    pay = nights(30)
    assert any("would read: NIGHTS PAY" in x for x in hr.night_section(pay))
    assert nt.night_test(pay, 0)[0].startswith("NIGHTS PAY")
    assert any("too few nights" in x for x in hr.night_section(nights(-20, n_days=5)))


def slow_world():
    """20 days, a buy at :30 of 07-15 UTC; the 07-09 buys after an hour with no graduation (and losing), the rest after
    50 graduations."""
    rnd = random.Random(3)
    grads, rows = [], []
    for d in range(20):
        for h in range(7, 16):
            b = D0 + d * DAY + h * 3600 + 1800
            slow = h < 10
            if not slow:
                grads += [b - 3000 + 50 * i for i in range(50)]
            rows.append(row(b, (-15 if slow else 5) + rnd.gauss(0, 3)))
    return rows, sorted(grads), {hr.day_of(D0 + d * DAY) for d in range(20)}


def test_p_counts_the_hours_graduations_from_the_coins(monkeypatch):
    monkeypatch.setattr(pw, "DRAWS", 500)
    rows, grads, loaded = slow_world()
    prs = hr.pace_rows(rows, grads, loaded)
    assert [r["G"] for r in prs[:9]] == [0, 0, 0] + [50] * 6 and all(r["covered"] for r in prs)
    early = hr.pace_rows([row(D0 + 6.5 * 3600, 1.0)], grads, loaded)[0]
    assert not early["covered"]       # its hour reaches back to Aug 9, whose coins aren't loaded
    lines = hr.pace_section(rows, grads, loaded)
    assert any("SLOW = the bottom third, G <= 0" in x for x in lines)
    assert any("discovery's own rule: LEAD" in x for x in lines)
    assert any(f"the frozen cut G <= {hr.FROZEN_CUT}: SLOW: 60 buys" in x for x in lines)
    assert any("forward check's rule: HOLDS" in x for x in lines)
    assert pw.pace_test([dict(r, L=100) for r in prs])[0].startswith("LEAD")     # the registered reading


def test_the_weekend_section_reads_as_the_weekend_test(monkeypatch):
    monkeypatch.setattr(pw, "DRAWS", 500)
    rnd = random.Random(4)
    rows = []
    for d in range(28):
        we = datetime.fromtimestamp(D0 + d * DAY, tz=timezone.utc).weekday() >= 5
        rows += [row(D0 + d * DAY + h * 3600, (-10 if we else 5) + rnd.gauss(0, 3)) for h in (8, 12, 16, 20)]
    lines = hr.weekend_section(rows)
    assert any("discovery's own rule: LEAD" in x for x in lines) and sum("2026-W" in x for x in lines) == 4
    assert pw.week_test(rows)[0].startswith("LEAD")


def test_the_busy_section_reads_as_test_v():
    rnd = random.Random(5)
    rows = [row(D0 + (k % 15) * DAY + 8 * 3600 + k * 60, (-30 if k % 4 == 0 else 10) + rnd.gauss(0, 5),
                vol=150.0 if k % 4 == 0 else 40.0) for k in range(450)]
    lines = hr.busy_section(rows)
    assert any("would read: SKIP BUSY PAYS" in x for x in lines)
    vrows = [{"busy": r["vol"] >= bt.CUT_SOL, "ret": r["fixed"], "grad": True, "jack": False, "day": r["day"],
              "src": "dune"} for r in sorted(rows, key=lambda r: r["trig"])]
    assert bt.read(vrows)[0] == "SKIP BUSY PAYS"


def test_the_buys_come_from_the_shadow_book():
    b = book()
    day = D0 + 10 * 3600
    trades = [trade(0, day, 10.0), trade(1, D0 + 3 * 3600, -5.0), trade(2, day + 60, 20.0, fee=True)]
    rows, still_open = hr.buys_of(b, trades)
    flags = {r["mint"]: (r["night"], r["rule"], r["cert"]) for r in rows}
    assert flags == {"M00000": (False, True, True), "M00001": (True, False, False), "M00002": (False, True, False)}
    b.trades = trades
    assert len(hb.scored(b)) == 1 and still_open == 0      # the certification's: history_backtest.scored's buys
    r0 = next(r for r in rows if r["mint"] == "M00000")
    assert r0["ret"] == pytest.approx(b.realistic_costs.renet(b.costs, 10.0, True))   # the audited costs


def test_levels_slots_and_exits_from_the_shadow_book():
    b = book()
    trades = []
    for d in range(3):
        for k in range(10):
            ts = D0 + d * DAY + (8 + k) * 3600
            if k == 9:   # never reached 85% within the wait: no buy at any level
                t = trade(d * 10 + k, ts, None, alts=("none", "none"))
                t.no_entry, t.exit_ts = True, None
            else:
                t = trade(d * 10 + k, ts, 0.0, alts=(0.0, 10.0))
            trades.append(t)
    lines = hr.levels_section(b, trades, {hr.day_of(D0 + d * DAY) for d in range(3)})
    assert any("would read: 90% AHEAD" in x for x in lines) and "30 triggers" in lines[1]
    rows = [(hr.day_of(t.ts), {el.BASE: el.base_side(t), **{n: el.alt_side(t, n) for n in el.ALTS}}) for t in trades]
    days = sorted({d for d, _ in rows})
    assert el.entry_test(rows, 0, days, [], True, b.realistic_costs, b.costs)[0].startswith("90% WINS")

    # three buys open at once, a fourth after they closed
    slot = [trade(100 + i, D0 + 9 * 3600 + 10 * i, 5.0) for i in range(3)] + [trade(103, D0 + 9 * 3600 + 700, 5.0)]
    srows, _ = hr.buys_of(b, slot)
    lines = hr.slots_section(srows, (b.curve_time_stop_s, b.hybrid_at_s, b.policy_key), D0 + DAY)
    for want in ("1 slot: 2 buys", "2 slots: 3 buys", "3 slots: 4 buys", "unlimited: 4 buys"):
        assert any(want in x for x in lines), want

    ex = [trade(200 + i, D0 + d * DAY + (8 + i) * 3600, -20.0, b, policy=5.0) for d in range(5) for i in range(4)]
    ex += [trade(300 + d, D0 + d * DAY + 15 * 3600, 50.0) for d in range(5)]
    erows, _ = hr.buys_of(b, ex)
    lines = hr.exits_section(erows)
    assert any("20 scored under the bot's exits (5 the replay couldn't score" in x for x in lines)
    assert any("the hybrid sold 20 at g+30" in x for x in lines) and "helped" in lines[-1]


def test_w_reads_on_the_features_this_data_has():
    b = book()
    rnd = random.Random(6)
    trades = []
    for d in range(30):
        for k in range(30):
            vol = rnd.uniform(10, 90)
            ret = 150.0 if vol < 50 and rnd.random() < 0.3 else -10.0     # the quiet coins carry the jackpots
            trades.append(trade(d * 30 + k, D0 + d * DAY + (7 + k * 0.5) * 3600, ret, vol=vol))
    rows, _ = hr.buys_of(b, trades)
    lines = hr.pattern_section([r for r in rows if r["cert"]])
    assert "REDUCED: 5 of its 43 features" in lines[1]
    picked = [x.split(": ")[2].split(" ")[0] for x in lines if "reported only: block from" in x]
    picked = [p for p in picked if p != "no"]        # "no pattern (all kept)"
    assert picked and set(picked) <= set(hr.W_FEATURES) and "tape_vol_5m_sol" in picked
    assert any("would read: PATTERN PAYS" in x for x in lines)


# ------------------------------------------------------------------------------------------------- end to end

def bars(prices, step):
    by = {}
    for ts, (px, pool) in sorted(prices.items()):
        by.setdefault((ts - ts % step, pool), []).append(px)
    kind = "m" if step == 60 else "s"
    return [{"kind": kind, "mint": None, "ts": t, "pool": pool, "o": xs[0], "h": max(xs), "l": min(xs), "c": xs[-1],
             "vol": 0.5 * len(xs), "n": len(xs)} for (t, pool), xs in sorted(by.items())]


def coin(mint, t60, kind, vol=42.0):
    """As tests/test_history_backtest_nov13.py's coin_rows: first at 62% at t60, 86% a minute later; "grad" completes
    6 minutes after and its pool runs to 2x, "flat" completes and its pool fades from 1x (the hybrid sells it at g+30),
    "dead" sinks to 40% from 3 minutes after its 86%."""
    prices = {}
    t85, g = t60 + 60.0, (t60 + 360.0 if kind != "dead" else None)
    for s in range(-900, int(6.2 * 3600), 5):
        ts = t60 + s
        if s < 0:
            px = 0.55 * G
        elif ts < t85:
            px = 0.62 * G
        elif g is not None and ts < g:
            px = 0.86 * G + (ts - t85) / (g - t85) * 0.14 * G
        elif kind == "grad":
            px = min(2.0, 1.3 + (ts - g) / 300 * 0.7) * G if ts < g + 1800 else 0.8 * G
        elif kind == "flat":
            px = max(0.6, 1.0 - (ts - g) / 300 * 0.3) * G
        else:
            px = 0.86 * G if ts < t85 + 180 else max(0.40 * G, 0.86 * G - (ts - t85 - 180) / 600 * 0.46 * G)
        prices[ts] = (px, g is not None and ts >= g)
    rows = [{"kind": "c", "mint": mint, "ts": t60, "pool": False, "o": 0.62 * G, "vol": vol, "n": 30,
             "created": t60 - 1800, "t85": t85, "g": g}]
    hi = g + 420 if g is not None else t85 + 900
    for r in (bars({t: v for t, v in prices.items() if t60 - 900 <= t < t85 + 245 * 60}, 60)
              + bars({t: v for t, v in prices.items() if t85 - hb.SEC_LEAD_S <= t < hi}, 1)):
        r["mint"] = mint
        rows.append(r)
    return rows


def write_day(raw, day, rows):
    raw.mkdir(parents=True, exist_ok=True)
    (raw / f"day_{day}.json.gz").write_bytes(gzip.compress(json.dumps(rows).encode()))


def test_the_command_runs_every_section_labelled_and_writes_no_verdict(tmp_path, monkeypatch, capsys):
    raw = tmp_path / "raw"
    n = 0
    for day in ("2026-08-10", "2026-08-11", "2026-08-12"):
        rows = []
        for h in (3, 9, 13, 17, 21):
            n += 1
            rows += coin(f"C{n:04d}xxxxxxxx", hb.utc(day) + h * 3600, ("grad", "dead", "flat")[n % 3],
                         vol=150.0 if n % 4 == 0 else 40.0)
        write_day(raw, day, rows)
    write_day(raw, "2026-08-20", coin("LATExxxxxxxx", hb.utc("2026-08-20") + 9 * 3600, "grad"))   # outside --days
    monkeypatch.setattr(hr.hb, "RAW", raw)

    def no_verdicts(*a, **k):
        raise AssertionError("a verdict file was written")
    monkeypatch.setattr(nt.registry, "save", no_verdicts)
    assert hr.main(["--days", "2026-08-10", "2026-08-12"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("OLD HISTORY, REPORTED ONLY: NOT A REGISTERED TEST'S READ")
    heads = [x for x in out.splitlines() if x.startswith("== ")]
    assert len(heads) == 10 and all(x.endswith(f"({hr.LABEL})") for x in heads)
    summary = out.split("== SUMMARY")[1].splitlines()[1:10]
    assert [x.split(":")[0].strip() for x in summary] == ["night", "P", "weekend", "V", "levels", "slots", "exits",
                                                          "W", "C"]
    assert "3 days, 15 coins crossing 60%" in out and "NOT RUN: its three signs need wallets" in out
    assert out.rstrip().splitlines()[-1].startswith(hr.LABEL)
    assert not list(tmp_path.rglob("*verdict*"))


def test_no_blinded_day_is_ever_loaded(tmp_path, monkeypatch, capsys):
    def never(*a, **k):
        raise AssertionError("loaded")
    monkeypatch.setattr(hr.hb, "RAW", tmp_path / "raw")
    monkeypatch.setattr(hr.hb, "load_days", never)
    assert hr.main(["--days", "2026-10-01", "2026-10-17"]) == 1
    assert hr.main(["--days", "2026-11-01", "2026-11-02"]) == 1
    assert capsys.readouterr().out.count("REFUSED") == 2
    write_day(tmp_path / "raw", "2026-10-18", coin("BLINDxxxxxxx", hb.utc("2026-10-18") + 9 * 3600, "grad"))
    assert hr.main([]) == 1 and "no built day files" in capsys.readouterr().out   # the default range stops Oct 16


def test_rows_that_reach_the_blind_stop_the_run(tmp_path, monkeypatch, capsys):
    def never(*a, **k):
        raise AssertionError("replayed")
    write_day(tmp_path / "raw", "2026-09-01", coin("ODDxxxxxxxxx", hb.utc("2026-10-18") + 9 * 3600, "grad"))
    monkeypatch.setattr(hr.hb, "RAW", tmp_path / "raw")
    monkeypatch.setattr(hr.hb, "replay", never)
    assert hr.main(["--days", "2026-09-01", "2026-09-01"]) == 1
    assert "REFUSED: the loaded rows reach 2026-10-18" in capsys.readouterr().out
