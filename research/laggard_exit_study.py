"""Should our bot stop holding coins that haven't graduated? The user's observation (Oct 11): most -90% trades are
held to the 2-hour time stop, and their charts show a peak before one big crash, so an optimal bot would almost
never hold a coin for the full 2 hours.

QUESTION
For coins still on the bonding curve some minutes after our buy, does any exit beat holding them to the 120-min
time stop, once we count what it costs on the coins that graduate late (and that we'd sell too early)?

DATA (local, 1-second prices)
  W  the live watches (research/nongrad_study.py, research/stop_loss_study.watches()): 55 buys of our rule, each
     coin once, INCLUDING the 9 that never graduated within the time stop. The only set with never-graduates.
  O  272 October graduates our rule buys (research/stop_loss_study.october()): graduates only, so O can only show
     what a rule costs (late graduates sold before they graduate). Its 1-s prices start 30 min before graduation, so
     a rule that decides earlier than that on a coin is left out of O (counted).

PRE-REGISTERED RULES (written before any result below; fills at the first close 2 s after the decision, like the
bot; a coin that graduates before the rule fires is unaffected: the hybrid exit sells it as today)
  T(N)    time exit: still not graduated N minutes after the buy -> sell. N = 5, 10, 20, 30, 60
  G(M,X)  give-back on the curve: from M minutes after the buy, while not graduated, sell once the price closes X%
          below its highest close since the buy. M = 0, 5, 10; X = 20, 30
  U(N,Y)  sell the way back up: still not graduated N minutes after the buy -> sell the first time it closes at the
          buy price +Y% or more (else the time stop as today). N = 5, 10; Y = 0, 10
Per trade before costs (an extra sale on the curve also pays ~1.25% + fees, ignored here: it only makes rules worse).
Verdict: a rule is worth a shadow test only if it gains on W in total AND its cost on O (scaled to O's share of
late graduates) doesn't eat the gain.

  python research/laggard_exit_study.py      (~1 min)

RESULTS (Oct 11)
  The coins that never graduated (W, 9: SP, tig, CELL, Mario64, SOLTOPIA, b1t, 七仔 + cummies and SHARKCAT, which
  graduated 130 min after the buy, after the time stop): their peak after our buy was small and early, +1% to +25%
  (median +8%) within 0.1-2.3 min. Then: 3 crashed -90% within 5 min (one big sale), 4 bled over 10-60 min, 2 sank
  ~50% and drifted. Holding them to 2 h cost little beyond the first 10 minutes: -57% on average at 10 min, -67% at
  the time stop.
  The coins that graduated LATE are where the money is: AM graduated 21 min after the buy and made +394% (the best
  trade of all 55), PARILP 30 min +74%, SKY 57 min +59%, HIROI 20 min +16%, TOLL 86 min +10%. Before graduating
  they looked exactly like the losers: 16 of 46 graduates were under the buy 10 minutes in, most by 20-50%.
  Change a trade on W (55 buys; 90% bootstrap), points saved on the never-graduates and lost on graduates sold
  early, and the change a trade on O's 272 graduates:
    rule       W        [90%]             saved   cost  | O
    T(5)     -11.0  [-25.7, -0.2]   +167   -770  | -4.0
    T(10)    -13.6  [-28.5, -2.9]    +95   -844  | -1.6
    T(20)    -11.9  [-27.0, -1.5]    +41   -697  | -1.0
    T(30)     -4.8  [ -9.6, -0.5]    -24   -241  | -0.7
    T(60)     -1.8  [ -4.1, +0.1]    -24    -76  | -0.5
    G(0,20)  -10.2  [-25.7, +2.7]   +479  -1037  | -5.4     (give-back 20% from the peak, from the start)
    G(5,30)  -13.4  [-28.3, -2.7]   +104   -840  | -1.3
    G(10,30) -14.0  [-29.0, -3.3]    +66   -833  | -0.8
    U(5,0)    -7.0  [-21.2, +2.9]   +123   -510  | -3.0     (laggards sold on the way back to the buy price)
    U(10,10)  -8.9  [-23.3, -0.3]     +0   -488  | -0.4
  Every rule loses on both sets. Without AM (the +394% coin that graduated 21 min after the buy) they still lose:
  T(10) -6.1, T(30) -4.9, G(5,30) -5.8, U(10,0) -1.5 points a trade on W.
  FOLLOW-UP (Oct 12, the user's version, not pre-registered): U(N, +1%), sell the first close at the buy +1% once
  still on the curve N minutes in. W: N = 0 / 2 / 5 / 10 / 20 / 30 / 60 min -15.7 / -7.1 / -7.0 / -8.9 / -8.5 / -1.2 /
  +0.2 points a trade (O: -8.7 / -3.1 / -2.9 / -0.8 / -0.2 / -0.2 / 0.0). The never-graduates were last at +1% within
  0.1-2.4 min of the buy (7 of 9; Mario64 5.4 min, cummies 47 min, CELL never).
ANSWER: no. The 2-hour hold isn't where the loss comes from: the never-graduates lose most of their value in the
  first minutes, after a small early peak (median +8% within ~1 min), before anything that waits for graduation can
  tell them from the late graduates, which dip just as hard and include the best trades. Keep the time stop. What
  could help is telling never-graduates apart at the BUY (entry selection), not selling them later. On the home PC
  the dashboard's Insights tab now measures the same thing on our own trades (peak, when, what an exit at N minutes
  would have changed). Ideas #306.
"""

