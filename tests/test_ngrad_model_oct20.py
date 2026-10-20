"""Test M (Oct 20, Ideas #327): a never-graduate model frozen on F, as plain numbers, read once on T's window."""

import csv
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parent.parent


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "research" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ngm = module("ngrad_model")
ng = module("nevergrad_entry_study")
ceil = module("ngrad_ceiling_study")


def f_rows():
    rows = [r for r in csv.DictReader(open(ROOT / "research/shadow_oct16.csv", encoding="utf-8-sig"))
            if r["bought_by_rule"] == "True" and r["closed"] == "True" and r["ret_pct"]]
    return rows


def test_the_frozen_model_is_plain_numbers_and_flags_a_fifth_of_what_it_was_fitted_on():
    model = ngm.load()
    assert len(model["trees"]) == 200 and len(model["features"]) == 43 and model["trained_buys"] == 1340
    rows = f_rows()

    def val(r, k):
        x = r.get(k)
        return float(x == "True") if x in ("True", "False") else ng.num(x)
    risks = [ngm.risk(model, [val(r, k) for k in model["features"]]) for r in rows]
    share = sum(x >= model["cut"] for x in risks) / len(risks)
    assert 0.19 <= share <= 0.21
    assert ngm.risk(model, [None] * 43) > 0                     # every feature missing still scores


def test_m_reads_t_window_once(tmp_path):
    """F's own buys moved after T's start (in sample, so the model should look good): the plumbing, not a result."""
    src = list(csv.DictReader(open(ROOT / "research/shadow_oct16.csv", encoding="utf-8-sig")))
    shift = timedelta(days=22)

    def moved(s):
        return (datetime.strptime(s, "%Y-%m-%d %H:%M:%S") + shift).strftime("%Y-%m-%d %H:%M:%S") if s else s
    p, record = tmp_path / "m.csv", tmp_path / "entities_verdict.json"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(src[0].keys()))
        w.writeheader()
        for r in src:
            w.writerow(dict(r, time_utc=moved(r["time_utc"]), buy_time_utc=moved(r.get("buy_time_utc"))))
    calls = ng.run_m(p, record)
    assert calls == {"M1": "ADOPT AS A SHADOW SKIP"}
    kept = json.loads(record.read_text())["M"]
    assert kept["calls"] == calls and kept["buys"] > 1000
    assert ng.run_m(p, record) == calls                          # read once
    # too few buys: not read, nothing kept
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, list(src[0].keys()))
        w.writeheader()
        for r in src[:200]:
            w.writerow(dict(r, time_utc=moved(r["time_utc"]), buy_time_utc=moved(r.get("buy_time_utc"))))
    assert ng.run_m(p, tmp_path / "other.json") == {"M": "not enough"} and not (tmp_path / "other.json").exists()


def test_the_plain_scorer_routes_every_threshold_and_missing_value_as_scikit_learn_does():
    """Fourth review, Oct 20: check the routing where it can differ, exactly at each split's threshold, a hair either
    side of it, and with the feature missing (no trade data needed)."""
    rng = np.random.default_rng(3)
    X = rng.normal(size=(600, 3))
    X[rng.random((600, 3)) < 0.15] = np.nan
    y = ((np.nan_to_num(X[:, 0]) + 0.5 * np.nan_to_num(X[:, 1], nan=1.0)) > 0.3).astype(int)
    clf = HistGradientBoostingClassifier(max_depth=3, max_iter=30, random_state=0).fit(X, y)
    model = ceil.plain_model(clf, ["a", "b", "c"])
    probes = []
    for tree in model["trees"]:
        for value, feat, thr, _, _, _, leaf in tree:
            if not leaf:
                for v in (thr, np.nextafter(thr, -np.inf), np.nextafter(thr, np.inf), np.nan):
                    row = [0.1, -0.2, 0.3]
                    row[feat] = v
                    probes.append(row)
    P = np.array(probes)
    sk = clf.predict_proba(P)[:, 1]
    mine = np.array([ngm.risk(model, [None if np.isnan(v) else float(v) for v in row]) for row in P])
    assert len(P) > 50 and np.max(np.abs(sk - mine)) < 1e-9


def test_m_reads_a_feature_group_observed_after_the_replays_buy_as_missing():
    """Fourth review, Oct 20: the holders, climb, crowd and held-time groups say when they were observed; M blanks a
    group observed after the replay's buy and counts it."""
    buy = "2026-10-21 12:00:00"
    f = {"buy_time_utc": buy, "holders_top1_pct": "30", "holders_obs_at": str(ng.stamp_ts(buy) + 20),
         "climb_avg_buy": "0.8", "climb_obs_at": str(ng.stamp_ts(buy) - 30), "tape_buyers": "90"}
    out, late, stamped = ng.as_of_buy(f)
    assert late == 1 and stamped and out["holders_top1_pct"] is None and out["climb_avg_buy"] == "0.8"
    assert out["tape_buyers"] == "90"                              # cut at the trigger: always known
    old, n, st_ = ng.as_of_buy({"buy_time_utc": buy, "holders_top1_pct": "30"})
    assert n == 0 and not st_ and old["holders_top1_pct"] == "30"  # recorded before the times existed: as recorded
