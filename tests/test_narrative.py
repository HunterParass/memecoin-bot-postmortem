"""Narrative radar: launch-name bursts."""

import math

from memebot.analysis.narrative import NarrativeRadar, keywords
from memebot.data.pumpportal import PumpCreate
from memebot.ml.features import extract_features

from .conftest import make_candidate
from .test_engine import make_engine


def test_keywords():
    assert keywords("BabyElonDoge", "ELONDOGE") == {"baby", "elon", "doge", "elondoge"}
    assert keywords("The Official Cat Coin", "CAT") == {"cat"}
    assert keywords("420", "$69") == frozenset()
    assert keywords(None, None) == frozenset()


def background(radar, start, hours=6, every_s=60):
    t = start
    i = 0
    while t < start + hours * 3600:
        radar.on_launch(f"bg{i}", f"Random{i % 500}thing", f"R{i % 500}", t)
        t += every_s
        i += 1
    return t


def test_burst_of_a_new_word_is_hot_once():
    r = NarrativeRadar()
    t = background(r, 0.0)
    alerts = []
    for i in range(8):
        alerts += r.on_launch(f"elon{i}", f"Elon Frog {i}", "EFROG", t + i * 30)
    assert [a.keyword for a in alerts if a.keyword == "frog"] == ["frog"]  # alerted exactly once
    frog = next(a for a in alerts if a.keyword == "frog")
    assert frog.first_mint == "elon0" and frog.launches == 5
    hot = {n.keyword for n in r.hot(t + 240)}
    assert {"elon", "frog", "efrog"} <= hot
    f_first = r.features("elon0", None, None, t + 240)
    f_last = r.features("elon7", None, None, t + 240)
    assert f_first["narrative_rank"] == 1 and f_last["narrative_rank"] == 8
    assert f_last["narrative_heat_launch"] > f_first["narrative_heat_launch"]
    assert f_last["narrative_heat_now"] >= 4 and f_last["narrative_launches"] == 8
    assert ("frog", 8) in r.top_of_day()


def test_common_word_needs_a_real_spike():
    r = NarrativeRadar()
    t = 0.0
    for i in range(int(6 * 3600 / 120)):          # "cat" launches every 2 minutes all day
        r.on_launch(f"c{i}", f"Cat {i}", f"CAT{i}", t)
        t += 120
    alerts = []
    for i in range(5):                             # 5 extra cats in 5 minutes: normal for cats
        alerts += r.on_launch(f"x{i}", "Cat", "CAT", t + i * 60)
    assert not [a for a in alerts if a.keyword == "cat"]


def test_unknown_mint_falls_back_to_name_and_prune_forgets():
    r = NarrativeRadar(warmup_s=0)
    for i in range(6):
        r.on_launch(f"m{i}", "Moo Deng", "MOODENG", 1000 + i)
    f = r.features("other", "Moo Deng Classic", None, 1100)
    assert f["narrative_heat_now"] > 4 and math.isnan(f["narrative_rank"])
    r.prune(1000 + 3 * 86_400)
    assert not r.mints and not r.recent and not r.hot(1000 + 3 * 86_400)


def launch(mint, name, symbol, ts):
    return PumpCreate(mint=mint, creator="Dev" + mint, name=name, symbol=symbol, uri=None, initial_buy_tokens=0,
                      sol_amount=0, v_sol=30, v_tokens=1e9, market_cap_sol=28, pool="pump", signature="s", ts=ts)


async def test_engine_logs_hot_narratives_and_tags_tokens():
    eng, market, clock = make_engine()
    eng.cfg.scoring.narrative = 1.0
    eng.narratives.warmup_s = 0
    now = clock.now()
    for i in range(6):
        await eng.on_pump_event(launch(f"W{i}", "Wojak Moon", "WOJAKM", now - 60 + i))
    rows = eng.store.query("SELECT message FROM events WHERE kind = 'narrative'")
    assert rows and "wojak" in " ".join(r["message"] for r in rows)
    cand = make_candidate("W5")
    comp = eng._narrative_component(cand, now)
    assert comp and 0 < comp["narrative"] <= 1
    feats = extract_features(cand, None, now)
    assert feats["narrative_rank"] == 6 and feats["narrative_heat_now"] > 4
    report = eng.daily_report("2026-09-23")
    assert "Hot narratives:" in report and "'wojak' (6 launches" in report


def test_no_alerts_or_heat_during_warm_up():
    r = NarrativeRadar(warmup_s=7200)
    alerts = []
    for i in range(8):                                  # a burst right after start-up
        alerts += r.on_launch(f"c{i}", "Cat", "CAT", 1000 + i)
    assert not alerts and not r.hot(1010)
    assert math.isnan(r.features("c7", None, None, 1010)["narrative_heat_now"])
    t = background(r, 1010, hours=2.1)                  # once it knows what's normal, bursts count again
    alerts = []
    for i in range(8):
        alerts += r.on_launch(f"z{i}", "Zebra Moon", "ZMOON", t + i)
    assert any(a.keyword == "zebra" for a in alerts)
