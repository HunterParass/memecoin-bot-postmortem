"""pump.fun's Mayhem agent, read from the chain (Nov 8; research/MAYHEM_NOV08.md).

Mayhem mode: a creator opts in at launch; the Mayhem program (MAyhSmzXzV1pTf7LsNkrNwkWKTo4ougAJ1PPg47MD4e) mints an
extra 1B tokens into its sol-vault PDA's token account and an off-chain agent (the signer AGENT) buys and sells the coin
for 24 h through the program's Buy/Sell (on the curve) and BuyPumpSwap/SellPumpSwap (after graduation), then burns
what is left (BurnTokens). This script reads the mechanism: the agent's trade sizes and price impact from the pump
TradeEvent each trade logs, each coin's curve and mayhem-state accounts, and the agent's per-coin activity from the
mayhem-state PDA's signatures (launch, first trade, rhythm, the burn).

Mechanism only (sizes, counts, timings, reserves): no outcomes of the BOOST rule; Mayhem coins are never the rule's.
Read-only, public RPC, 0.3 requests a second (shared with other agents).

  python research/mayhem_agent_study.py --sample 30 --cache /tmp/mayhem_cache     # the agent's latest trades
  python research/mayhem_agent_study.py --coin <mint> --cache /tmp/mayhem_cache    # one coin's agent history
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import statistics as st
import struct
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from memebot.data.pool_price import bonding_curve_address, canonical_pool  # noqa: E402
from memebot.data.solana_rpc import derive_pda  # noqa: E402

MAYHEM_PROGRAM = "MAyhSmzXzV1pTf7LsNkrNwkWKTo4ougAJ1PPg47MD4e"
AGENT = "Gygj9QQby4j2jryqyqBHvLP7ctv2SaANgh4sCb69BUpA"        # signs every Mayhem trade (Nov 8: 1000 of 1000)
SOL_VAULT = "BwWK17cbHxwWBKZkUYvzxLcNQ1YVyaFezduWbtm2de6s"    # the program's ["sol-vault"] PDA: pays, holds the tokens
GLOBAL_PARAMS = "13ec7XdrjF3h3YcqBTFDSReRcUFwbCnJaAQspM4j6DDJ"
RPC = "https://api.mainnet-beta.solana.com"
GAP_S = 3.4                 # 0.3 requests a second at most
INIT_VSOL = 30.0            # a standard curve's starting virtual SOL; graduation at ~115
_last = [0.0]


def call(method: str, params: list, tries: int = 8):
    """One public-RPC call, rate-limited, backing off on 429s and network errors."""
    err = None
    for i in range(tries):
        wait = GAP_S - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                d = json.loads(r.read())
        except Exception as e:  # noqa: BLE001  (429s, timeouts: back off and retry)
            err = e
            time.sleep(min(60, 5 * 2 ** i))
            continue
        if "error" in d:
            err = d["error"]
            if "429" in str(err) or "Too many" in str(err):
                time.sleep(min(60, 5 * 2 ** i))
                continue
            return {"error": err}
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def mayhem_pdas(mint: str) -> dict:
    """The accounts that belong to one Mayhem coin: its mayhem-state (touched by every agent trade and the burn), its
    bonding curve and its canonical PumpSwap pool."""
    return {"state": derive_pda([b"mayhem-state", mint], MAYHEM_PROGRAM), "curve": bonding_curve_address(mint),
            "pool": canonical_pool(mint)}


def decode_trade_event(data_b64: str) -> dict | None:
    """pump's TradeEvent (the IDL's field order): mint, sol_amount, token_amount, is_buy, user, timestamp, then the
    curve's virtual and real reserves after the trade. Returns sizes in SOL and tokens, the curve's progress (its
    virtual SOL from 30 at launch to ~115 at graduation) and the trade's own price impact in percent."""
    try:
        raw = base64.b64decode(data_b64)
    except ValueError:
        return None
    if len(raw) < 8 + 32 + 17 + 32 + 8 + 32:
        return None
    o = 8 + 32
    sol, tok = struct.unpack_from("<QQ", raw, o)
    o += 16
    is_buy = bool(raw[o])
    o += 1 + 32 + 8
    vsol, vtok, rsol, rtok = struct.unpack_from("<QQQQ", raw, o)
    # another event's bytes in the same position read as absurd amounts: more than 10,000 SOL or 2B tokens
    if vtok == 0 or vsol == 0 or sol > 1e13 or tok > 2.1e15 or vsol > 1e13:
        return None
    before_tok = vtok + (tok if is_buy else -tok)
    before_sol = vsol - (sol if is_buy else -sol)
    if before_tok <= 0 or before_sol <= 0:
        return None
    impact = (vsol / vtok) / (before_sol / before_tok) - 1
    return {"sol": sol / 1e9, "tok": tok / 1e6, "buy": is_buy, "vsol": vsol / 1e9, "vtok": vtok / 1e6,
            "rsol": rsol / 1e9, "rtok": rtok / 1e6, "impact_pct": impact * 100,
            "progress": (vsol / 1e9 - INIT_VSOL) / 85.0}


