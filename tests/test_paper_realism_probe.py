"""research/paper_realism_probe.py: the decoders and the arithmetic the paper-realism check rests on (Nov 8)."""

from __future__ import annotations

import base64
import hashlib
import struct
import sys
from pathlib import Path

import base58
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import paper_realism_probe as pr  # noqa: E402

from memebot.config import ExecutionConfig  # noqa: E402
from memebot.constants import PUMP_AMM_PROGRAM  # noqa: E402
from memebot.models import Stage  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402

POOL = "9gBzgSa1D2qmh9ZQ7qgyLAHPb51ZTDCTC9QGkBJqARis"
USER = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"


def _pk(s: str) -> bytes:
    return base58.b58decode(s)


def test_level_before_is_the_price_before_the_trade_over_the_graduation_price():
    # a buy that ends exactly at completion started below it; a sale that ends there started above it
    buy = {"buy": True, "v_sol": int(pr.GRAD_V_SOL), "net": 5 * 10**9}
    sell = {"buy": False, "v_sol": int(pr.GRAD_V_SOL), "net": 5 * 10**9}
    assert pr.level_before({"buy": True, "v_sol": int(pr.GRAD_V_SOL), "net": 0}) == pytest.approx(1.0)
    assert pr.level_before(buy) < 1.0 < pr.level_before(sell)
    # the price is quadratic in the virtual SOL: 90% of the graduation price at sqrt(0.9) of its virtual SOL
    v = int(pr.GRAD_V_SOL * 0.9**0.5)
    assert pr.level_before({"buy": True, "v_sol": v, "net": 0}) == pytest.approx(0.9, rel=1e-6)


def test_curve_marginal_matches_the_constant_product():
    v = 100 * 10**9
    assert pr.curve_marginal(v) == pytest.approx(v * v / pr.K_RAW)
    assert pr.curve_marginal(2 * v) == pytest.approx(4 * pr.curve_marginal(v))


def test_pool_state_recovers_the_constant_product_prices_whatever_the_virtual_sol():
    B, Q, tok = 10**15, 120 * 10**9, 10**13      # Q holds real plus virtual SOL: the trade never says which
    gross = Q * tok // (B + tok)
    pre, post = pr.pool_state({"buy": False, "pool_tok": B, "tok": tok, "gross": gross})
    assert pre == pytest.approx(Q / B, rel=1e-6)
    assert post == pytest.approx((Q - gross) / (B + tok), rel=1e-6)
    q = 10**9
    base = B * q // (Q + q)
    pre_b, post_b = pr.pool_state({"buy": True, "pool_tok": B, "tok": base, "gross": q})
    assert pre_b == pytest.approx(Q / B, rel=1e-6)
    assert post_b == pytest.approx((Q + q) / (B - base), rel=1e-6)
    assert pr.pool_state({"buy": False, "pool_tok": 0, "tok": 1, "gross": 1}) == (0.0, 0.0)


def test_slim_sig_reads_the_custom_error_code():
    ok = pr.slim_sig({"signature": "a", "slot": 1, "blockTime": 2, "err": None})
    assert ok["ok"] and ok["err"] is None
    slip = pr.slim_sig({"signature": "b", "slot": 1, "blockTime": 2,
                        "err": {"InstructionError": [3, {"Custom": 6004}]}})
    assert not slip["ok"] and slip["err"] == 6004
    other = pr.slim_sig({"signature": "c", "slot": 1, "blockTime": 2,
                         "err": {"InstructionError": [1, "ProgramFailedToComplete"]}})
    assert other["err"] == "ProgramFailedToComplete"


def test_price_at_takes_the_last_trade_at_or_before_the_slot():
    path = [(10, 0, 1.0), (11, 0, 1.1), (11, 1, 1.2), (13, 0, 1.3)]
    assert pr.price_at(path, 13, 0, 2) == 1.2     # slot 11's last trade
    assert pr.price_at(path, 13, 0, 1) == 1.2     # nothing in slot 12
    assert pr.price_at(path, 13, 0, 5) is None


