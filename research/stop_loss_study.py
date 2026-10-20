"""What happens before a big loss, and would a stop-loss (like -50%) stop the -90% trades? (Oct 10, the user's question)

Big losses in BOOST come from two places: coins that never graduate (sold by the 120-min curve time stop, or worse
when the price has gone) and coins that crash after graduating before our sale. The bot runs with no stop
(stop_loss_pct 100) because every stop tried so far lost money out of sample (research/POSTMORTEM.md, Ideas #217,
#266); the home PC's own variant table (14 days, 875 trades) says -0.2 points a trade for a -50% stop (noise +-0.5)
and -1.1 for -30% (+-1.3). This replays stops second by second to show why, on the two local sets with 1-s prices:

  W  the 20 live watches (Oct 6-8, research/nongrad_study.py): the rule's buys INCLUDING the coins that never
     graduated, 1-s candles [t, low, close, volume] to 4 h after first sight
  O  the 272 October graduates the rule buys (research/skip_oct_study.py bought(), research/longwin_study.py): 1-s
     candles (t, high, low, close) from 30 min before graduation to g+310 s; graduates only, so O can only show what
     a stop costs (graduates it sells) and the crashes between graduation and the sale

Fixed before running: stops at -30 / -40 / -50 / -60 / -70% of the fill price, triggered by the first 1-s low at or
under the line after the fill, filled at the first close 2 s or more later (the bot's reaction), compared with the
paper bot's current exit: graduates sell at g+30 unless at 1.1x+ the graduation price (else g+300); coins still on
the curve 120 min after the buy are sold then. Per trade before costs; a stop's fill also pays its fees, ignored here.

  python research/stop_loss_study.py

Results (Oct 10): every stop loses on both sets.
  W (54 buys, 9 never graduated): -50% stop -6.8 points a trade (+-7.0): it fired on all 9 never-graduates
    (+92 points in total: most were already falling too fast to sell near -50%) and on 9 graduates that came back
    (-461). -30% -13.2, -40% -5.4, -60% -1.4, -70% -2.2. Seven graduates were 50%+ under the buy on the curve and
    still finished +6% on average.
  O (272 graduates): -50% stop -2.5 points (+-1.9), 34 graduates sold that recovered; -30% -4.8 ... -70% -0.7.
  Before a big loss: two shapes. Most fall from -50% to -80% within 0-20 s (a single big sale: tig, clankr, SP;
    11 of 17 big October losses) and a stop fills near the bottom (-60% to -91%). A few bleed for 15-85 min
    (Mario64, SOLTOPIA, CELL), where a stop saves ~35 points, but they look like the dips that recover.
"""

from __future__ import annotations

import bisect
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import skip_oct_study  # noqa: E402
from memebot.strategy.boost import GRAD_PRICE_SOL  # noqa: E402

STOPS = (30, 40, 50, 60, 70)
REACT_S, TIME_STOP_S, HYB_S, HYB_X, SALE_S = 2.0, 7200.0, 30.0, 1.1, 300.0


class Path1s:
    """(t, low, close) seconds that traded, oldest first; prices carry forward between trades."""

    def __init__(self, rows):
        self.rows = sorted(rows)
        self.ts = [r[0] for r in self.rows]

    def at(self, t):
        i = bisect.bisect_right(self.ts, t) - 1
        return self.rows[i][2] if i >= 0 else None

    def first_close_from(self, t):
        i = bisect.bisect_left(self.ts, t)
        return self.rows[i][2] if i < len(self.rows) else None

    def low_between(self, a, b):
        i, j = bisect.bisect_left(self.ts, a), bisect.bisect_right(self.ts, b)
        return min((r[1] for r in self.rows[i:j]), default=None)

    def stop_fill(self, entry, line, a, b):
        """(trigger time, fill price) of a stop at `line` (x entry) between a and b, or None."""
        lvl = entry * line
        i, j = bisect.bisect_left(self.ts, a), bisect.bisect_right(self.ts, b)
        for r in self.rows[i:j]:
            if r[1] <= lvl:
                p = self.first_close_from(r[0] + REACT_S)
                return r[0], (p if p is not None else r[2])
        return None


def exit_of(path, g, fill_t):
    """The paper bot's exit time and price: the hybrid after graduation, the 120-min time stop on the curve."""
    if g is not None and g <= fill_t + TIME_STOP_S:
        seen = path.at(g + HYB_S)
        t = g + HYB_S + REACT_S if seen is not None and seen < HYB_X * GRAD_PRICE_SOL else g + SALE_S
        return t, path.at(t), True
    t = fill_t + TIME_STOP_S
    return t, path.at(t), False


