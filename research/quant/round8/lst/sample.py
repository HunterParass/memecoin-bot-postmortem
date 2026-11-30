"""Live sample of LST discounts (PLAN.md sections 2 and 5): every few minutes, exact Jupiter quotes and exact values.

  python -I research/quant/round8/lst/sample.py --raw <scratch>/r8lst/live --hours 5 --every 300

Each sweep writes one JSON line to <raw>/live_<start>.jsonl (times in seconds since 1970, UTC):
  pools      each SPL stake pool's lamports, supply and fees (public RPC, one getMultipleAccounts call that also
             reads Marinade's state and Sanctum Infinity's pool state and INF's mint)
  msol_price Marinade's SOL per mSOL from its state (u64 / 2^32); inf_value Infinity's total SOL value / INF supply
  llama      DefiLlama's current USD prices of every LST and SOL (to measure its error against real quotes)
  q[name]    Jupiter quotes (ExactIn): buy10 / buy20 = SOL -> LST with 10 / 20 SOL; sell10 = the LST bought with 10 SOL
             -> SOL by the best route; inst10 = the same through instant-unstake venues only; j2x10 = JitoSOL worth
             ~10 SOL -> the LST. Each has in/out (base units), route labels, slot, t0/t1.
Nothing is signed or traded; no key is used.
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import (INF_PROGRAM, INSTANT_DEXES, JUP_QUOTE, LSTS, MARINADE_STATE, SOL, Client,  # noqa: E402
                    parse_stake_pool)

from solders.pubkey import Pubkey  # noqa: E402

INF_STATE = str(Pubkey.find_program_address([b"state"], Pubkey.from_string(INF_PROGRAM))[0])


class Sampler:
    def __init__(self, raw: Path):
        self.jup = Client(gap=1.15, timeout=20)
        self.other = Client(gap=1.1, timeout=30)
        self.msol_off: int | None = None
        stamp = time.strftime("%Y%m%d_%H%M", time.gmtime())
        self.path = raw / f"live_{stamp}.jsonl"

    def quote(self, a: str, b: str, amount: int, dexes: str | None = None) -> dict:
        params = {"inputMint": a, "outputMint": b, "amount": str(amount), "slippageBps": 50}
        if dexes:
            params["dexes"] = dexes
        for attempt in range(3):
            t0 = time.time()
            try:
                r = self.jup.get(JUP_QUOTE, params=params)
            except Exception as e:      # a dropped connection is a gap, not a crash
                err = str(e)[:80]
                continue
            if r.status_code == 429:
                time.sleep(3)
                err = 429
                continue
            if r.status_code != 200:
                return {"t0": t0, "err": r.status_code, "msg": r.text[:120]}
            q = r.json()
            return {"t0": t0, "t1": time.time(), "in": int(q["inAmount"]), "out": int(q["outAmount"]),
                    "slot": q.get("contextSlot"), "impact": q.get("priceImpactPct"),
                    "route": [p["swapInfo"].get("label") for p in q.get("routePlan", [])]}
        return {"t0": time.time(), "err": err}

    def values(self) -> dict:
        names = [n for n, v in LSTS.items() if v[1]]
        accs = [LSTS[n][1] for n in names] + [MARINADE_STATE, INF_STATE, LSTS["INF"][0]]
        r = self.other.rpc("getMultipleAccounts", [accs, {"encoding": "base64"}])
        vals = r["result"]["value"]
        out = {"slot": r["result"]["context"]["slot"], "pools": {}}
        for n, acc in zip(names, vals):
            if acc:
                out["pools"][n] = parse_stake_pool(base64.b64decode(acc["data"][0]))
        m = base64.b64decode(vals[len(names)]["data"][0])
        if self.msol_off is None:
            hits = [o for o in range(8, len(m) - 8) if 1.3 < struct.unpack_from("<Q", m, o)[0] / 2**32 < 1.6]
            assert len(hits) == 1, hits
            self.msol_off = hits[0]
        out["msol_price"] = struct.unpack_from("<Q", m, self.msol_off)[0] / 2**32
        st = base64.b64decode(vals[len(names) + 1]["data"][0])
        mint = base64.b64decode(vals[len(names) + 2]["data"][0])
        total_sol = struct.unpack_from("<Q", st, 0)[0]
        supply = struct.unpack_from("<Q", mint, 36)[0]
        out["inf_total_sol"], out["inf_supply"] = total_sol, supply
        out["inf_value"] = total_sol / supply if supply else None
        return out

    def llama(self) -> dict:
        coins = ",".join([f"solana:{v[0]}" for v in LSTS.values()] + ["coingecko:solana"])
        try:
            r = self.other.get(f"https://coins.llama.fi/prices/current/{coins}")
            return {k: {"price": v["price"], "ts": v["timestamp"]} for k, v in r.json()["coins"].items()}
        except Exception as e:
            return {"err": str(e)[:80]}

    def sweep(self) -> dict:
        rec = {"t": time.time()}
        try:
            rec.update(self.values())
        except Exception as e:
            rec["value_err"] = str(e)[:120]
        rec["llama"] = self.llama()
        rec["q"] = {}
        jito = LSTS["JitoSOL"][0]
        j_units = None
        for n, (mint, _, _) in LSTS.items():
            q = {"buy10": self.quote(SOL, mint, 10_000_000_000)}
            q["buy20"] = self.quote(SOL, mint, 20_000_000_000)
            if "out" in q["buy10"]:
                q["sell10"] = self.quote(mint, SOL, q["buy10"]["out"])
                q["inst10"] = self.quote(mint, SOL, q["buy10"]["out"], dexes=INSTANT_DEXES)
            if n == "JitoSOL":
                j_units = q["buy10"].get("out")
            elif j_units:
                q["j2x10"] = self.quote(jito, mint, j_units)
            rec["q"][n] = q
        rec["t_end"] = time.time()
        return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--hours", type=float, default=5.0)
    ap.add_argument("--every", type=float, default=300.0)
    a = ap.parse_args()
    raw = Path(a.raw)
    raw.mkdir(parents=True, exist_ok=True)
    s = Sampler(raw)
    until = time.time() + a.hours * 3600
    n = 0
    while time.time() < until:
        t = time.time()
        rec = s.sweep()
        with s.path.open("a") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        n += 1
        errs = sum("err" in x for q in rec["q"].values() for x in q.values())
        print(f"{time.strftime('%H:%M:%S', time.gmtime())} sweep {n}: {rec['t_end'] - rec['t']:.0f} s, "
              f"{errs} quote errors{', value error' if 'value_err' in rec else ''}", flush=True)
        nxt = t + a.every
        if nxt > until:
            break
        time.sleep(max(0.0, nxt - time.time()))
    print(f"wrote {s.path} ({n} sweeps)")


if __name__ == "__main__":
    main()
