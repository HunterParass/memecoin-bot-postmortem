"""Shared helpers for round8/deadcef: the dead-fund list, energy flag, name matching, scratch paths.

Reads research/quant/round8/cefevents/census.csv (the dead-fund census) and reuses round8/cef's name helpers
(universe.words, robust.ENERGY) read-only.
"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
R8 = os.path.dirname(HERE)
CEF = os.path.join(R8, "cef")
LEADS = os.path.join(R8, "leads_sens", "cef")
CENSUS = os.path.join(R8, "cefevents", "census.csv")
UA = "research-script/1.0"

# robust.ENERGY, copied (robust.py imports core at module level; this keeps the dead-fund list free of numpy)
ENERGY = re.compile(r"energy|mlp|midstream|natural resources|infrastructure", re.I)
PIPELINE = re.compile(r"mlp|energy|midstream|pipeline", re.I)
MUNI = re.compile(r"munic|muni |muniyield|muniholdings|munivest|munienhanced|tax.?free|tax.?exempt|amt.?free", re.I)


def words(name):
    sys.path.insert(0, CEF)
    import universe  # noqa: E402  (round8/cef, read-only)
    return universe.words(name)


def jaccard(a, b):
    wa, wb = words(a), words(b)
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def dead_funds():
    """The 219 census rows with a way out (listed CEFs alive at the end of 2016, gone by Nov 2026), in work order:
    energy first, then non-muni, then muni (PLAN.md section 2)."""
    rows = [r for r in csv.DictReader(open(CENSUS)) if r["mode"]]
    for r in rows:
        nm = r["name"] + " " + r["former"]
        r["energy"] = bool(ENERGY.search(nm))
        r["pipeline"] = bool(PIPELINE.search(nm))
        r["muni"] = bool(MUNI.search(nm))
    rows.sort(key=lambda r: (not r["energy"], r["muni"], r["death"], r["cik"]))
    return rows


def names_of(r):
    return [r["name"]] + [x.strip() for x in r["former"].split(";") if x.strip()]
