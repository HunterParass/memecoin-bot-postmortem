"""Round 9, score: the five frozen candidate scores for a graded 0-100 BOOST buy score (PLAN.md section 4).

This file holds only the candidates: how a raw shadow-book row becomes features known at the buy, how each fitted
candidate is fitted on training rows it is handed, and how every candidate scores a row. It opens no file and reads
no outcome itself; walkforward.py hands it the training rows' results and labels, earlier weeks only.

Frozen with the commit that adds it, before any walk-forward scoring ran. Nothing here is used by the bot.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression

# PLAN.md section 4's list F: recorded on most rule buys in every week, all known at or before the buy
HOLDERS = ("holders_top1_pct", "holders_top10_pct", "holders_creator_pct", "holders_program_pct")
CREATOR = ("creator_launches_seen", "creator_graduated_seen", "creator_rugged_seen")
TAPE = ("tape_buyers", "tape_buyers_5m", "tape_n_trades", "tape_avg_buy_sol", "tape_big_buy_5m_sol",
        "tape_vol_1m_sol", "tape_vol_5m_sol", "tape_net_5m_sol", "tape_sell_share", "tape_flipper_share",
        "tape_top1_share", "tape_top10_share", "tape_churn_per_wallet", "tape_buy_count_share_5m", "tape_complete")
BASE = ("frac", "minutes_to_buy", "age_min", "below_peak_pct", "replies", "ath_usd",
        "twitter", "telegram", "website", "holder_reward", "creator_named")
FEATS = BASE + HOLDERS + CREATOR + TAPE
GROUPS = {"holders": HOLDERS, "creator": CREATOR, "tape": TAPE}
LOG1P = {"minutes_to_buy", "age_min", "replies", "ath_usd", "creator_launches_seen", "creator_graduated_seen",
         "creator_rugged_seen", "tape_buyers", "tape_buyers_5m", "tape_n_trades", "tape_avg_buy_sol",
         "tape_big_buy_5m_sol", "tape_vol_1m_sol", "tape_vol_5m_sol"}
SIGNED_LOG = {"tape_net_5m_sol"}
# columns C5 reads beyond list F
EXTRA = ("grad_rank",)
C = 0.1                      # the L2 models' inverse regularisation (PLAN: C 0.1)
RHO_MIN = 0.05               # C1: |Spearman| in every training split
CLIP_RESULT = (-100.0, 300.0)
CANDIDATES = ("C1 stable-sign sum", "C2 never-graduates model", "C3 jackpot vs death", "C4 margin above the cuts",
              "C5 harsh hand-made")


def parse(row: dict) -> dict[str, float | None]:
    """The at-buy features of one shadow-book CSV row (strings) as floats; None when not recorded."""
    out: dict[str, float | None] = {}
    for k in FEATS + EXTRA:
        v = (row.get(k) or "").strip()
        if v in ("", "None", "nan"):
            out[k] = None
        elif v in ("True", "False"):
            out[k] = 1.0 if v == "True" else 0.0
        else:
            try:
                x = float(v)
            except ValueError:
                x = None
            out[k] = None if x is None or math.isnan(x) else x
    return out


def _tf(k: str, x: float) -> float:
    if k in LOG1P:
        return math.log1p(max(x, 0.0))
    if k in SIGNED_LOG:
        return math.copysign(math.log1p(abs(x)), x)
    return x


@dataclass
class Prep:
    """log1p, clip at the training 1st / 99th percentiles, the training median for a missing value plus one
    indicator per group, standardise. Fitted on training rows only."""
    med: dict = field(default_factory=dict)
    lo: dict = field(default_factory=dict)
    hi: dict = field(default_factory=dict)
    mu: np.ndarray | None = None
    sd: np.ndarray | None = None

    def _raw(self, rows: list[dict]) -> np.ndarray:
        cols = []
        for k in FEATS:
            col = [_tf(k, r[k]) if r.get(k) is not None else np.nan for r in rows]
            cols.append(col)
        for g in GROUPS.values():
            cols.append([float(all(r.get(k) is None for k in g)) for r in rows])
        return np.array(cols, dtype=float).T

    def fit(self, rows: list[dict]) -> "Prep":
        x = self._raw(rows)
        for j, k in enumerate(FEATS):
            v = x[:, j][~np.isnan(x[:, j])]
            self.med[k] = float(np.median(v)) if len(v) else 0.0
            self.lo[k], self.hi[k] = (float(np.percentile(v, 1)), float(np.percentile(v, 99))) if len(v) else (0, 0)
        z = self._fill(x)
        self.mu, sd = z.mean(axis=0), z.std(axis=0)
        self.sd = np.where(sd > 1e-12, sd, 1.0)
        return self

    def _fill(self, x: np.ndarray) -> np.ndarray:
        x = x.copy()
        for j, k in enumerate(FEATS):
            col = x[:, j]
            col[np.isnan(col)] = self.med[k]
            x[:, j] = np.clip(col, self.lo[k], self.hi[k])
        return x

    def transform(self, rows: list[dict]) -> np.ndarray:
        return (self._fill(self._raw(rows)) - self.mu) / self.sd


def pct_rank(train_scores: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """0-100: the share of the training rows' scores at or below each score (as grad_rank)."""
    ref = np.sort(np.asarray(train_scores, dtype=float))
    return 100.0 * np.searchsorted(ref, scores, side="right") / max(1, len(ref))


