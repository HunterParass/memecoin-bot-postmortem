"""pump.fun's Tokenized Agent buybacks: who buys, when, how much, into how deep a pool (Nov 8;
research/AGENT_BUYBACKS_NOV08.md).

The Pump Agent Payments program (AgenTMiC2…, shipped Mar 13 2026, closed to new launches Jun 30 2026) holds each
agent's revenue; pump.fun's buyback authority (a key read from the program's global config) runs one off-chain
job that calls `agent_distribute_payments` + `agent_buyback_trigger` for the agents with revenue, then burns what it
bought. This script reads the mechanism from the public RPC (<= 0.3 requests a second): the global config (the
authority, the number of agents ever created), the authority's signature history (the schedule), and a sample of
its transactions (what ran, the quote spent, the venue's quote balance after the buy, the mint, the venue).

Mechanism only: no prices, no returns, no outcome of any rule. The decoded events are pump.fun's own (the IDL ships
inside @pump-fun/agent-payments-sdk 2.0.0).

  python research/agent_buyback_study.py global                 # the authority and the agent count (1 call)
  python research/agent_buyback_study.py sigs [--pages N]       # the authority's signatures -> ba_sigs.json
  python research/agent_buyback_study.py batches                # the schedule, from ba_sigs.json (no network)
  python research/agent_buyback_study.py sample [--step K]      # every K-th signature decoded -> sample.json
  python research/agent_buyback_study.py report                 # the sample's numbers (no network)
"""

from __future__ import annotations

import argparse
import base64
import json
import statistics as st
import struct
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research" / "agent_buybacks"
RPC = "https://api.mainnet-beta.solana.com"
PROGRAM = "AgenTMiC2hvxGebTsgmsD4HHBa8WEcqGFf87iwRRxLo7"
PUMP = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
# Anchor discriminators from the SDK's IDL
GLOBAL_CONFIG_DISC = bytes([149, 8, 156, 202, 160, 252, 176, 217])
BUYBACK_EVENT = bytes([139, 240, 9, 225, 214, 63, 232, 165])
DISTRIBUTE_EVENT = bytes([137, 116, 114, 140, 54, 111, 230, 26])
BATCH_GAP_S = 1200      # a run of buys with no 20-minute hole is one job run
CURVE_VIRTUAL_SOL = 30.0    # memebot.constants.PUMP_INITIAL_VIRTUAL_SOL
_last = [0.0]


def b58(raw: bytes) -> str:
    from solders.pubkey import Pubkey
    return str(Pubkey.from_bytes(raw))


def global_config_pda() -> str:
    from solders.pubkey import Pubkey
    return str(Pubkey.find_program_address([b"global-config"], Pubkey.from_string(PROGRAM))[0])


def decode_global_config(raw: bytes) -> dict:
    """The program's GlobalConfig account: the authorities, the currencies and the agent sequence number."""
    if raw[:8] != GLOBAL_CONFIG_DISC:
        raise ValueError("not a GlobalConfig account")
    o = 9    # discriminator + bump
    protocol = b58(raw[o:o + 32])
    buyback = b58(raw[o + 32:o + 64])
    o += 64
    currencies = [b58(raw[o + 32 * i:o + 32 * (i + 1)]) for i in range(10)]
    seq = struct.unpack_from("<Q", raw, o + 320)[0]
    return {"protocol_authority": protocol, "buyback_authority": buyback, "agents_created": seq,
            "currencies": [c for c in currencies if c != "11111111111111111111111111111111"]}


def decode_events(logs: list[str]) -> dict:
    """The program's own events in a transaction's logs: buybacks (mint, currency, tokens burned, venue) and
    distributions (the buyback share in bps, the quote moved to the buyback vault and to the creator)."""
    ev = {"buybacks": [], "dists": []}
    for line in logs:
        if not line.startswith("Program data: "):
            continue
        raw = base64.b64decode(line[len("Program data: "):])
        if raw[:8] == BUYBACK_EVENT:
            mint, cur, swap = b58(raw[8:40]), b58(raw[40:72]), b58(raw[80:112])
            burned = struct.unpack_from("<Q", raw, 72)[0]
            new_burned, post, ts = struct.unpack_from("<QQq", raw, 112)
            ev["buybacks"].append({"mint": mint, "cur": cur, "burned": burned, "swap": swap, "post": post, "ts": ts})
        elif raw[:8] == DISTRIBUTE_EVENT:
            cur = b58(raw[40:72])
            bps = struct.unpack_from("<H", raw, 72)[0]
            bb, wd, ts = struct.unpack_from("<QQq", raw, 74)
            ev["dists"].append({"cur": cur, "bps": bps, "buyback_amt": bb, "withdraw_amt": wd, "ts": ts})
    return ev


