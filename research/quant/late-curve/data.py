"""Load discovery once (compact, pickled under cache/) for the stress and the search."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lc  # noqa: E402

ALL = HERE / "cache" / "lc_all_v1.pkl"
CHOOSE_TO = "2026-08-30"          # choose on Aug 10-30, check on Aug 31 - Sep 13


def load() -> list[dict]:
    if ALL.exists():
        return pickle.loads(ALL.read_bytes())
    lc.use_cache()
    out = []
    for d in lc.qlab.days("discovery"):
        out += lc.load_day(d)
    ALL.write_bytes(pickle.dumps(out, protocol=pickle.HIGHEST_PROTOCOL))
    return out


def halves(rows):
    return [r for r in rows if r["day"] <= CHOOSE_TO], [r for r in rows if r["day"] > CHOOSE_TO]
