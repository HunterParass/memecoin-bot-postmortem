"""Build each LST's daily value series (SOL per token at 00:00 UTC), PLAN.md sections 2-3, with the value quality rule.
Prints only mechanics (first day, days present, bad prints replaced in the fit period); no yield.

  python -I research/quant/round8/stakeroute/build_lst.py --raw <scratch>/r8stakeroute/hist --out <scratch>/.../built

Writes <out>/lst_daily.csv (date, one column per LST, empty where there is no value) and <out>/lst_build.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import LSTS  # noqa: E402

DAY0 = dt.date(2023, 12, 1)
DAY1 = dt.date(2026, 11, 30)
CLEAN = dt.datetime(2024, 1, 1, tzinfo=dt.timezone.utc).timestamp()      # round 8 amendment 1
SPLIT = dt.date(2024, 12, 1)
BAD = 10e-4                                                               # 10 bps (PLAN.md section 2)


def ts(s: str) -> float:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def kamino_series(raw: Path, name: str) -> dict[float, float]:
    out = {}
    for f in sorted((raw / "kamino").glob(f"{name}_*.json")):
        for h in json.loads(f.read_text()).get("history", []):
            px = h["metrics"].get("assetOraclePriceUSD")
            if px is not None and float(px) > 0:
                out[ts(h["timestamp"])] = float(px)
    return out


def jito_series(raw: Path) -> tuple[np.ndarray, np.ndarray]:
    j = json.loads((raw / "jito" / "stake_pool_stats.json").read_text())
    t = np.array([ts(x["date"]) for x in j["tvl"]])
    v = np.array([x["data"] / 1e9 / y["data"] for x, y in zip(j["tvl"], j["supply"])])
    o = np.argsort(t)
    return t[o], v[o]


def clean(v: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Replace isolated bad prints: a day off both neighbours by > 10 bps in the same direction while the neighbours
    agree within 10 bps."""
    v = v.copy()
    fixed = []
    for i in range(1, len(v) - 1):
        a, b, c = v[i - 1], v[i], v[i + 1]
        if not (np.isfinite(a) and np.isfinite(b) and np.isfinite(c)):
            continue
        up, dn = b / a - 1, b / c - 1
        if ((up > BAD and dn > BAD) or (up < -BAD and dn < -BAD)) and abs(c / a - 1) <= BAD:
            v[i] = (a + c) / 2
            fixed.append(i)
    return v, fixed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    days = [DAY0 + dt.timedelta(days=k) for k in range((DAY1 - DAY0).days + 1)]
    tday = np.array([dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp() for d in days])
    split = days.index(SPLIT)
    jt, jv = jito_series(raw)
    vj_day = np.interp(tday, jt, jv, left=np.nan, right=np.nan)
    kj = kamino_series(raw, "JitoSOL")
    cols: dict[str, np.ndarray] = {}
    info: dict[str, dict] = {}
    for name, (_, _, res) in LSTS.items():
        if name == "JitoSOL":
            v = vj_day
            src = "Jito stats API (TVL / supply), linear in time to 00:00 UTC"
        elif name == "INF":
            k, s = kamino_series(raw, "gm_INF"), kamino_series(raw, "gm_SOL")
            t = np.array(sorted(x for x in k if x in s and x >= CLEAN))
            if len(t) < 30:
                info[name] = {"source": "none", "days": int(len(t))}
                continue
            v = np.interp(tday, t, [k[x] / s[x] for x in t], left=np.nan, right=np.nan)
            src = "Kamino GM-Sanctum market: INF oracle / SOL oracle (descriptive)"
        else:
            k = kamino_series(raw, name)
            t = np.array(sorted(x for x in k if x in kj and x >= CLEAN))
            if len(t) < 30:
                info[name] = {"source": "none", "days": int(len(t))}
                continue
            rel = np.array([k[x] / kj[x] for x in t])
            v = np.interp(tday, t, rel * np.interp(t, jt, jv), left=np.nan, right=np.nan)
            src = "Kamino X oracle / Kamino JitoSOL oracle x Jito value, linear in time to 00:00 UTC"
        v, fixed = clean(v)
        ok = np.isfinite(v)
        first = days[int(np.argmax(ok))] if ok.any() else None
        cols[name] = v
        info[name] = {"source": src, "first_day": str(first), "days_with_value": int(ok.sum()),
                      "bad_prints_replaced_fit": sum(i < split for i in fixed),
                      "bad_prints_replaced_score": sum(i >= split for i in fixed),
                      "fixed_days": [str(days[i]) for i in fixed]}
        print(f"{name:8s} first {first}  days {ok.sum():5d}  bad prints replaced in the fit period: "
              f"{info[name]['bad_prints_replaced_fit']}")
    names = list(cols)
    with (out / "lst_daily.csv").open("w") as f:
        f.write("date," + ",".join(names) + "\n")
        for i, d in enumerate(days):
            f.write(str(d) + "," + ",".join("" if not np.isfinite(cols[n][i]) else f"{cols[n][i]:.10f}"
                                            for n in names) + "\n")
    (out / "lst_build.json").write_text(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
