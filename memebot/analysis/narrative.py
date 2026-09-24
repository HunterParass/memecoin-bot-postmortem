"""Narrative radar: spot a viral moment from the flood of copycat launches it causes.

When something goes viral (an Elon post, a news story, a meme), dozens of
pump.fun tokens named after it appear within minutes. We already receive every
launch for free from PumpPortal, so we can see the burst without paying for the
X API and without racing the sub-second tweet snipers:

  - every launch name/symbol is split into keywords
  - each keyword has a slowly decaying "normal rate" (a 6-hour memory)
  - a keyword with >= 5 launches in 10 minutes at >= 4x its normal rate is HOT

The radar does not buy anything. It tags tokens with how hot their narrative is
(ML features, an optional score component whose weight starts at 0, and the
daily report), so the bot's own data can show whether riding a hot narrative
helps before any money depends on it. The research warning stands: copycats
that just link someone else's tweet graduate LESS often (1.1% vs 2.5%), so the
first copies are usually the worst buys.
"""

from __future__ import annotations

import math
import re
from collections import deque
from dataclasses import dataclass

STOPWORDS = frozenset("""
the and for with coin token tokens sol solana pump pumpfun fun meme memes memecoin official new first real just
this that your our you who what when why how get has not are was all its his her him she they them from out
now one two big lol xyz inc ltd dao app bot com www http https
""".split())

MAX_TRACKED_MINTS = 200_000


def keywords(name: str | None, symbol: str | None) -> frozenset[str]:
    """Words that identify a narrative: 'BabyElonDoge' / 'ELONDOGE' -> {baby, elon, doge, elondoge}."""
    name, symbol = name or "", symbol or ""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", f"{name} {symbol}")
    out = {w for w in re.findall(r"[a-z0-9]+", text.lower())
           if 3 <= len(w) <= 20 and not w.isdigit() and w not in STOPWORDS}
    sym = re.sub(r"[^a-z0-9]", "", symbol.lower())
    if 3 <= len(sym) <= 12 and not sym.isdigit() and sym not in STOPWORDS:
        out.add(sym)
    return frozenset(out)


@dataclass
class Narrative:
    keyword: str
    launches: int        # launches in the window
    heat: float          # launches vs what this keyword normally gets in a window
    first_mint: str
    first_ts: float