class C1StableSum:
    """Features whose Spearman correlation with the (clipped) result has one sign in every training split, with
    |rho| >= 0.05 in each; score = the sum of sign x the standardised value."""

    def fit(self, rows: list[dict], result: np.ndarray, splits: list[np.ndarray]) -> "C1StableSum":
        self.prep = Prep().fit(rows)
        y = np.clip(result, *CLIP_RESULT)
        self.kept: dict[str, float] = {}
        for j, k in enumerate(FEATS):
            signs = []
            for idx in splits:
                v = np.array([np.nan if rows[i].get(k) is None else rows[i][k] for i in idx], dtype=float)
                ok = ~np.isnan(v)
                if ok.sum() < 20 or np.nanstd(v[ok]) == 0:
                    signs = []
                    break
                rho = spearmanr(v[ok], y[idx][ok]).statistic
                if not np.isfinite(rho) or abs(rho) < RHO_MIN:
                    signs = []
                    break
                signs.append(np.sign(rho))
            if signs and len(set(signs)) == 1:
                self.kept[k] = float(signs[0])
        self.train = self.raw(rows)
        return self

    def raw(self, rows: list[dict]) -> np.ndarray:
        z = self.prep.transform(rows)
        s = np.zeros(len(rows))
        for j, k in enumerate(FEATS):
            if k in self.kept:
                s += self.kept[k] * z[:, j]
        return s

    def score(self, rows: list[dict]) -> np.ndarray:
        return pct_rank(self.train, self.raw(rows))


class C2NeverGrad:
    """L2 logistic regression of "never graduates" on list F; score = the predicted chance to graduate."""

    def fit(self, rows: list[dict], never: np.ndarray) -> "C2NeverGrad":
        self.prep = Prep().fit(rows)
        self.m = LogisticRegression(C=C, max_iter=5000).fit(self.prep.transform(rows), never.astype(int))
        self.train = self.raw(rows)
        return self

    def raw(self, rows: list[dict]) -> np.ndarray:
        p = self.m.predict_proba(self.prep.transform(rows))
        return p[:, list(self.m.classes_).index(0)]

    def score(self, rows: list[dict]) -> np.ndarray:
        return pct_rank(self.train, self.raw(rows))