def decode_mayhem_curve(raw: bytes) -> dict | None:
    """A pump bonding curve (the IDL's BondingCurve): reserves, complete, the Mayhem flag at byte 81, and (newer
    curves, 150+ bytes) initial_virtual_quote_reserves at byte 142."""
    if len(raw) < 83:
        return None
    v_tok, v_sol, r_tok, r_sol, supply = struct.unpack_from("<5Q", raw, 8)
    out = {"v_tok": v_tok / 1e6, "v_sol": v_sol / 1e9, "r_tok": r_tok / 1e6, "r_sol": r_sol / 1e9,
           "supply": supply / 1e6, "complete": bool(raw[48]), "mayhem": raw[81] == 1,
           "init_vsol": struct.unpack_from("<Q", raw, 142)[0] / 1e9 if len(raw) >= 150 else None}
    # SOL a token against a fresh standard curve's 30 SOL / 1.073B tokens: 1.0 at launch
    out["price_vs_launch"] = (out["v_sol"] / out["v_tok"]) / (INIT_VSOL / 1.073e9) if v_tok else None
    return out


def decode_mayhem_state(raw: bytes) -> dict | None:
    """The Mayhem program's per-coin state (layout read from the chain, Nov 8: 106 bytes): the 24 h window's start
    and end (i64 at 8 and 16), the mint (24..56), two signed 128-bit running totals at 56 and 72 (SOL and tokens;
    the token one equals the curve's real tokens minus a standard curve's 793.1M on every coin checked)."""
    if len(raw) < 96:
        return None
    start, end = struct.unpack_from("<qq", raw, 8)
    return {"start": start, "end": end, "window_h": (end - start) / 3600,
            "net_sol": int.from_bytes(raw[56:72], "little", signed=True) / 1e9,
            "net_tok": int.from_bytes(raw[72:88], "little", signed=True) / 1e6}


def summarise_agent_tx(sig: str, tx: dict | None) -> dict:
    """One Mayhem-agent transaction: which coin, what the sol-vault paid or received, the vault's token balance
    before and after, the instructions logged, and the pump TradeEvent decoded if there is one."""
    if not tx or "meta" not in tx:
        return {"sig": sig, "bad": str(tx)[:100]}
    meta = tx["meta"]
    keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
    out = {"sig": sig, "slot": tx.get("slot"), "t": tx.get("blockTime"), "err": meta.get("err"), "signer": keys[0]}
    if SOL_VAULT in keys:
        i = keys.index(SOL_VAULT)
        out["vault_sol_delta"] = (meta["postBalances"][i] - meta["preBalances"][i]) / 1e9
    pre = {(b["mint"], b["owner"]): float(b["uiTokenAmount"]["uiAmountString"]) for b in meta["preTokenBalances"]}
    for b in meta["postTokenBalances"]:
        if b["owner"] == SOL_VAULT:
            out["mint"] = b["mint"]
            out["vault_tok_pre"] = pre.get((b["mint"], b["owner"]))
            out["vault_tok_post"] = float(b["uiTokenAmount"]["uiAmountString"])
    logs = meta.get("logMessages") or []
    out["ix"] = [x.split("Instruction: ")[1] for x in logs if "Instruction: " in x][:6]
    for x in logs:
        if x.startswith("Program data: "):
            ev = decode_trade_event(x[len("Program data: "):])
            if ev:
                out["event"] = ev
                break
    return out