from __future__ import annotations

import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stop_loss_study as sl  # noqa: E402

REACT = sl.REACT_S
TIME_STOP = sl.TIME_STOP_S


def graduates_before(t, when):
    return t["g"] is not None and t["g"] <= when


def rule_T(t, n_min):
    """Sell if still not graduated n minutes after the buy."""
    d = t["fill_t"] + n_min * 60
    if graduates_before(t, d) or d >= t["exit_t"]:
        return t["ret"], False
    p = t["path"].first_close_from(d + REACT)
    return (p / t["entry"] - 1, True) if p else (t["ret"], False)


def rule_G(t, m_min, x_pct):
    """From m minutes, while on the curve, sell once the close is x% under its highest close since the buy."""
    path, f = t["path"], t["fill_t"]
    end = min(t["exit_t"], t["g"] if t["g"] is not None else t["exit_t"])
    peak = t["entry"]
    import bisect
    i = bisect.bisect_right(path.ts, f)
    for r in path.rows[i:]:
        if r[0] >= end:
            break
        peak = max(peak, r[2])
        if r[0] >= f + m_min * 60 and r[2] <= peak * (1 - x_pct / 100):
            p = path.first_close_from(r[0] + REACT)
            return (p / t["entry"] - 1, True) if p else (t["ret"], False)
    return t["ret"], False


def rule_U(t, n_min, y_pct):
    """Still not graduated n minutes in: sell the first time it closes at the buy +y% or more (else as today)."""
    path, f = t["path"], t["fill_t"]
    d = f + n_min * 60
    if graduates_before(t, d):
        return t["ret"], False
    end = min(t["exit_t"], t["g"] if t["g"] is not None else t["exit_t"])
    import bisect
    i = bisect.bisect_left(path.ts, d)
    for r in path.rows[i:]:
        if r[0] >= end:
            break
        if r[2] >= t["entry"] * (1 + y_pct / 100):
            p = path.first_close_from(r[0] + REACT)
            return (p / t["entry"] - 1, True) if p else (t["ret"], False)
    return t["ret"], False


RULES = ([(f"T({n})", lambda t, n=n: rule_T(t, n)) for n in (5, 10, 20, 30, 60)]
         + [(f"G({m},{x})", lambda t, m=m, x=x: rule_G(t, m, x)) for m in (0, 5, 10) for x in (20, 30)]
         + [(f"U({n},{y})", lambda t, n=n, y=y: rule_U(t, n, y)) for n in (5, 10) for y in (0, 10)])


def boot(diffs, n=4000, seed=1):
    rng = random.Random(seed)
    k = len(diffs)
    means = sorted(sum(rng.choice(diffs) for _ in range(k)) / k for _ in range(n))
    return means[int(0.05 * n)], means[int(0.95 * n)]


def main() -> None:
    W = sl.watches()
    O = [t for t in sl.october()]
    ng = [t for t in W if not t["grad"]]
    print(f"W: {len(W)} buys, {len(ng)} not graduated within the 2 h time stop; O: {len(O)} October graduates")
    print("\nnever-graduates: peak after the buy, when, and the price at 10 min vs the time stop")
    for t in sorted(ng, key=lambda t: t["ret"]):
        rows = [r for r in t["path"].rows if t["fill_t"] < r[0] <= t["exit_t"]]
        pk = max(rows, key=lambda r: r[2])
        p10 = t["path"].at(t["fill_t"] + 600)
        print(f"  {t['sym'][:10]:10s} peak {(pk[2] / t['entry'] - 1) * 100:+5.1f}% at {(pk[0] - t['fill_t']) / 60:4.1f} min,"
              f" 10 min {(p10 / t['entry'] - 1) * 100:+5.0f}%, time stop {t['ret'] * 100:+5.0f}%")
    late = [t for t in W if t["grad"] and t["g"] - t["fill_t"] > 600]
    print(f"\ngraduates more than 10 min after the buy (W): {len(late)}, their result {st.mean(t['ret'] for t in late) * 100:+.1f}%"
          f" a trade (all graduates {st.mean(t['ret'] for t in W if t['grad']) * 100:+.1f}%)")
    print("\nrule      W: change a trade [90%]   fired   saved on never-grads  cost on graduates | O: change a trade, fired, unseen")
    for name, fn in RULES:
        diffs, fired, save, cost = [], 0, 0.0, 0.0
        for t in W:
            r, f = fn(t)
            d = (r - t["ret"]) * 100
            diffs.append(d)
            fired += f
            if t["grad"]:
                cost += d
            else:
                save += d
        lo, hi = boot(diffs)
        od, of, unseen = [], 0, 0
        for t in O:
            seen_from = t.get("seen_from", t["fill_t"])
            r, f = fn(t)
            if f and name.startswith(("T", "U")):
                n = int(name[2:].split(",")[0].rstrip(")"))
                if t["fill_t"] + n * 60 < seen_from:
                    unseen += 1
                    continue
            od.append((r - t["ret"]) * 100)
            of += f
        print(f"  {name:8s} {st.mean(diffs):+7.2f} [{lo:+6.2f}, {hi:+6.2f}]  {fired:3d}   {save:+8.0f} pts        {cost:+8.0f} pts"
              f"      | {st.mean(od):+6.2f}, {of}, {unseen}")
    print("\nverdict: a rule must gain on W in total and not lose more on O's graduates. "
          "Positive W with a negative O means the never-graduates' savings are paid for by the late graduates.")


if __name__ == "__main__":
    main()
