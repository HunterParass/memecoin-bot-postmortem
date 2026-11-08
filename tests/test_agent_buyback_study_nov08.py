"""research/agent_buyback_study.py (Nov 8): the Pump Agent Payments decoders and the schedule maths, offline.
The fixture is one real buyback transaction of Nov 8 (mechanism only: no price or return in it)."""

import importlib.util
import json
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("agent_buyback_study", ROOT / "research" / "agent_buyback_study.py")
abs_ = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abs_)
TX = json.loads((ROOT / "tests" / "fixtures" / "agent_buyback_tx_nov08.json").read_text())


def test_the_events_decode_to_the_mint_the_currency_the_venue_and_the_split():
    ev = abs_.decode_events(TX["meta"]["logMessages"])
    assert len(ev["buybacks"]) == 1 and len(ev["dists"]) == 1
    b = ev["buybacks"][0]
    assert b["mint"] == "7HgfXftRBBqsYtAEYcqjGLQrNJLL6Tww9ek4rE3Apump"
    assert b["cur"] == abs_.SOL and b["swap"] == abs_.AMM
    assert b["burned"] == 7_343_275_371 and b["post"] == 95_281_254 and b["ts"] == TX["blockTime"]
    d = ev["dists"][0]
    assert d["bps"] == 10_000 and d["buyback_amt"] == 104_316_480 and d["withdraw_amt"] == 0


def test_the_buy_is_the_transfer_into_the_pool_not_the_distribution_into_the_vault():
    spent, depth, venue = abs_.spent_depth(TX, abs_.SOL, abs_.AMM)
    assert spent == 57_935_626                    # 0.058 SOL into the pool
    assert depth == 810_427_513_321               # the pool's 810 SOL after it
    assert venue == "BTTo7ETG7cSzeJQYiddaw7qNi12nNL2njnDrYBGYgriA"
    assert abs_.spent_depth(TX, abs_.SOL, "SomeOtherProgram") is None


def test_decode_tx_puts_the_pieces_together():
    row = abs_.decode_tx({"signature": "S", "blockTime": TX["blockTime"]}, TX)
    assert row["ix"] == ["AgentBuybackTrigger", "AgentDistributePayments", "AgentTransferExtraLamports"]
    assert row["spent"] == 57_935_626 and row["cur"] == abs_.SOL


def test_the_global_config_layout_and_pda():
    raw = abs_.GLOBAL_CONFIG_DISC + bytes([254]) + bytes([1]) * 32 + bytes([2]) * 32
    raw += bytes([3]) * 32 + bytes(32 * 9) + struct.pack("<Q", 233_878)
    g = abs_.decode_global_config(raw)
    assert g["agents_created"] == 233_878 and len(g["currencies"]) == 1
    assert g["buyback_authority"] == abs_.b58(bytes([2]) * 32)
    with pytest.raises(ValueError):
        abs_.decode_global_config(bytes(401))
    assert abs_.global_config_pda() == "ALeLWphFxNVNXpXFEC4Ssf2Jan1Wki72Us8tXMMrQuQZ"


def test_the_schedule_reads_runs_every_six_hours_at_33_47_past():
    base = 1_794_000_000 - (1_794_000_000 % 86_400) + 33 * 60 + 47     # 00:33:47 UTC
    times = []
    for run in range(8):
        start = base + run * 6 * 3600
        times += [start, start + 2, start + 305, start + 611, start + 905]
    s = abs_.schedule(times)
    assert s["runs"] == 8 and s["buys"] == 40
    assert s["by_hour"] == {0: 2, 6: 2, 12: 2, 18: 2}
    assert s["start_s_median"] == 33 * 60 + 47 and s["hours_between_runs_median"] == 6.0
    assert s["offset_minutes"] == [0, 5, 10, 15]
    assert abs_.batches([]) == [] and len(abs_.batches([1, 2, 5000])) == 2


def test_summarize_reports_the_impact_against_the_pool():
    row = abs_.decode_tx({"signature": "S", "blockTime": TX["blockTime"]}, TX)
    small = dict(row, sig="T", spent=10_000_000_000, depth=60_000_000_000)   # 10 SOL into a 60 SOL pool
    none = {"sig": "U", "t": 0, "ix": [], "cur": None, "swap": None, "spent": None, "depth": None,
            "ev": {"buybacks": [], "dists": []}}
    out = abs_.summarize([row, small, none])
    assert out["sampled"] == 3 and out["buybacks"] == 2 and out["mix"]["(none)"] == 1
    assert out["venues"] == {"pumpswap": 2, "curve": 0} and out["mints"] == 1 and out["bps"] == [10_000]
    sol = out["sol"]
    assert sol["n"] == 2 and sol["spent_max"] == 10.0 and sol["depth_min"] == 60.0
    assert sol["impact_pct_max"] == pytest.approx(40.0)      # 2 * 10 / 50
    assert sol["over_3pct"] == 1 and sol["over_1pct"] == 1
    assert sol["impact_pct_median"] < 40 and "usdc" not in out


def test_a_curve_buy_is_measured_against_the_virtual_30_sol_not_the_lamports():
    curve = {"swap": abs_.PUMP, "cur": abs_.SOL, "spent": 200_000_000, "depth": 400_000_000}   # 0.2 into 0.2 real
    assert abs_.impact_pct(curve) == pytest.approx(2 * 0.2 / 30.2 * 100)
    pool = {"swap": abs_.AMM, "cur": abs_.SOL, "spent": 200_000_000, "depth": 400_000_000}
    assert abs_.impact_pct(pool) == pytest.approx(200.0)