def test_paper_side_matches_the_executor_components():
    exe = ExecutionConfig()        # router "build", 0.0001 SOL priority fee
    costs = CostModel(exe)
    for size in (0.05, 0.1):
        side = pr.paper_side(size, True)
        assert side["fee"] == 1.25
        assert side["impact"] == pytest.approx(min(10.0, 100.0 * size / 60.0))
        assert side["fixed"] == pytest.approx(100.0 * costs.fixed_cost_sol(Stage.CURVE, 0.0001) / size)
        assert side["slip"] == pytest.approx(0.6 * 0.8)      # the mean of uniform(0.2, 1.0) x 80 bps
        assert pr.paper_side(size, False)["impact"] == pytest.approx(100.0 * size / (100.0 + size))


def _sell_event(B: int, Q_real: int, tok: int, gross: int, user_out: int, virtual: int) -> bytes:
    raw = bytearray(449)
    raw[0:8] = pr.ms.SELL_EVENT
    struct.pack_into("<q", raw, 8, 1793956367)
    struct.pack_into("<Q", raw, 16, tok)
    struct.pack_into("<Q", raw, 48, B)
    struct.pack_into("<Q", raw, 56, Q_real)
    struct.pack_into("<Q", raw, 64, gross)
    struct.pack_into("<Q", raw, 72, 20)          # lp 0.20%
    struct.pack_into("<Q", raw, 88, 93)          # protocol 0.93%
    struct.pack_into("<Q", raw, 112, user_out)
    raw[120:152] = _pk(POOL)
    raw[152:184] = _pk(USER)
    struct.pack_into("<Q", raw, 344, 30)         # creator 0.30%
    struct.pack_into("<Q", raw, 376, 2)          # buyback 0.02%
    raw[392:408] = virtual.to_bytes(16, "little", signed=True)
    return bytes(raw)


def test_amm_trades_reads_the_sell_event_fields_at_the_idl_offsets():
    B, Q, tok = 10**15, 85 * 10**9, 2 * 10**13
    gross = (Q + 17 * 10**9) * tok // (B + tok)
    raw = _sell_event(B, Q, tok, gross, gross * 9875 // 10000, 17 * 10**9)
    tx = {"meta": {"logMessages": ["Program data: " + base64.b64encode(raw).decode()], "innerInstructions": []}}
    rows = pr.amm_trades(tx, POOL)
    assert len(rows) == 1
    r = rows[0]
    assert not r["buy"] and r["user"] == USER and r["tok"] == tok and r["pool_tok"] == B and r["pool_sol"] == Q
    assert r["gross"] == gross and r["sol"] == gross * 9875 // 10000
    assert (r["lp_bps"], r["protocol_bps"], r["creator_bps"], r["buyback_bps"]) == (20, 93, 30, 2)
    assert r["virtual"] == 17 * 10**9
    assert pr.amm_trades(tx, USER) == []      # another pool's event is not this pool's trade


def test_failed_sell_decodes_the_pump_amm_sell_instruction():
    data = hashlib.sha256(b"global:sell").digest()[:8] + struct.pack("<QQ", 5 * 10**12, 70_000_000)
    ix = {"programIdIndex": 1, "data": base58.b58encode(data).decode()}
    tx = {"transaction": {"message": {"accountKeys": [USER, PUMP_AMM_PROGRAM], "instructions": [ix]}}, "meta": {}}
    assert pr.failed_sell(tx) == {"tok": 5 * 10**12, "min_sol": 70_000_000}
    tx["transaction"]["message"]["instructions"][0]["programIdIndex"] = 0
    assert pr.failed_sell(tx) is None


def test_boot_resamples_groups_not_rows():
    vals = [1.0] * 10 + [3.0] * 10
    lo, hi = pr.boot(vals, ["a"] * 10 + ["b"] * 10, n=500)
    assert lo == pytest.approx(1.0) and hi == pytest.approx(3.0)     # two coins: the mean is 1, 2 or 3
    assert pr.boot([1.0, 2.0], ["a", "a"]) == (pytest.approx(float("nan"), nan_ok=True),) * 2