class C3JackpotDeath:
    """Three-class L2 logistic regression (0 the rest, 1 jackpot, 2 death = never graduates); score = P(jackpot) -
    P(death)."""

    def fit(self, rows: list[dict], cls: np.ndarray) -> "C3JackpotDeath":
        self.prep = Prep().fit(rows)
        self.m = LogisticRegression(C=C, max_iter=5000).fit(self.prep.transform(rows), cls.astype(int))
        self.train = self.raw(rows)
        return self

    def raw(self, rows: list[dict]) -> np.ndarray:
        p = self.m.predict_proba(self.prep.transform(rows))
        cl = list(self.m.classes_)
        pj = p[:, cl.index(1)] if 1 in cl else 0.0
        pd = p[:, cl.index(2)] if 2 in cl else 0.0
        return pj - pd

    def score(self, rows: list[dict]) -> np.ndarray:
        return pct_rank(self.train, self.raw(rows))


def _clip01(x: float) -> float:
    return min(1.0, max(0.0, x))


def c4_margin(r: dict) -> float:
    """How far inside the scanner's three cuts the coin was at its trigger, 0-100 (nothing fitted)."""
    below, age, frac = r.get("below_peak_pct"), r.get("age_min"), r.get("frac")
    m_peak = 0.5 if below is None else _clip01(1 - below / 15.0)
    m_age = 0.5 if age is None else _clip01(1 - math.log1p(max(age, 0.0)) / math.log1p(720.0))
    m_first = 0.5 if frac is None else _clip01((0.97 - frac) / 0.37)
    return 100.0 * (m_peak + m_age + m_first) / 3.0


C5_RULES = (
    ("over 1 h old", lambda r: r.get("age_min") is not None and r["age_min"] > 60.0),
    ("10%+ below its high", lambda r: r.get("below_peak_pct") is not None and r["below_peak_pct"] >= 10.0),
    ("graduation model's bottom third", lambda r: r.get("grad_rank") is not None and r["grad_rank"] < 0.33),
    ("top 10 holders 35%+", lambda r: r.get("holders_top10_pct") is not None and r["holders_top10_pct"] >= 35.0),
    ("creator has a rug on record", lambda r: r.get("creator_rugged_seen") is not None
     and r["creator_rugged_seen"] >= 1.0),
)


def c5_harsh(r: dict) -> float:
    """100 less 20 for each warning sign (nothing fitted)."""
    return 100.0 - 20.0 * sum(1 for _, hit in C5_RULES if hit(r))


def c5_reasons(r: dict) -> list[str]:
    return [name for name, hit in C5_RULES if hit(r)]


def fit_and_score(train: list[dict], result: np.ndarray, never: np.ndarray, jackpot: np.ndarray,
                  splits: list[np.ndarray], test: list[dict]) -> tuple[dict[str, np.ndarray], dict]:
    """Fit the three fitted candidates on `train` (earlier weeks only) and score `test` with all five, 0-100.
    Returns the scores by candidate and a few facts about the fits (C1's kept features, the models' weights)."""
    cls = np.where(never, 2, np.where(jackpot, 1, 0))
    c1 = C1StableSum().fit(train, result, splits)
    c2 = C2NeverGrad().fit(train, never)
    c3 = C3JackpotDeath().fit(train, cls)
    scores = {CANDIDATES[0]: c1.score(test), CANDIDATES[1]: c2.score(test), CANDIDATES[2]: c3.score(test),
              CANDIDATES[3]: np.array([c4_margin(r) for r in test]),
              CANDIDATES[4]: np.array([c5_harsh(r) for r in test])}
    names = list(FEATS) + [f"{g} missing" for g in GROUPS]
    c2w = sorted(zip(names, -c2.m.coef_[0]), key=lambda t: -abs(t[1]))[:6]   # sign: + means more graduates
    info = {"c1_kept": c1.kept, "c2_top": [(k, round(float(w), 3)) for k, w in c2w],
            "train_rows": len(train), "train_never": int(never.sum()), "train_jackpots": int(jackpot.sum())}
    return scores, info