class NarrativeRadar:
    def __init__(self, window_s: float = 600.0, baseline_tau_s: float = 6 * 3600.0, min_launches: int = 5,
                 min_heat: float = 4.0, realert_s: float = 3 * 3600.0, warmup_s: float = 2 * 3600.0) -> None:
        self.window_s = window_s
        # Until the radar has watched this long it can't know a keyword's normal rate, and every
        # common word would look "hot". No alerts and no heat features during the warm-up.
        self.warmup_s = warmup_s
        self.started: float | None = None
        self.tau = baseline_tau_s
        self.min_launches = min_launches
        self.min_heat = min_heat
        self.realert_s = realert_s
        self.recent: dict[str, deque[tuple[float, str]]] = {}
        self.rate: dict[str, tuple[float, float]] = {}          # keyword -> (decayed count, at ts)
        # mint -> (launch ts, keywords, heat at launch, its place in that wave: 1 = first copy)
        self.mints: dict[str, tuple[float, frozenset[str], float, float]] = {}
        self.alerted: dict[str, float] = {}
        self.day_peaks: dict[str, int] = {}
        self._n = 0

    # ------------------------------------------------------------- intake
    def on_launch(self, mint: str, name: str | None, symbol: str | None, ts: float) -> list[Narrative]:
        """Record a launch. Returns narratives that just turned hot (for logging/alerts)."""
        kws = keywords(name, symbol)
        if self.started is None:
            self.started = ts
        warm = ts - self.started >= self.warmup_s
        newly: list[Narrative] = []
        best_heat, rank = 0.0, math.nan
        for k in kws:
            dq = self.recent.setdefault(k, deque())
            dq.append((ts, mint))
            c, last = self.rate.get(k, (0.0, ts))
            self.rate[k] = (c * math.exp(-max(0.0, ts - last) / self.tau) + 1.0, ts)
            n, heat = self._measure(k, ts)
            if heat > best_heat:
                best_heat, rank = heat, float(n)
            self.day_peaks[k] = max(self.day_peaks.get(k, 0), n)
            if warm and n >= self.min_launches and heat >= self.min_heat and ts - self.alerted.get(k, -1e18) > self.realert_s:
                self.alerted[k] = ts
                first_ts, first_mint = dq[0]
                newly.append(Narrative(k, n, heat, first_mint, first_ts))
        self.mints[mint] = (ts, kws, best_heat if warm else math.nan, rank if warm else math.nan)
        self._n += 1
        if self._n % 2000 == 0:
            self.prune(ts)
        return newly

    def _measure(self, k: str, now: float) -> tuple[int, float]:
        dq = self.recent.get(k)
        if not dq:
            return 0, 0.0
        while dq and dq[0][0] < now - self.window_s:
            dq.popleft()
        n = len(dq)
        c, last = self.rate.get(k, (0.0, now))
        background = max(0.0, c * math.exp(-max(0.0, now - last) / self.tau) - n)
        expected = background * self.window_s / self.tau
        return n, n / (expected + 0.5)

    # ------------------------------------------------------------ queries
    def hot(self, now: float, limit: int = 5) -> list[Narrative]:
        if not self.warmed_up(now):
            return []
        out = []
        for k in list(self.recent):
            n, heat = self._measure(k, now)
            if n >= self.min_launches and heat >= self.min_heat:
                first_ts, first_mint = self.recent[k][0]
                out.append(Narrative(k, n, heat, first_mint, first_ts))
        return sorted(out, key=lambda x: (x.heat, x.launches), reverse=True)[:limit]

    def warmed_up(self, now: float) -> bool:
        return self.started is not None and now - self.started >= self.warmup_s

    def features(self, mint: str, name: str | None, symbol: str | None, now: float) -> dict[str, float]:
        """How hot this token's narrative is now / was at launch, and how early it was in the wave."""
        if not self.warmed_up(now):
            return {"narrative_heat_now": math.nan, "narrative_launches": math.nan,
                    "narrative_heat_launch": math.nan, "narrative_rank": math.nan}
        rec = self.mints.get(mint)
        kws = rec[1] if rec else keywords(name, symbol)
        heat_now, launches = 0.0, 0
        for k in kws:
            n, heat = self._measure(k, now)
            if heat > heat_now:
                heat_now, launches = heat, n
        return {
            "narrative_heat_now": heat_now,
            "narrative_launches": float(launches),
            "narrative_heat_launch": rec[2] if rec else math.nan,
            "narrative_rank": rec[3] if rec else math.nan,
        }

    def top_of_day(self, limit: int = 5) -> list[tuple[str, int]]:
        peaks = [(k, n) for k, n in self.day_peaks.items() if n >= self.min_launches and k in self.alerted]
        return sorted(peaks, key=lambda kv: kv[1], reverse=True)[:limit]

    def reset_day(self) -> None:
        self.day_peaks = {}

    def prune(self, now: float) -> None:
        for dq in self.recent.values():
            while dq and dq[0][0] < now - self.window_s:
                dq.popleft()
        for k in list(self.rate):
            c, last = self.rate[k]
            if c * math.exp(-(now - last) / self.tau) < 0.05 and not self.recent.get(k):
                self.rate.pop(k, None)
                self.recent.pop(k, None)
        for k in [k for k, dq in self.recent.items() if not dq]:
            self.recent.pop(k, None)
        cutoff = now - 48 * 3600
        for m in [m for m, rec in self.mints.items() if rec[0] < cutoff]:
            self.mints.pop(m, None)
        if len(self.mints) > MAX_TRACKED_MINTS:
            for m in sorted(self.mints, key=lambda m: self.mints[m][0])[: len(self.mints) - MAX_TRACKED_MINTS]:
                self.mints.pop(m, None)
        for k in [k for k, t in self.alerted.items() if now - t > 24 * 3600]:
            self.alerted.pop(k, None)