def spent_depth(tx: dict, cur: str, swap: str) -> tuple[int, int, str] | None:
    """The quote the buyback pushed into the venue, the venue's quote balance after it, and the venue account.
    On PumpSwap the buyback vault both receives (the distribution) and sends; the pool's vault only receives, so
    the biggest quote transfer to an account that is never a source is the buy. On the curve the SOL moves as
    lamports to the bonding curve account."""
    meta = tx["meta"]
    keys = [a["pubkey"] for a in tx["transaction"]["message"]["accountKeys"]]
    idx = {k: i for i, k in enumerate(keys)}
    inner = [ix for grp in meta.get("innerInstructions") or [] for ix in grp["instructions"]]
    parsed = [(ix.get("program"), ix.get("parsed") or {}) for ix in inner]
    best = None
    if swap == AMM:
        post_tok = {b["accountIndex"]: int(b["uiTokenAmount"]["amount"]) for b in meta.get("postTokenBalances") or []}
        sources = {(p.get("info") or {}).get("source") for _, p in parsed
                   if p.get("type") in ("transfer", "transferChecked")}
        for prog, p in parsed:
            info = p.get("info") or {}
            if p.get("type") not in ("transfer", "transferChecked") or info.get("mint") not in (None, cur):
                continue
            amt = int((info.get("tokenAmount") or {}).get("amount") or info.get("amount") or 0)
            dest = info.get("destination")
            if dest in sources or dest not in idx or post_tok.get(idx[dest]) is None:
                continue
            if best is None or amt > best[0]:
                best = (amt, post_tok[idx[dest]], dest)
    elif swap == PUMP:
        for prog, p in parsed:
            if prog == "system" and p.get("type") == "transfer":
                amt, dest = int(p["info"]["lamports"]), p["info"]["destination"]
                if dest in idx and (best is None or amt > best[0]):
                    best = (amt, meta["postBalances"][idx[dest]], dest)
    return best


def batches(times: list[int], gap: int = BATCH_GAP_S) -> list[list[int]]:
    """Runs of block times with no hole over `gap` seconds: one job run each."""
    ts = sorted(times)
    if not ts:
        return []
    out = [[ts[0]]]
    for a, b in zip(ts, ts[1:]):
        if b - a > gap:
            out.append([b])
        else:
            out[-1].append(b)
    return out


def schedule(times: list[int]) -> dict:
    """The job's clock: when its runs start (hour and seconds past the hour), how often, how long they last."""
    bs = batches(times)
    starts = [datetime.fromtimestamp(b[0], tz=timezone.utc) for b in bs]
    by_hour = {}
    for s in starts:
        by_hour[s.hour] = by_hour.get(s.hour, 0) + 1
    secs = sorted(s.minute * 60 + s.second for s in starts)
    offs = sorted(t - b[0] for b in bs for t in b)
    gaps = sorted((y[0] - x[0]) / 3600 for x, y in zip(bs, bs[1:]))
    q = (lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))]) if secs else (lambda xs, p: None)
    return {"runs": len(bs), "buys": len(times), "by_hour": dict(sorted(by_hour.items())),
            "start_s_median": st.median(secs) if secs else None, "start_s_p10": q(secs, 0.1),
            "start_s_p90": q(secs, 0.9), "run_len_s_median": st.median(b[-1] - b[0] for b in bs) if bs else None,
            "hours_between_runs_median": st.median(gaps) if gaps else None,
            "offset_minutes": sorted({round(o / 60) for o in offs})[:12]}


def impact_pct(row: dict) -> float:
    """The price move of one buyback, in percent: constant product, a buy of q into a venue holding Q before it
    moves the price by about 2q/Q. On the bonding curve the SOL side is virtual (30 SOL at launch plus the real
    SOL), so a curve's lamport balance understates its depth by ~30 SOL."""
    before = row["depth"] - row["spent"]
    if row["swap"] == PUMP and row["cur"] == SOL:
        before += CURVE_VIRTUAL_SOL * 1e9
    return row["spent"] / max(1, before) * 2 * 100


def summarize(rows: list[dict]) -> dict:
    """The sample's numbers: the instruction mix, and for buybacks the quote spent, the depth and the impact."""
    mix = {}
    for r in rows:
        key = "+".join(n.replace("Agent", "") for n in r.get("ix") or []) or "(none)"
        mix[key] = mix.get(key, 0) + 1
    bb = [r for r in rows if r.get("spent") and r.get("depth")]
    sol = [r for r in bb if r["cur"] == SOL]
    usdc = [r for r in bb if r["cur"] == USDC]
    out = {"sampled": len(rows), "buybacks": len(bb), "mix": mix,
           "venues": {"pumpswap": sum(r["swap"] == AMM for r in bb), "curve": sum(r["swap"] == PUMP for r in bb)},
           "mints": len({r["ev"]["buybacks"][0]["mint"] for r in bb}),
           "bps": sorted({d["bps"] for r in rows for d in r["ev"]["dists"]})}
    for name, rs in (("sol", sol), ("usdc", usdc)):
        if not rs:
            continue
        unit = 1e9 if name == "sol" else 1e6
        spent = sorted(r["spent"] / unit for r in rs)
        depth = sorted(r["depth"] / unit for r in rs)
        impact = sorted(impact_pct(r) for r in rs)
        q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))]  # noqa: E731
        out[name] = {"n": len(rs), "spent_median": st.median(spent), "spent_p90": q(spent, 0.9),
                     "spent_max": max(spent), "spent_sum": sum(spent), "depth_median": st.median(depth),
                     "depth_min": min(depth), "impact_pct_median": st.median(impact),
                     "impact_pct_p90": q(impact, 0.9), "impact_pct_max": max(impact),
                     "over_1pct": sum(i > 1 for i in impact), "over_3pct": sum(i > 3 for i in impact)}
    return out


