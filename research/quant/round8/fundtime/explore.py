"""Exploratory, written after the scored results were seen (not a test; PLAN.md Amendments): buy just before a
high-funding settlement (pre-settlement signal >= 0.03%) and sell 1 minute after it.

On spot no funding is paid; on the perp a long held over the timestamp pays the settled rate.

Usage: python -I explore.py   (writes explore.json)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import HERE
from engine import COST, MAKER, Coin, px


def main():
    out = {}
    for n in ("BTC", "ETH", "SOL"):
        c = Coin(n)
        out[n] = {}
        for per in ("fit", "score"):
            ev = c.events(per)
            T = ev["t"].to_numpy()
            m = c.signal_pre(T - 60) >= 0.0003
            F = ev["F8_known"].to_numpy()[m]
            js = (px(c.spot, T + 1) / px(c.spot, T) - 1)[m]
            jp = (px(c.perp, T + 1) / px(c.perp, T) - 1)[m]
            ok = np.isfinite(js) & np.isfinite(jp)
            js, jp, F = js[ok], jp[ok], F[ok]
            k = len(js)

            def ms(x):
                return [round(float(np.mean(x)) * 1e4, 2), round(float(np.std(x, ddof=1) / np.sqrt(k)) * 1e4, 2)]
            out[n][per] = {
                "settlements": int(k), "per_day": round(k / (len(ev) / 3), 3),
                "spot_jump_bp": ms(js), "perp_jump_bp": ms(jp), "funding_paid_bp": ms(F),
                "spot_net_taker_bp": ms(js - 2 * COST["spot"]), "spot_net_maker_bp": ms(js - 2 * MAKER["spot"]),
                "perp_net_taker_bp": ms(jp - F - 2 * COST["perp"]), "perp_net_maker_bp": ms(jp - F - 2 * MAKER["perp"]),
            }
            print(n, per, out[n][per], flush=True)
        del c
    (HERE / "explore.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
