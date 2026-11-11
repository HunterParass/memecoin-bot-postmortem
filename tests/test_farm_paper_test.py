"""Test FP (research/farm_paper_test.py, registered Nov 11): the farmed-coin rule, the trade's prices, counts only
before the read, one verdict at 80+ coins after 14 days (or INSUFFICIENT at day 28). Synthetic data only."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parent.parent / "research"
sys.path.insert(0, str(RESEARCH))
spec = importlib.util.spec_from_file_location("farm_paper_test", RESEARCH / "farm_paper_test.py")
fpt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fpt)
DAY = 86400.0


def sig(name, t, slot, ok=True, idx=0):
    return {"sig": name, "t": t, "slot": slot, "idx": idx, "ok": ok}


def test_farmed_needs_few_signatures_and_a_short_curve():
    assert fpt.farmed([sig("a", 100, 1), sig("b", 101, 1)])
    assert not fpt.farmed([sig(str(i), 100 + i, i) for i in range(60)])            # 60 signatures: organic
    assert not fpt.farmed([sig("a", 100, 1), sig("b", 400, 2)])                    # a curve that lived 5 minutes
    assert not fpt.farmed([])


def test_the_trade_and_a_missing_sale():
    assert fpt.net_pts(1.0, 1.2) == pytest.approx(15.0)                             # +20% less 5 points
    assert fpt.net_pts(1.0, None) == -100.0
    buys = [sig(f"b{k}", 1000 + 2 + 11.3 * k, 10 + k) for k in range(29)]
    assert fpt.nearest(buys, 1000.0, 30.0)["sig"] == "b2" and fpt.nearest(buys, 1000.0, 300.0)["sig"] == "b26"


def test_picks_spread_over_the_day():
    rows = [sig(str(i), i, i, ok=i % 3 != 0) for i in range(300)]
    got = fpt.picks(rows, 24)
    assert len(got) == 24 and all(r["ok"] for r in got) and got[0]["t"] < 20 and got[-1]["t"] > 280


def write_days(tmp, days, nets):
    tmp.mkdir(parents=True, exist_ok=True)
    for d, xs in zip(days, nets):
        coins = [{"kind": "farmed", "qualifies": True, "traded": True, "net_pts": x} for x in xs]
        (tmp / f"day_{d}.json").write_text(json.dumps({"day": d, "coins": coins}))


def test_counts_only_before_the_read_then_one_verdict(tmp_path, monkeypatch):
    monkeypatch.setattr(fpt, "OUT", tmp_path)
    days = fpt.window_days(14)
    write_days(tmp_path, days[:10], [[20.0, 10.0, 15.0, -5.0, 12.0, 8.0, 30.0, 4.0]] * 10)
    out = fpt.read(fpt.day_start(days[10]) + 3600)
    assert "NOT READ YET" in out and "+" not in out.split("NOT READ YET")[0].split("traded")[1]
    write_days(tmp_path, days[10:], [[20.0, 10.0, 15.0, -5.0, 12.0, 8.0, 30.0, 4.0]] * 4)
    out = fpt.read(fpt.day_start(days[13]) + DAY + 3600)
    assert "FP VERDICT: PASS" in out and (tmp_path / "verdict.json").exists()
    assert "FP VERDICT (kept" in fpt.read(fpt.day_start(days[13]) + 10 * DAY)


def test_big_losses_say_no_and_too_few_coins_wait_then_insufficient(tmp_path, monkeypatch):
    monkeypatch.setattr(fpt, "OUT", tmp_path)
    days = fpt.window_days(28)
    write_days(tmp_path, days[:14], [[40.0, 40.0, 40.0, 40.0, -100.0, 30.0]] * 14)    # 1 in 6 lost it all
    v, _ = fpt.verdict(fpt.traded(days[:14]))
    assert v == "NO"
    few = tmp_path / "few"
    monkeypatch.setattr(fpt, "OUT", few)
    write_days(few, days[:14], [[10.0]] * 14)
    assert "NOT READ YET" in fpt.read(fpt.day_start(days[14]) + 3600)                # 14 coins: more days
    write_days(few, days[14:], [[10.0]] * 14)
    assert "FP VERDICT: INSUFFICIENT" in fpt.read(fpt.day_start(days[27]) + DAY + 3600)


def test_record_refuses_outside_the_window(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(fpt, "OUT", tmp_path)
    assert fpt.main(["record", "--day", "2026-11-10"]) == 0
    assert "nothing done" in capsys.readouterr().out


def test_a_coin_is_read_only_when_farmed_and_priced_only_when_it_qualifies(monkeypatch):
    import farm_probe as fp
    import landing_probe as lp
    import mev_probe as mp

    agent, pool, mint = "AGENT", "POOL", "MINT"
    t0, s0 = 2_000_000_000.0, 500
    buys = [sig(f"ag{k}", t0 + 2 + 11.3 * k, s0 + 10 + 53 * k) for k in range(29)]
    state = {"curve": [sig("c1", t0 - 1, s0), sig("c2", t0, s0)], "farm_sol": 60e9}

    async def patient(rpc, method, params, tries=4):
        return {"meta": {"postTokenBalances": [{"mint": mint, "owner": pool}, {"mint": fpt.WSOL, "owner": pool}]}}

    async def get_sigs(rpc, store, address, before=None, limit=1000, oldest_t=None, max_pages=1):
        if address == "CURVE":
            return state["curve"]
        if address == "VAULT":
            return [sig("mig", t0, s0)] + buys
        return [sig("mig", t0, s0), sig("farmbuy", t0, s0, idx=1), sig("snipe", t0 + 1, s0 + 3)]

    def trade(price_sol_pool, user, sol=0.0):
        return {"kind": "pool", "buy": True, "pool": pool, "user": user, "sol": sol, "pool_sol": price_sol_pool,
                "pool_tok": 1e15, "pool_dq": 0, "tok": 0}

    async def get_tx(rpc, store, s, ag, mint_=None, owner=None):
        if s == "farmbuy":
            return {"trades": [trade(100e9, "FARM", state["farm_sol"])]}
        if s == "mig":
            return {"trades": []}
        k = int(s[2:])
        return {"trades": [trade((100 + k) * 1e9, agent, 0.5e9)]}

    monkeypatch.setattr(mp, "patient", patient)
    monkeypatch.setattr(mp, "bonding_curve", lambda m: "CURVE")
    monkeypatch.setattr(lp, "pool_of", lambda tx, ag: (pool, mint))
    monkeypatch.setattr(fp, "get_sigs", get_sigs)
    monkeypatch.setattr(fp, "get_tx", get_tx)
    import memebot.strategy.buyback_watch as bw
    monkeypatch.setattr(bw, "boost_vault", lambda p: "VAULT")
    c = asyncio.run(fpt.coin(None, None, agent, buys[5], set()))
    assert c["kind"] == "farmed" and c["qualifies"] and c["traded"] and c["farm_pool_sol"] == 60.0
    p30, p300 = fp.price({"pool_sol": 102e9, "pool_tok": 1e15}), fp.price({"pool_sol": 126e9, "pool_tok": 1e15})
    assert c["net_pts"] == pytest.approx((p300 / p30 - 1) * 100 - 5, abs=1e-3)
    state["farm_sol"] = 10e9                                                         # under 20 SOL: not priced
    c = asyncio.run(fpt.coin(None, None, agent, buys[5], set()))
    assert c["qualifies"] is False and "net_pts" not in c
    state["curve"] = [sig(str(i), t0 - 600 + i, s0 - 600 + i) for i in range(80)]     # an organic coin: never priced
    c = asyncio.run(fpt.coin(None, None, agent, buys[5], set()))
    assert c == {"mint": mint, "pool": pool, "curve_sigs": 80, "kind": "organic"}