def watches():
    rows = [json.loads(x) for x in open("data/nongrad/replay.jsonl")]
    first = {}
    for r in sorted((r for r in rows if r.get("t85") and r.get("why") == "bought" and r.get("source") == "scan"
                     and not r.get("pending")), key=lambda r: r["t85"]):
        first.setdefault(r["mint"], r)
    out = []
    for r in first.values():
        f = Path(r["watch"]) / "coins" / f"{r['mint']}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        path = Path1s([(c[0], c[1], c[2]) for c in d.get("candles") or []])
        g = d.get("g")
        t_exit, p_exit, grad = exit_of(path, g, r["fill_ts"])
        if p_exit is None:
            continue
        out.append({"sym": r.get("symbol"), "path": path, "entry": r["fill"], "fill_t": r["fill_ts"], "g": g,
                    "exit_t": t_exit, "ret": p_exit / r["fill"] - 1, "grad": grad, "set": "W", "t1": d.get("t1")})
    return out


def october():
    out = []
    for c, r in skip_oct_study.bought():
        path = Path1s([(x[0], x[2], x[3]) for x in c.cs])
        t_exit, p_exit, grad = exit_of(path, c.g, r["fill_t"])
        entry = c.at(r["fill_t"])
        if p_exit is None or not entry:
            continue
        out.append({"sym": c.mint[:6], "path": path, "entry": entry, "fill_t": r["fill_t"], "g": c.g,
                    "exit_t": t_exit, "ret": p_exit / entry - 1, "grad": grad, "set": "O",
                    "seen_from": max(r["fill_t"], c.s1_from)})
    return out


def with_stop(t, pct):
    hit = t["path"].stop_fill(t["entry"], 1 - pct / 100, t.get("seen_from", t["fill_t"]) + 1, t["exit_t"])
    return (hit[1] / t["entry"] - 1, hit[0]) if hit and hit[0] < t["exit_t"] else (t["ret"], None)


def main() -> None:
    for name, trades in (("W  live watches (never-graduates included)", watches()),
                         ("O  October graduates (graduates only)", october())):
        n = len(trades)
        base = st.mean(t["ret"] for t in trades)
        print(f"\n== {name}: {n} buys, {sum(not t['grad'] for t in trades)} never graduated while held; "
              f"no stop {base:+.1%} a trade")
        big = [t for t in trades if t["ret"] <= -0.5]
        print(f"   big losses (-50% or worse at the exit): {len(big)}")
        for t in sorted(big, key=lambda t: t["ret"]):
            p, e = t["path"], t["entry"]
            hit50 = p.stop_fill(e, 0.5, t["fill_t"] + 1, t["exit_t"])
            hit80 = p.stop_fill(e, 0.2, t["fill_t"] + 1, t["exit_t"])
            low = p.low_between(t["fill_t"], t["exit_t"])
            ten = p.at(t["fill_t"] + 600)
            print(f"     {t['sym']:<12} {'graduated' if t['grad'] else 'never graduated':<15} exit {t['ret']:+.0%}; "
                  f"10 min after the buy {ten / e - 1:+.0%}; "
                  + (f"first under -50% {(hit50[0] - t['fill_t']) / 60:.1f} min after the buy, a -50% stop fills at "
                     f"{hit50[1] / e - 1:+.0%}" if hit50 else "never under -50%")
                  + (f"; under -80% {(hit80[0] - hit50[0]) / 60:.1f} min after that" if hit50 and hit80 else "")
                  + (f"; low {low / e - 1:+.0%}" if low else ""))
        for pct in STOPS:
            res = [with_stop(t, pct) for t in trades]
            fired = [(t, r) for t, r in zip(trades, res) if r[1] is not None]
            false = [(t, r) for t, r in fired if t["grad"]]
            diffs = [r[0] - t["ret"] for t, r in zip(trades, res)]
            gain_ng = sum(r[0] - t["ret"] for t, r in fired if not t["grad"])
            cost_g = sum(r[0] - t["ret"] for t, r in false)
            se = st.stdev(diffs) / n ** 0.5 if n > 1 else 0.0
            print(f"   stop -{pct}%: {st.mean(diffs) * 100:+.1f} points a trade (+-{2 * se * 100:.1f}); fired on "
                  f"{len(fired)}: {len(fired) - len(false)} never-graduates ({gain_ng * 100:+.0f} points in total), "
                  f"{len(false)} graduates sold that would have recovered ({cost_g * 100:+.0f} points)")
        dips = [t for t in trades if t["grad"] and (p := t["path"].low_between(t.get("seen_from", t["fill_t"]) + 1,
                                                                                 t["g"] or t["exit_t"]))
                and p <= 0.5 * t["entry"]]
        if dips:
            print(f"   graduates that were 50%+ under the buy on the curve first: {len(dips)}, at the exit "
                  f"{st.mean(t['ret'] for t in dips):+.0%} on average")


if __name__ == "__main__":
    main()