def call(method: str, params: list, gap: float = 3.4, tries: int = 8):
    err = None
    for i in range(tries):
        wait = gap - (time.time() - _last[0])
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
            if "429" not in str(err) and "Too many" not in str(err):
                break
            time.sleep(min(60, 5 * 2 ** i))
            continue
        return d.get("result")
    raise RuntimeError(f"{method}: {err}")


def cmd_global() -> dict:
    info = call("getAccountInfo", [global_config_pda(), {"encoding": "base64"}])
    g = decode_global_config(base64.b64decode(info["value"]["data"][0]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "global.json").write_text(json.dumps(g, indent=1))
    return g


def cmd_sigs(pages: int) -> list[dict]:
    g = json.loads((OUT / "global.json").read_text())
    sigs, before = [], None
    for _ in range(pages):
        opt = {"limit": 1000}
        if before:
            opt["before"] = before
        page = call("getSignaturesForAddress", [g["buyback_authority"], opt]) or []
        sigs += page
        if len(page) < 1000:
            break
        before = page[-1]["signature"]
    (OUT / "ba_sigs.json").write_text(json.dumps(sigs))
    return sigs


def decode_tx(sig: dict, tx: dict) -> dict:
    logs = tx["meta"].get("logMessages") or []
    names = sorted({ln.split("Instruction: ")[1] for ln in logs if "Instruction: Agent" in ln})
    ev = decode_events(logs)
    cur = ev["buybacks"][0]["cur"] if ev["buybacks"] else None
    swap = ev["buybacks"][0]["swap"] if ev["buybacks"] else None
    sd = spent_depth(tx, cur, swap) if cur else None
    return {"sig": sig["signature"], "t": sig["blockTime"], "ix": names, "cur": cur, "swap": swap,
            "spent": sd[0] if sd else None, "depth": sd[1] if sd else None, "venue": sd[2] if sd else None,
            "ev": ev, "fee": tx["meta"].get("fee"), "cu": tx["meta"].get("computeUnitsConsumed")}


def cmd_sample(step: int) -> list[dict]:
    sigs = [s for s in json.loads((OUT / "ba_sigs.json").read_text()) if s.get("err") is None]
    path = OUT / "sample.json"
    rows = json.loads(path.read_text()) if path.exists() else []
    done = {r["sig"] for r in rows}
    for s in sigs[::step]:
        if s["signature"] in done:
            continue
        tx = call("getTransaction", [s["signature"], {"encoding": "jsonParsed", "commitment": "confirmed",
                                                      "maxSupportedTransactionVersion": 1}])
        if tx is None:
            continue
        rows.append(decode_tx(s, tx))
        path.write_text(json.dumps(rows))
        print(len(rows), rows[-1]["t"], "+".join(rows[-1]["ix"]), rows[-1]["spent"], rows[-1]["depth"], flush=True)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["global", "sigs", "batches", "sample", "report"])
    ap.add_argument("--pages", type=int, default=1, help="signature pages of 1,000 (sigs)")
    ap.add_argument("--step", type=int, default=8, help="decode every K-th signature (sample)")
    a = ap.parse_args(argv)
    if a.cmd == "global":
        print(json.dumps(cmd_global(), indent=1))
    elif a.cmd == "sigs":
        sigs = cmd_sigs(a.pages)
        ok = [s for s in sigs if s.get("err") is None]
        print(len(sigs), "signatures,", len(ok), "succeeded;",
              datetime.fromtimestamp(sigs[-1]["blockTime"], tz=timezone.utc), "to",
              datetime.fromtimestamp(sigs[0]["blockTime"], tz=timezone.utc))
    elif a.cmd == "batches":
        if (OUT / "ba_sigs.json").exists():
            sigs = json.loads((OUT / "ba_sigs.json").read_text())
            times = [s["blockTime"] for s in sigs if s.get("err") is None]
        else:   # the slim copy kept in the repo (block times only; the Nov 8 read)
            times = json.loads((OUT / "ba_times.json").read_text())["times"]
        print(json.dumps(schedule(times), indent=1))
    elif a.cmd == "sample":
        cmd_sample(a.step)
    else:
        print(json.dumps(summarize(json.loads((OUT / "sample.json").read_text())), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
