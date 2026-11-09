"""research/sale_timing_study.py (Nov 8): the pricing of a sale rule on a synthetic late buyback."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import sale_timing_study as sts  # noqa: E402

GRAD = sts.GRAD_PRICE_SOL


def coin(last_t: float = 340.0, gap: float = 12.0, n: int = 29, drift: float = 0.0) -> dict:
    """A buyback whose last LAST_N buys are `gap` s apart and end at `last_t`: each buy lifts the price 2%, the
    pre-price of the next buy sits `drift` % above the previous pre-price; the vault empties 0.606 SOL a buy."""
    late = []
    k_max = sts.LAST_N
    p = GRAD
    for j in range(k_max):
        k = k_max - j
        t = last_t - (k - 1) * gap
        pre = p * (1 + drift / 100) ** j
        late.append({"t": t, "k": k, "p_pre": pre, "p_post": pre * 1.02, "vault_left": max(0.0, (k - 1) * 0.606)})
    return {"late": late, "entry": 0.9 * GRAD, "held": True, "buy_times": [b["t"] for b in late], "n_buys": n}


def test_price_uses_effective_reserves():
    # 60 real SOL + 17.584505 virtual over 300M tokens
    assert sts.price(60_000_000_000, 300_000_000_000_000) == pytest.approx((60 + 17.584505) / 300e6)


def test_today_sells_on_the_first_buy_from_294():
    c = coin(last_t=340.0, gap=12.0)   # buys at 340, 328, 316, 304, 292, ...
    hit = [b for b in c["late"] if 294 <= b["t"] <= 306][0]
    assert hit["t"] == 304 and hit["k"] == 4
    assert sts.today(c) == pytest.approx(sts.sale_on_buy(hit))
    assert sts.kth(c, 4) == pytest.approx(sts.today(c))


def test_today_falls_back_to_the_306_s_price_when_no_buy_is_in_the_window():
    c = coin(last_t=340.0, gap=12.0)
    c["late"] = [b for b in c["late"] if not (294 <= b["t"] <= 306)]   # the agent skipped that turn
    assert sts.today(c) == pytest.approx(sts.price_at(c["late"], 306.0))


def test_fixed_time_price_is_the_sawtooth_between_buys():
    c = coin(last_t=340.0, gap=12.0)
    a = [b for b in c["late"] if b["t"] == 292][0]
    b = [b for b in c["late"] if b["t"] == 304][0]
    mid = sts.price_at(c["late"], 298.0)
    assert mid == pytest.approx((a["p_post"] + b["p_pre"]) / 2)
    assert sts.price_at(c["late"], 350.0) is None   # after the last buy: no price here


def test_lambda_bounds_the_sale_between_pre_and_post():
    b = {"p_pre": 1.0, "p_post": 1.02}
    assert sts.sale_on_buy(b, 0.0) == 1.0 and sts.sale_on_buy(b, 1.0) == 1.02
    assert sts.sale_on_buy(b, 0.5) == pytest.approx(1.01)


def test_points_are_in_the_stake_after_the_sell_fee():
    c = coin()
    d = sts.points(c, 1.1 * c["entry"], 1.0 * c["entry"])
    assert d == pytest.approx(10 * (1 - sts.SELL_FEE))
    assert sts.points(c, None, 1.0) is None


def test_a_flat_path_gives_zero_difference_and_a_sliding_one_favours_an_earlier_sale():
    flat = coin(drift=0.0)
    assert sts.points(flat, sts.kth(flat, 6), sts.today(flat)) == pytest.approx(0.0)
    sliding = coin(drift=-1.0)     # each later buy starts 1% lower
    assert sts.points(sliding, sts.kth(sliding, 6), sts.today(sliding)) > 0
    assert sts.points(sliding, sts.kth(sliding, 1), sts.today(sliding)) < 0


def test_vault_rule_maps_to_buys_still_to_come():
    c = coin()
    # 1.9 SOL left: the buy after which 3 more buys (3 x 0.606 = 1.82) remain, i.e. the 4th from last
    assert sts.vault_rule(c, 1.9) == pytest.approx(sts.kth(c, 4))
    assert sts.vault_rule(c, 0.1) == pytest.approx(sts.kth(c, 1))


def test_bootstrap_interval_brackets_the_mean():
    m, lo, hi = sts.boot_ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert lo <= m <= hi and m == pytest.approx(3.0)
