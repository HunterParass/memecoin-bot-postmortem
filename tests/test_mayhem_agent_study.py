"""The Mayhem agent study's decoders (research/mayhem_agent_study.py): synthetic accounts and events, no network."""

import base64
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import mayhem_agent_study as ms  # noqa: E402

MINT = "2hjxWSwyt5j1seNeAPcCynW2CBVHRooPjwbzsCWZpump"


def trade_event(sol: int, tok: int, buy: bool, vsol: int, vtok: int, rsol: int = 0, rtok: int = 0) -> str:
    raw = bytes(8) + bytes(32) + struct.pack("<QQ", sol, tok) + bytes([int(buy)]) + bytes(32) + struct.pack("<q", 0)
    raw += struct.pack("<QQQQ", vsol, vtok, rsol, rtok) + bytes(64)
    return base64.b64encode(raw).decode()


def test_trade_event_buy_sizes_and_impact():
    # a 0.02 SOL buy on a fresh standard curve: price up ~0.13%
    vsol0, vtok0 = 30_000_000_000, 1_073_000_000_000_000
    sol = 20_000_000
    vsol1 = vsol0 + sol
    vtok1 = vsol0 * vtok0 // vsol1
    e = ms.decode_trade_event(trade_event(sol, vtok0 - vtok1, True, vsol1, vtok1, rsol=sol))
    assert e["buy"] and abs(e["sol"] - 0.02) < 1e-9
    assert 0.12 < e["impact_pct"] < 0.14
    assert abs(e["progress"]) < 0.001 and abs(e["rsol"] - 0.02) < 1e-9


def test_trade_event_sell_is_negative_impact_and_bad_data_is_none():
    vsol1, vtok1 = 20_000_000_000, 1_600_000_000_000_000
    e = ms.decode_trade_event(trade_event(500_000_000, 42_000_000_000_000, False, vsol1, vtok1))
    assert not e["buy"] and e["impact_pct"] < 0
    assert ms.decode_trade_event(base64.b64encode(b"short").decode()) is None
    assert ms.decode_trade_event("!!not base64!!") is None


def curve_bytes(v_tok: int, v_sol: int, r_tok: int, r_sol: int, mayhem: bool, init_vsol: int | None) -> bytes:
    raw = bytearray(166 if init_vsol is not None else 83)
    struct.pack_into("<5Q", raw, 8, v_tok, v_sol, r_tok, r_sol, 1_000_000_000_000_000)
    raw[81] = int(mayhem)
    if init_vsol is not None:
        struct.pack_into("<Q", raw, 142, init_vsol)
    return bytes(raw)


def test_mayhem_curve_decode_reads_flag_reserves_and_initial_virtual_sol():
    c = ms.decode_mayhem_curve(curve_bytes(722_737_626_481_785, 653_598_420, 442_837_626_481_785, 1, True,
                                           30_000_000_000))
    assert c["mayhem"] and not c["complete"]
    assert abs(c["v_sol"] - 0.6536) < 1e-3 and abs(c["r_tok"] - 442_837_626.5) < 1
    assert c["init_vsol"] == 30.0
    assert c["price_vs_launch"] < 0.05          # a drained Mayhem curve: ~3% of its launch price
    old = ms.decode_mayhem_curve(curve_bytes(1_073_000_000_000_000, 30_000_000_000, 793_100_000_000_000, 0, False,
                                             None))
    assert old["init_vsol"] is None and not old["mayhem"] and abs(old["price_vs_launch"] - 1.0) < 1e-9
    assert ms.decode_mayhem_curve(b"\0" * 10) is None


def test_mayhem_state_decode_window_and_totals():
    raw = bytearray(106)
    struct.pack_into("<qq", raw, 8, 1_794_114_861, 1_794_201_261)
    raw[56:72] = (-271_620_214).to_bytes(16, "little", signed=True)
    raw[72:88] = (-350_262_373_518_215).to_bytes(16, "little", signed=True)
    s = ms.decode_mayhem_state(bytes(raw))
    assert s["window_h"] == 24.0 and abs(s["net_sol"] + 0.2716) < 1e-3 and abs(s["net_tok"] + 350_262_373.5) < 1
    assert ms.decode_mayhem_state(b"\0" * 20) is None


def fake_tx(sol_delta: int, pre_tok: str, post_tok: str, logs: list[str], err=None) -> dict:
    keys = [{"pubkey": ms.AGENT}, {"pubkey": ms.SOL_VAULT}, {"pubkey": MINT}]
    bal = {"mint": MINT, "owner": ms.SOL_VAULT}
    return {"slot": 1, "blockTime": 1_794_114_700,
            "transaction": {"message": {"accountKeys": keys}},
            "meta": {"err": err, "fee": 25000, "preBalances": [1, 10 ** 9, 0],
                     "postBalances": [1, 10 ** 9 + sol_delta, 0],
                     "preTokenBalances": [dict(bal, uiTokenAmount={"uiAmountString": pre_tok})],
                     "postTokenBalances": [dict(bal, uiTokenAmount={"uiAmountString": post_tok})],
                     "logMessages": logs}}


def test_summarise_agent_tx_reads_vault_moves_instructions_and_event():
    ev = trade_event(21_683_511, 1_291_161_093_321, True, 30_021_683_511, 1_072_225_000_000_000)
    tx = fake_tx(-21_683_511, "999030349.433321", "1000321510.526642",
                 ["Program MAyh invoke [1]", "Program log: Instruction: Buy", "Program log: Instruction: Buy",
                  f"Program data: {ev}"])
    s = ms.summarise_agent_tx("sig", tx)
    assert s["mint"] == MINT and s["ix"] == ["Buy", "Buy"]
    assert abs(s["vault_sol_delta"] + 0.021683511) < 1e-12
    assert s["vault_tok_post"] - s["vault_tok_pre"] > 1_000_000
    assert s["event"]["buy"] and abs(s["event"]["sol"] - 0.021683511) < 1e-12
    assert ms.summarise_agent_tx("sig", None) == {"sig": "sig", "bad": "None"}


def test_activity_profile_launch_rhythm_and_burn():
    t0 = 1_792_000_000
    times = [t0, t0 + 28, t0 + 33, t0 + 40, t0 + 1_800, t0 + 24 * 3600 + 270]
    sigs = [{"blockTime": t} for t in times]
    p = ms.activity_profile(sigs, graduation=t0 + 3_600)
    assert p["n"] == 6 and p["first_trade_s"] == 28 and p["within_1h"] == 4
    assert p["median_gap_s"] == 28 and p["max_gap_s"] == 24 * 3600 + 270 - 1_800   # gaps 28, 5, 7, 1760, 84870
    assert abs(p["burn_at_h"] - (24 + 270 / 3600)) < 1e-9
    assert p["after_grad"] == 1 and p["grad_after_launch_min"] == 60
    assert ms.activity_profile([{"blockTime": t0}]) is None
    assert ms.activity_profile([{"blockTime": t0}, {"blockTime": t0 + 60}])["burn_at_h"] is None


def test_mayhem_pdas_match_the_program_and_pump():
    p = ms.mayhem_pdas(MINT)
    assert p["state"] == "HwhMFXvPU6REXEhmnPeyTkkZX59kjCW7qGbVddFD1GMf"      # read from the chain Nov 8
    assert p["curve"] == "DFzV91sgKshMoN4hVtei3CgaWJZspTWdnxyhz9DjgmzE"
    assert p["pool"] == "F7FUBWJBGKXoJnan3sHxFFquswjwhjnmeD2tBDGtUDFQ"
