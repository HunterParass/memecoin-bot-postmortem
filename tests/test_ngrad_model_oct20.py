"""Test M (Oct 20, Ideas #327): a never-graduate model frozen on F, as plain numbers, read once on T's window."""

import csv
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "research" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ngm = module("ngrad_model")
ng = module("nevergrad_entry_study")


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