def activity_profile(sigs: list[dict], graduation: float | None = None) -> dict | None:
    """The agent's activity on one coin from its mayhem-state signatures (the first is the launch, the last the burn
    when the window has ended): counts, first trade after launch, gaps, the burn's delay, trades after graduation."""
    times = sorted(s["blockTime"] for s in sigs if s.get("blockTime"))
    if len(times) < 2:
        return None
    launch, last = times[0], times[-1]
    gaps = [b - a for a, b in zip(times, times[1:])]
    trades = times[1:]
    out = {"n": len(times), "launch": launch, "first_trade_s": trades[0] - launch, "last_s": last - launch,
           "median_gap_s": st.median(gaps), "p90_gap_s": sorted(gaps)[int(0.9 * (len(gaps) - 1))],
           "max_gap_s": max(gaps), "within_1h": sum(1 for t in trades if t - launch <= 3600),
           "burn_at_h": (last - launch) / 3600 if last - launch > 23 * 3600 else None}
    if graduation is not None:
        out["after_grad"] = sum(1 for t in trades if t > graduation)
        out["grad_after_launch_min"] = (graduation - launch) / 60
    return out


def _ts(t: float | None) -> str:
    return str(dt.datetime.fromtimestamp(t, dt.timezone.utc))[:19] if t else "?"


def cmd_sample(n: int, cache: Path) -> None:
    """The agent's latest 1,000 transactions, n of them spaced out and decoded: sizes, sides, impact, coins."""
    cache.mkdir(parents=True, exist_ok=True)
    sigs = call("getSignaturesForAddress", [AGENT, {"limit": 1000}])
    times = [s["blockTime"] for s in sigs if s.get("blockTime")]
    span = max(times) - min(times) if times else 0
    print(f"agent {AGENT}: {len(sigs)} transactions in {span} s ({len(sigs) / span if span else 0:.1f} a second), "
          f"{sum(1 for s in sigs if s.get('err'))} failed")
    rows = []
    for s in sigs[::max(1, len(sigs) // n)][:n]:
        p = cache / f"{s['signature']}.json"
        if p.exists():
            tx = json.loads(p.read_text())
        else:
            tx = call("getTransaction",
                      [s["signature"], {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
            p.write_text(json.dumps(tx))
        rows.append(summarise_agent_tx(s["signature"], tx))
    report_sample(rows)


def report_sample(rows: list[dict]) -> None:
    ev = [r["event"] for r in rows if r.get("event") and not r.get("err")]
    print(f"{len(ev)} trades decoded of {len(rows)}; coins {len({r.get('mint') for r in rows if r.get('mint')})}")
    if not ev:
        return
    sols = sorted(e["sol"] for e in ev)
    imp = sorted(abs(e["impact_pct"]) for e in ev)
    print(f"SOL a trade: median {st.median(sols):.4f}, p90 {sols[int(0.9 * (len(sols) - 1))]:.4f}, max {sols[-1]:.4f}")
    print(f"price impact: median {st.median(imp):.2f}%, p90 {imp[int(0.9 * (len(imp) - 1))]:.2f}%, max {imp[-1]:.2f}%")
    print(f"buys {sum(e['buy'] for e in ev)}, sells {sum(not e['buy'] for e in ev)}, net SOL "
          f"{sum(-e['sol'] if e['buy'] else e['sol'] for e in ev):+.3f}")
    print(f"curve progress at the trade: median {st.median(e['progress'] for e in ev) * 100:.0f}%, "
          f"real SOL in the curve: median {st.median(e['rsol'] for e in ev):.3f}")


def cmd_coin(mint: str, cache: Path) -> None:
    """One Mayhem coin: its curve and state accounts, and the agent's activity on it."""
    p = mayhem_pdas(mint)
    acc = call("getMultipleAccounts", [[p["curve"], p["state"]], {"encoding": "base64"}])
    vals = (acc or {}).get("value") or [None, None]
    if vals[0]:
        print("curve:", json.dumps(decode_mayhem_curve(base64.b64decode(vals[0]["data"][0]))))
    if vals[1]:
        print("state:", json.dumps(decode_mayhem_state(base64.b64decode(vals[1]["data"][0]))))
    sigs = call("getSignaturesForAddress", [p["state"], {"limit": 1000}])
    prof = activity_profile(sigs)
    if prof:
        prof["launch_utc"] = _ts(prof["launch"])
    print("agent activity:", json.dumps(prof))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sample", type=int, default=0, help="decode this many of the agent's latest transactions")
    ap.add_argument("--coin", help="one Mayhem coin's mint")
    ap.add_argument("--cache", default="/tmp/mayhem_cache")
    a = ap.parse_args()
    if a.sample:
        cmd_sample(a.sample, Path(a.cache))
    if a.coin:
        cmd_coin(a.coin, Path(a.cache))
    if not a.sample and not a.coin:
        ap.print_help()


if __name__ == "__main__":
    main()
