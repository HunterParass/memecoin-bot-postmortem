"""BOOST on pump.fun coins quoted in USDC or PUMP: the mechanism, the pre-Oct 17 replay, what it would take (Oct 26)

THE QUESTION (the owner's, Oct 26): pump.fun's BOOST buyback also runs on coins whose curve is quoted in USDC or in
its PUMP token (research/LIVE_PATH_OCT26.md); the bot trades SOL-quoted coins only. Should it trade these too? More
buys a day is one of the few free levers (research/TAILS_OCT26.md). research/quote_coin_study.py (Oct 21, set H:
Oct 4-5 graduates, prices rebuilt from pump.fun's trades API) said "not enough reason". pump.fun's web API is now
blocked here (Cloudflare 403) and no earlier study's data is on disk, so everything is read from the chain, the npm
IDLs, Jupiter and GeckoTerminal. The write-up: research/QUOTE_COINS_BOOST_OCT26.md.

DATA AND METHOD (all public and read-only; the public RPC at <= 1.8 requests a second in all, QB_GAP per process)
  config     pump.fun's Global (curve seeds, the whitelisted quote), the QuoteControl PDA (each listed quote's seed),
             both FeeConfig accounts (curve and PumpSwap: SOL tiers, stable tiers, exotic flat fees), PumpSwap's
             GlobalConfig (the BOOST switch and authority), the USDC and PUMP mints (program, extensions). Decoded
             with the IDLs of @pump-fun/pump-sdk 4.3.1 (Oct 22; idl/pump, pump_amm, pump_fees), read as data.
  census     every completed curve quoted in USDC or PUMP (getProgramAccounts on the curve program: the quote mint at
             byte 83, complete at byte 48, every account size) with its Mayhem flag; for each plain one its coin (the
             mint of the curve's token account), canonical pool (index 0 under the coin's pool-authority PDA, quote
             seed = the quote mint) and boost vault (the quote-mint account of the PDA ["boost_vault", pool]); the
             vault's transactions: the first is the migration that funds it (the graduation time), the rest the
             agent's buys (as memebot/strategy/buyback_watch.agent_rhythm reads them).
  novault    the curves without a vault: when they last traded (all before BOOST, or long before October).
  migrations each census coin's migration transaction from Oct 1: the quote and tokens moved, the BOOST credited
             (InitBoostEvent), the pool's Mayhem flag.
  solsample  SOL-quoted controls: the main migration wallet (9C4nRv..., signs most migrations) paged back to Oct 3;
             54 of its successful transactions a day drawn at random (seed 26) and read the same way. The per-day cap
             counted nothing in the run (SOL is stored as the zero key; fixed since), so every day read 54: a random
             sample of the wallet's migrations either way.
  buyback    (mechanism, any date) the last agent buy on 8 USDC and 8 PUMP vaults since Oct 19: its signer, what it
             left in the vault.
  outcome    ONLY coins that graduated Oct 3 00:00 - Oct 17 00:00 UTC (CUTOFF: the code refuses later ones), plain
             (not Mayhem) and boosted: every USDC and PUMP one, and the SOL sample. The BOOST rule replayed on chain:
             - Progress: frac = ((virtual tokens - real tokens) / virtual tokens)^2 from each TradeEvent of the coin,
               the price as a share of the graduation price; the same formula for every quote (every curve completes
               at 279.9M virtual tokens whatever its quote seed); k = virtual quote x virtual tokens, the graduation
               price k / 279.9M^2 (it equals the pool's opening price to 0.03%: the migration fee).
             - Entry: the curve's successful transactions before the migration; the state at a moment is the last
               trade at or before it. First sight of 85% on a 5-s grid anchored at the graduation (one phase), found by
               walking back from the graduation and bisecting, so a dip under 85% and back inside a step is missed; a
               look 15 s later that buys at 85-97%, else a look every 60 s up to 120 min; the fill 7 s after the look
               (none if the curve completed first). The 60% trigger, 12-h age and 15%-below-high filters aren't applied
               (as set H of the Oct 21 study). The entry price is the curve's marginal price at the fill.
             - Exits from the agent's buys (BoostBuyAndBurnEvent: the pool's quote and base after the buy and its
               virtual quote; checked equal to the next pool trade's pre-trade reserves on a PUMP and a SOL pool). The
               300 s sale: the price after the agent's first buy at 294 s or later if by 306 s (the bot's agent-timed
               sale, Ideas #263), else its last buy before 306 s. The hybrid: the price after the agent's last buy at
               or before g+30 decides (under 1.1x the graduation price: sold there), else the 300 s sale. Taking the
               post-buy price is a small optimism for every quote alike (the lift holds ~3 s, research/margin_study.py).
             - Graduates only: a coin that reached 85% and never graduated can't be listed from here.
             - Costs: SideCosts.realistic at 0.07 SOL (the audited round trip, 3.01%), the PUMP pool's flat 0.30% fee in
               place of 1.25%, and 0.1 points for the two SOL <-> quote swaps of a USDC or PUMP buy (Jupiter's quotes
               show none). The quote's own move against SOL over the hold is noise, not priced (quotepx).
  quotepx    GeckoTerminal 5-minute candles, Oct 3-16: PUMP in SOL (Orca PUMP/SOL), SOL in USDC (Orca SOL/USDC).
  jupiter    Jupiter's keyless quotes (lite-api.jup.ag/swap/v1/quote), SOL -> X -> SOL at 0.05 and 0.1 SOL for USDC,
             PUMP, a live USDC and a live PUMP curve coin and pre-Oct 17 pool coins: routes and round trips (costs).
  report     the tables. Intervals are 90%, resampling whole days (jackpots cluster by day, TAILS_OCT26.md).

BLINDING: outcome and report refuse any coin graduated at or after 2026-10-17 00:00 UTC. The census, novault,
migrations and buyback steps read coins of any date for counts, times, amounts and signers only (mechanism): no price
of a coin graduated after the cutoff is computed or printed. Jupiter's quotes on two live curve coins are costs only.

RESULTS (Oct 26):
  Mechanism: USDC plain boosted graduations 2.5 a day Oct 1-16, 1.7 a day Oct 17-25 (68% of all USDC graduations
  are Mayhem); PUMP 13.8 and 13.0 a day; against ~250+ SOL ones a day (the wallet sample): +5-6%. BOOST is paid in the
  quote: 20.69% of the quote the migration moves (SOL 17.5845 of 84.990; USDC 2,516.20 of 12,161.43; PUMP a median
  393,599 of 1,931,371), the same agent HTVZ (16 of 16), 29 buys 12 s apart from 2-3 s to 340 s (USDC) / 348 s (PUMP)
  against 345 s on the SOL controls, before and after Oct 17. Curves: the same token side; seeds SOL 30, USDC 4,292
  (fixed), PUMP set by an admin (681,617 median in October, 770,047 today). Fees: curve 1.25% for all; PumpSwap 1.25 /
  1.20% for SOL and USDC (USDC tiers in USDC), a flat 0.30% for PUMP. No transfer fee on either quote (PUMP has an
  unset transfer hook). Jupiter: the quote legs cost nothing measurable; curve coins route SOL -> quote -> pump.fun.
  Outcome, graduates only, Oct 3-16 (300 s sale / hybrid, a buy, audited costs, [90%, days resampled]):
    SOL   257 graduates, 67 bought (26%): +11.3% [-1.8, +22.7] / +14.7% [+6.3, +23.2]; 6 jackpots (9%) make +9.1
          stakes, without them -2.8% / +2.8%
    PUMP  195 graduates, 40 bought (21%): -1.6% [-15.7, +15.1] / +2.4% [-5.6, +11.3]; 3 jackpots +3.4 stakes,
          without them -11.0% / -6.7%. PUMP minus SOL (days with both): -14.6 [-32.0, +7.7] / -13.0 [-24.1, +0.5]
    USDC  36 graduates (22 one-buy launches), 6 bought: +49% / +17% on six buys: too few to read
  Never-graduates at F's -84% a buy: PUMP loses at any share above 0% (sale) / 3% (hybrid); SOL's break-even is
  12-15% (F measured 15%). The replay's SOL level sits below F's own (+4.6% a buy with its never-graduates, so ~+20% on
  graduates): read the PUMP-SOL difference, not the levels.
  Call: NO (research/QUOTE_COINS_BOOST_OCT26.md).

  python research/quote_boost_study.py config
  python research/quote_boost_study.py census                 # resumable; --part/--parts with QB_GAP=0.56 x parts
  python research/quote_boost_study.py novault
  python research/quote_boost_study.py migrations --start 2026-10-01 --end 2026-10-27
  python research/quote_boost_study.py solsample --start 2026-10-03 --end 2026-10-17
  python research/quote_boost_study.py buyback --since 2026-10-19 --per-quote 8
  python research/quote_boost_study.py outcome --all-exits    # resumable; --quote, --part/--parts
  python research/quote_boost_study.py quotepx
  python research/quote_boost_study.py jupiter --coin "label=MINT" ...
  python research/quote_boost_study.py report
"""

from __future__ import annotations

import argparse
import base64
import bisect
import io
import json
import os
import random
import statistics as st
import struct
import sys
import tarfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
from solders.pubkey import Pubkey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
from margin_study import Rpc, event_payloads  # noqa: E402

from memebot.constants import (  # noqa: E402
    PUMP_AMM_PROGRAM,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
    USDC_MINT,
)
from memebot.data.solana_rpc import derive_ata, derive_pda  # noqa: E402

D = ROOT / "data" / "quote_boost"
IDL_DIR = D / "idl"
SDK_URL = "https://registry.npmjs.org/@pump-fun/pump-sdk/-/pump-sdk-4.3.1.tgz"
PUMP_MINT = "pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn"
PFEE = "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ"
MIGRATION_WALLET = "9C4nRvhhVquCKATjDCx5FKvNS9PNgNqgyWy9AcoDjYv5"
QUOTES = {"USDC": USDC_MINT, "PUMP": PUMP_MINT}
QUOTE_PROGRAM = {USDC_MINT: TOKEN_PROGRAM, PUMP_MINT: TOKEN_2022_PROGRAM, SOL_MINT: TOKEN_PROGRAM}
NAME = {USDC_MINT: "USDC", PUMP_MINT: "PUMP", SOL_MINT: "SOL", "11111111111111111111111111111111": "SOL"}
CUTOFF = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()   # BLINDING: no outcome at or after this
GAP_S = float(os.environ.get("QB_GAP", "0.56"))   # <= 1.8 requests a second on the public RPC (with N processes
                                                  # at once, QB_GAP = 0.56 x N)
VT_END = 279_900_000_000_000    # every curve's virtual tokens at completion (raw, 6 decimals)
LEVEL, MAX_LEVEL = 0.85, 0.97   # the rule's buy band (share of the graduation price)
GRID_S, LOOK_S, FILL_S, EVERY_S, WAIT_S = 5.0, 15.0, 7.0, 60.0, 120 * 60.0
SALE_FROM_S, SALE_BY_S, HYB_S, HYB_X = 294.0, 306.0, 30.0, 1.1
JACKPOT = 100.0                 # +100% a buy or more (TAILS_OCT26.md)
NEVER_PCT = -84.0               # a never-graduate buy on F, SOL coins (TAILS_OCT26.md: 15% of buys at -84%)
SIZE_SOL = 0.07                 # the audited costs' size
SWAP_FLOOR_PTS = 0.1            # the least charged for the SOL -> quote -> SOL swaps of a non-SOL buy (points)


def day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def ts_of(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


# ------------------------------------------------------------------------------------------- IDL (Borsh, Anchor 0.30)

class Idl:
    """Accounts and events decoded from an Anchor 0.30 IDL by their 8-byte discriminators."""

    def __init__(self, name: str) -> None:
        self.idl = json.loads((IDL_DIR / name).read_text())
        self.types = {t["name"]: t for t in self.idl["types"]}
        self.accounts = {bytes(a["discriminator"]): a["name"] for a in self.idl.get("accounts", [])}
        self.events = {bytes(e["discriminator"]): e["name"] for e in self.idl.get("events", [])}

    def read(self, ty, raw: bytes, off: int):
        if isinstance(ty, str):
            if ty in ("u8", "bool"):
                return (bool(raw[off]) if ty == "bool" else raw[off]), off + 1
            fmt = {"u16": "<H", "u32": "<I", "u64": "<Q", "i64": "<q", "i32": "<i", "i16": "<h", "i8": "<b"}.get(ty)
            if fmt:
                return struct.unpack_from(fmt, raw, off)[0], off + struct.calcsize(fmt)
            if ty in ("u128", "i128"):
                return int.from_bytes(raw[off:off + 16], "little", signed=ty == "i128"), off + 16
            if ty == "pubkey":
                if len(raw) < off + 32:
                    raise ValueError("short")      # a field the event doesn't carry
                return str(Pubkey.from_bytes(raw[off:off + 32])), off + 32
            if ty in ("string", "bytes"):
                n = struct.unpack_from("<I", raw, off)[0]
                return raw[off + 4:off + 4 + n].decode("utf8", "replace"), off + 4 + n
            raise ValueError(ty)
        if "array" in ty:
            out = []
            for _ in range(ty["array"][1]):
                v, off = self.read(ty["array"][0], raw, off)
                out.append(v)
            return out, off
        if "vec" in ty:
            n, off, out = struct.unpack_from("<I", raw, off)[0], off + 4, []
            for _ in range(n):
                v, off = self.read(ty["vec"], raw, off)
                out.append(v)
            return out, off
        if "option" in ty:
            return (None, off + 1) if raw[off] == 0 else self.read(ty["option"], raw, off + 1)
        if "defined" in ty:
            return self.struct(ty["defined"]["name"] if isinstance(ty["defined"], dict) else ty["defined"], raw, off)
        raise ValueError(ty)

    def struct(self, name: str, raw: bytes, off: int):
        t = self.types[name]["type"]
        if t["kind"] == "enum":
            v = t["variants"][raw[off]]
            return v["name"], off + 1
        d = {}
        for f in t.get("fields", []):
            try:
                d[f["name"]], off = self.read(f["type"], raw, off)
            except (struct.error, IndexError, ValueError):
                d[f["name"]] = None      # a field the account or event doesn't carry (older, shorter layouts)
                off = len(raw) + 1
        return d, off

    def account(self, raw: bytes) -> tuple[str | None, dict | None]:
        name = self.accounts.get(raw[:8])
        return (name, self.struct(name, raw, 8)[0]) if name else (None, None)

    def event(self, raw: bytes) -> tuple[str | None, dict | None]:
        name = self.events.get(raw[:8])
        return (name, self.struct(name, raw, 8)[0]) if name else (None, None)


def fetch_idls() -> None:
    """The three IDLs from the npm tarball (read as data: nothing in it is run)."""
    if all((IDL_DIR / f).exists() for f in ("pump.json", "pump_amm.json", "pump_fees.json")):
        return
    IDL_DIR.mkdir(parents=True, exist_ok=True)
    raw = httpx.get(SDK_URL, timeout=60).content
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        for f in ("pump.json", "pump_amm.json", "pump_fees.json"):
            (IDL_DIR / f).write_bytes(tf.extractfile(f"package/src/idl/{f}").read())


_IDLS: list[Idl] = []


def idls() -> list[Idl]:
    if not _IDLS:
        fetch_idls()
        _IDLS.extend(Idl(n) for n in ("pump.json", "pump_amm.json", "pump_fees.json"))
    return _IDLS


def events_of(tx: dict) -> list[tuple[str, dict]]:
    """Every pump / pump_amm event in a transaction, once each (an event is in the logs and in a CPI)."""
    out, seen = [], set()
    for raw in event_payloads(tx):
        if raw in seen:
            continue
        seen.add(raw)
        for idl in idls()[:2]:
            name, d = idl.event(raw)
            if name:
                out.append((name, d))
                break
    return out


# ------------------------------------------------------------------------------------------------------ the RPC

class Chain:
    """The public RPC, one call every GAP_S, with a disk cache of transactions."""

    def __init__(self, gap: float = GAP_S) -> None:
        self.rpc = Rpc(gap=gap)
        self.cache_dir = D / "tx"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def call(self, method: str, params: list):
        return self.rpc.call(method, params)

    def tx(self, sig: str) -> dict | None:
        f = self.cache_dir / f"{sig}.json"
        if f.exists():
            return json.loads(f.read_text())
        tx = self.call("getTransaction", [sig, {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                                "commitment": "confirmed"}])
        if tx is not None:
            keep = {"slot": tx.get("slot"), "blockTime": tx.get("blockTime"),
                    "meta": {k: (tx.get("meta") or {}).get(k) for k in ("err", "logMessages", "innerInstructions",
                                                                         "preTokenBalances", "postTokenBalances",
                                                                         "loadedAddresses", "fee")},
                    "transaction": tx.get("transaction")}
            f.write_text(json.dumps(keep))
            return keep
        return None

    def sigs(self, address: str, limit: int = 1000, before: str | None = None, until: str | None = None) -> list:
        opts: dict = {"limit": limit}
        if before:
            opts["before"] = before
        if until:
            opts["until"] = until
        return self.call("getSignaturesForAddress", [address, opts]) or []


def boost_vault(pool: str, quote: str) -> str:
    """The pool's boost vault: the quote-mint account of the PDA ["boost_vault", pool] (pump_amm IDL, init_boost)."""
    return derive_ata(derive_pda([b"boost_vault", pool], PUMP_AMM_PROGRAM), quote, QUOTE_PROGRAM[quote])


def jl_load(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def jl_add(path: Path, row: dict) -> None:
    with path.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


# ------------------------------------------------------------------------------------------------------ config

def cmd_config(_args) -> None:
    pump, amm, fees = idls()
    addrs = {"global": (derive_pda([b"global"], PUMP_PROGRAM), pump),
             "quote_control": (derive_pda([b"quote-control"], PUMP_PROGRAM), pump),
             "fee_config_curve": (derive_pda([b"fee_config", PUMP_PROGRAM], PFEE), fees),
             "fee_config_amm": (derive_pda([b"fee_config", PUMP_AMM_PROGRAM], PFEE), fees),
             "amm_global_config": (derive_pda([b"global_config"], PUMP_AMM_PROGRAM), amm)}
    ch = Chain()
    res = ch.call("getMultipleAccounts", [[a for a, _ in addrs.values()], {"encoding": "base64"}])
    out: dict = {"read_at": utc(time.time())}
    for (k, (a, idl)), acc in zip(addrs.items(), res["value"]):
        name, d = idl.account(base64.b64decode(acc["data"][0]))
        out[k] = {"address": a, "type": name, **(d or {})}
    mints = ch.call("getMultipleAccounts", [[USDC_MINT, PUMP_MINT], {"encoding": "jsonParsed"}])["value"]
    for q, acc in zip((USDC_MINT, PUMP_MINT), mints):
        info = acc["data"]["parsed"]["info"]
        out[f"mint_{NAME[q]}"] = {"program": acc["owner"], "decimals": info["decimals"],
                                  "extensions": [e["extension"] for e in info.get("extensions") or []],
                                  "transfer_fee": next((e for e in info.get("extensions") or []
                                                        if e["extension"] == "transferFeeConfig"), None),
                                  "transfer_hook": next((e["state"] for e in info.get("extensions") or []
                                                         if e["extension"] == "transferHook"), None)}
    (D / "config.json").write_text(json.dumps(out, indent=1))
    g, qc = out["global"], out["quote_control"]
    print(f"read {out['read_at']} UTC")
    print(f"Global: SOL seed {g['initial_virtual_sol_reserves'] / 1e9:g} SOL; whitelisted "
          f"{g['whitelisted_quote_mints']} seeded {g['initial_virtual_quote_reserves'] / 1e6:,.0f} (USDC units); "
          f"tokens {g['initial_virtual_token_reserves']} virtual / {g['initial_real_token_reserves']} real; "
          f"migration fee {g['pool_migration_fee'] / 1e9:g} SOL; max curve depth {g['max_curve_depth']}")
    pq = next((m for m in qc["mints"] if m["mint"] == PUMP_MINT), None)
    print(f"QuoteControl: {len(qc['mints'])} mints; PUMP seed {pq['initial_virtual_quote_reserves'] / 1e6:,.0f} PUMP")
    def tiers(xs: list[dict]) -> list:
        return [(t["market_cap_lamports_threshold"], tuple(t["fees"].values())) for t in xs[:3]]
    for k in ("fee_config_curve", "fee_config_amm"):
        f = out[k]
        print(f"{k} (lp, protocol, creator bps): SOL tiers {tiers(f['fee_tiers'])}...; stable "
              f"{tiers(f['stable_fee_tiers'])}...; exotic {tuple(f['exotic_flat_fees'].values())}; flat "
              f"{tuple(f['flat_fees'].values())}")
    a = out["amm_global_config"]
    print(f"PumpSwap: boost_enabled {a['boost_enabled']}, authority {a['boost_authority']}, buyback "
          f"{a['buyback_basis_points']} bps")
    for q in ("USDC", "PUMP"):
        m = out[f"mint_{q}"]
        print(f"mint {q}: {m['program'][:8]}, extensions {m['extensions']}, transfer fee {m['transfer_fee']}, "
              f"hook {m['transfer_hook']}")


# ------------------------------------------------------------------------------------------------------ census

def migration_of(ch: Chain, sigs: list[dict], curve: str | None = None, max_tx: int = 6) -> dict | None:
    """The migration among these signatures (newest first): its CompletePumpAmmMigrationEvent (for `curve` if given),
    the pool it created and the BOOST it credited."""
    n = 0
    for s in sigs:
        if s.get("err") is not None:
            continue
        tx = ch.tx(s["signature"])
        n += 1
        if tx is None:
            continue
        evs = events_of(tx)
        mig = next((d for name, d in evs if name == "CompletePumpAmmMigrationEvent"
                    and (curve is None or d["bonding_curve"] == curve)), None)
        if mig:
            boost = next((d for name, d in evs if name == "InitBoostEvent" and d["pool"] == mig["pool"]), None)
            pool = next((d for name, d in evs if name == "CreatePoolEvent" and d["pool"] == mig["pool"]), None)
            quote = mig.get("quote_mint") or SOL_MINT
            return {"sig": s["signature"], "slot": tx["slot"], "g": float(tx["blockTime"]), "mint": mig["mint"],
                    "curve": mig["bonding_curve"], "pool": mig["pool"],
                    "quote": SOL_MINT if NAME.get(quote) == "SOL" else quote,   # SOL is stored as the zero key
                    "quote_in": mig["sol_amount"], "tokens_in": mig["mint_amount"],
                    "mig_fee": mig["pool_migration_fee"],
                    "boost": boost["virtual_quote_reserves"] if boost else None,
                    "boost_real_after": boost["real_quote_reserves_after"] if boost else None,
                    "mayhem_pool": pool.get("is_mayhem_mode") if pool else None,
                    "quote_decimals": pool.get("quote_mint_decimals") if pool else None}
        if n >= max_tx:
            break
    return None


def cmd_census(args) -> None:
    ch = Chain(GAP_S * args.parts)
    out = D / "census.jsonl"
    done = {r["curve"] for r in jl_load(out)}
    curves = []
    for q in QUOTES.values():
        res = ch.call("getProgramAccounts", [PUMP_PROGRAM, {"encoding": "base64",
                                                            "dataSlice": {"offset": 0, "length": 83},
                                                            "filters": [{"memcmp": {"offset": 83, "bytes": q}},
                                                                        {"memcmp": {"offset": 48, "bytes": "2"}}]}])
        for a in res:
            raw = base64.b64decode(a["account"]["data"][0])
            curves.append({"curve": a["pubkey"], "quote": q, "mayhem": raw[81] == 1, "cashback": raw[82] == 1,
                           "reserves_zero": struct.unpack_from("<5Q", raw, 8)[:4] == (0, 0, 0, 0)})
    (D / "complete_curves.json").write_text(json.dumps(curves))
    c = Counter((NAME[x["quote"]], "Mayhem" if x["mayhem"] else "plain") for x in curves)
    print("complete curves:", dict(c))
    todo = [x for i, x in enumerate(curves) if not x["mayhem"] and x["curve"] not in done
            and i % args.parts == args.part]
    if args.mayhem_sample:
        rnd = random.Random(26)
        may = [x for x in curves if x["mayhem"] and x["curve"] not in done]
        todo += rnd.sample(may, min(args.mayhem_sample, len(may)))
    print(f"{len(todo)} to read")
    for i, x in enumerate(todo):
        row = {**x, **census_one(ch, x)}
        jl_add(out, row)
        if i % 50 == 0:
            print(f"  {i}/{len(todo)} {NAME[x['quote']]} {utc(row['g']) if row.get('g') else row.get('state')}",
                  flush=True)


def canonical_pool(mint: str, quote: str) -> str:
    """pump.fun's migration pool for a coin quoted in `quote`: index 0 under the coin's pool-authority PDA."""
    auth = derive_pda([b"pool-authority", mint], PUMP_PROGRAM)
    return derive_pda([b"pool", (0).to_bytes(2, "little"), auth, mint, quote], PUMP_AMM_PROGRAM)


def census_one(ch: Chain, x: dict) -> dict:
    """A completed curve's coin (its token account's mint: the curve PDA keeps it after the migration), its canonical
    pool and boost vault, and the vault's transactions: the first is the migration that funded it (the graduation
    time), the rest the agent's buys. Two or three calls; no prices."""
    mint = None
    for prog in (TOKEN_2022_PROGRAM, TOKEN_PROGRAM):
        res = ch.call("getTokenAccountsByOwner", [x["curve"], {"programId": prog}, {"encoding": "jsonParsed"}])
        mints = [a["account"]["data"]["parsed"]["info"]["mint"] for a in (res or {}).get("value") or []]
        mint = next((m for m in mints if m != x["quote"]), None)
        if mint:
            break
    if mint is None:
        return {"state": "no token account"}
    pool = canonical_pool(mint, x["quote"])
    later, first = agent_buys(ch, pool, x["quote"])
    if first is None:
        return {"state": "no boost vault", "mint": mint, "pool": pool}
    g = float(first["blockTime"])
    buys = rhythm([s["blockTime"] - g for s in later])
    gaps = [b - a for a, b in zip(buys, buys[1:])]
    return {"state": "vault", "mint": mint, "pool": pool, "g": g, "sig": first["signature"], "slot": first["slot"],
            "vault_txs": len(later) + 1, "buys": len(buys), "first_s": buys[0] if buys else None,
            "last_s": buys[-1] if buys else None, "gap_s": st.median(gaps) if gaps else None}


def cmd_novault(args) -> None:
    """Curves the census found no boost vault for: when did they graduate? The newest transaction on the curve bounds
    it from above; one after --since gets its migration looked up (an unboosted graduation of our period?)."""
    ch = Chain()
    out = D / "novault.jsonl"
    done = {r["curve"] for r in jl_load(out)}
    since = ts_of(args.since)
    for r in jl_load(D / "census.jsonl"):
        if r["state"] != "no boost vault" or r["curve"] in done:
            continue
        sigs = ch.sigs(r["curve"], 10)
        row = {"curve": r["curve"], "quote": r["quote"], "newest": float(sigs[0]["blockTime"]) if sigs else None}
        if row["newest"] and row["newest"] >= since:
            row.update(migration_of(ch, sigs, r["curve"], 6) or {"state": "migration not in the last 10"})
        jl_add(out, row)
    rows = jl_load(out)
    print(f"{len(rows)} curves; newest transaction by month:",
          dict(Counter(datetime.fromtimestamp(x["newest"], timezone.utc).strftime("%Y-%m") for x in rows
                       if x["newest"])),
          "; graduated since", args.since, ":", [(day(x["g"]), x.get("boost")) for x in rows if x.get("g")])


def cmd_migrations(args) -> None:
    """The migration transaction of each census coin in a window (graduation details and the BOOST credited)."""
    ch = Chain()
    out = D / "migrations.jsonl"
    done = {r["curve"] for r in jl_load(out)}
    start, end = ts_of(args.start), ts_of(args.end)
    todo = [r for r in jl_load(D / "census.jsonl") if r.get("g") and start <= r["g"] < end and r["curve"] not in done]
    print(f"{len(todo)} migrations to read", flush=True)
    for r in todo:
        mig = migration_of(ch, [{"signature": r["sig"], "err": None}], r["curve"], 1)
        jl_add(out, {"curve": r["curve"], **(mig or {"state": "migration event not found"})})


def cmd_solsample(args) -> None:
    """SOL-quoted migrations as controls: the migration wallet's history back to --start, --per-day picked evenly."""
    ch = Chain()
    out = D / "solsample.jsonl"
    have = jl_load(out)
    done = {r["sig"] for r in have}
    pages = D / "migration_sigs.json"
    allsigs = json.loads(pages.read_text()) if pages.exists() else []
    start, end = ts_of(args.start), ts_of(args.end)
    before = allsigs[-1]["signature"] if allsigs else None
    while not allsigs or (allsigs[-1].get("blockTime") or 0) > start:
        page = ch.sigs(MIGRATION_WALLET, 1000, before=before)
        if not page:
            break
        allsigs += [{k: s.get(k) for k in ("signature", "slot", "blockTime", "err")} for s in page]
        before = page[-1]["signature"]
        pages.write_text(json.dumps(allsigs))
        print(f"  paged to {utc(allsigs[-1]['blockTime'])} ({len(allsigs)} signatures)", flush=True)
    by_day = defaultdict(list)
    for s in allsigs:
        if s.get("err") is None and s.get("blockTime") and start <= s["blockTime"] < end:
            by_day[day(s["blockTime"])].append(s)
    rnd = random.Random(26)
    for d in sorted(by_day):
        xs = by_day[d]
        n_have = sum(1 for r in have if r.get("day") == d and NAME.get(r.get("quote")) == "SOL"
                     and not r.get("mayhem_pool") and r.get("boost"))
        picks = rnd.sample(xs, min(len(xs), args.per_day * 3))
        got = n_have
        for s in picks:
            if got >= args.per_day:
                break
            if s["signature"] in done:
                continue
            mig = migration_of(ch, [s], None, 1)
            row = {"sig": s["signature"], "day": d, "wallet_sigs_that_day": len(xs)}
            if mig:
                row.update(mig)
                got += NAME.get(mig["quote"]) == "SOL" and not mig["mayhem_pool"] and bool(mig["boost"])
            jl_add(out, row)
        print(f"  {d}: {len(xs)} wallet transactions, {got} SOL controls", flush=True)


# ------------------------------------------------------------------------------------------------------ buyback

def agent_buys(ch: Chain, pool: str, quote: str) -> tuple[list[dict], dict | None]:
    """The boost vault's successful transactions after the migration, oldest first (slot, time, signature), and the
    migration's own entry. The vault's history is short (~30-60 transactions), one call."""
    v = boost_vault(pool, quote)
    sigs = [s for s in ch.sigs(v, 200) if s.get("err") is None and s.get("blockTime")]
    sigs.sort(key=lambda s: (s["slot"], s["blockTime"]))
    return (sigs[1:], sigs[0]) if sigs else ([], None)


def rhythm(times: list[float]) -> list[float]:
    """The agent's buys, as memebot/strategy/buyback_watch.agent_rhythm reads them: back from the last transaction
    while each gap is 8-60 s; a transaction under 8 s from the next is skipped (migration retries)."""
    if not times:
        return []
    chain = [times[-1]]
    for t in reversed(times[:-1]):
        gap = chain[-1] - t
        if gap > 60:
            break
        if gap >= 8:
            chain.append(t)
    return chain[::-1]


def coins() -> list[dict]:
    """Every graduation read: the census (USDC, PUMP) with its migration's details merged in, and the SOL sample."""
    mig = {r["curve"]: r for r in jl_load(D / "migrations.jsonl") if r.get("g")}
    out = []
    for r in jl_load(D / "census.jsonl"):
        if r.get("g"):
            m = mig.get(r["curve"], {})
            out.append({**r, **{k: v for k, v in m.items() if k not in ("g", "sig", "slot")}, "has_mig": bool(m)})
    for r in jl_load(D / "solsample.jsonl"):
        if r.get("g") and NAME.get(r.get("quote")) == "SOL":
            out.append({**r, "quote": SOL_MINT, "has_mig": True})
    return out


def cmd_buyback(args) -> None:
    """Mechanism only (any date): who signs the last buy on a sample of USDC and PUMP vaults, and what it leaves."""
    ch = Chain()
    out = D / "buyback.jsonl"
    done = {r["pool"] for r in jl_load(out)}
    since = ts_of(args.since)
    rnd = random.Random(26)
    by_q = defaultdict(list)
    for r in coins():
        if r["g"] >= since and r.get("buys", 0) >= 3 and r["pool"] not in done and NAME[r["quote"]] != "SOL":
            by_q[NAME[r["quote"]]].append(r)
    for q, xs in by_q.items():
        for r in rnd.sample(xs, min(len(xs), args.per_quote)):
            later, _ = agent_buys(ch, r["pool"], r["quote"])
            buys = rhythm([s["blockTime"] - r["g"] for s in later])
            last = next(s for s in later if s["blockTime"] - r["g"] == buys[-1])
            tx = ch.tx(last["signature"])
            ev = next((d for n, d in events_of(tx) if n == "BoostBuyAndBurnEvent"), None) if tx else None
            jl_add(out, {"pool": r["pool"], "quote": r["quote"], "g": r["g"],
                         "signer": tx["transaction"]["message"]["accountKeys"][0] if tx else None,
                         "left_after_last": ev["boost_vault_remaining"] if ev else None,
                         "authority": ev["authority"] if ev else None})
    rows = jl_load(out)
    print("signers:", dict(Counter((NAME[r["quote"]], (r["signer"] or "?")[:6]) for r in rows)),
          "left after the last buy:", dict(Counter((NAME[r["quote"]], r["left_after_last"]) for r in rows)))


def print_buyback(rows: list[dict]) -> None:
    by = defaultdict(list)
    for r in rows:
        by[(NAME[r["quote"]], "Mayhem" if r.get("mayhem_pool") else "plain")].append(r)
    for k, xs in sorted(by.items()):
        b = [x for x in xs if x.get("buys", 0) >= 3]
        line = f"  {k[0]:>4} {k[1]:>6}: {len(xs)} pools, {len(b)} with the agent's rhythm"
        if b:
            q = lambda key: st.median([x[key] for x in b if x.get(key) is not None])  # noqa: E731
            line += (f"; buys median {q('buys'):g} (min {min(x['buys'] for x in b)}, max {max(x['buys'] for x in b)}),"
                     f" first {q('first_s'):g} s, last {q('last_s'):g} s (range {min(x['last_s'] for x in b):g}-"
                     f"{max(x['last_s'] for x in b):g}), gap {q('gap_s'):g} s")
            ratio = [x["boost"] / x["quote_in"] for x in b if x.get("boost") and x.get("quote_in")]
            if ratio:
                line += f"; BOOST / quote moved {st.median(ratio):.4f}"
        print(line)


# ------------------------------------------------------------------------------------------------------ outcome

class Curve:
    """A coin's curve before its migration: progress at any moment from its own trades (fetched as needed)."""

    def __init__(self, ch: Chain, coin: dict) -> None:
        self.ch, self.coin = ch, coin
        self.sigs: list[dict] = []        # successful, oldest first
        self.times: list[float] = []
        self.reached_start = False
        self.k = None
        self._page(coin["sig"])

    def _page(self, before: str) -> None:
        page = self.ch.sigs(self.coin["curve"], 1000, before=before)
        new = [s for s in page if s.get("err") is None and s.get("blockTime")]
        new.sort(key=lambda s: (s["slot"], s["blockTime"]))
        self.sigs = new + self.sigs
        self.times = [float(s["blockTime"]) for s in self.sigs]
        self.reached_start = len(page) < 1000

    def frac_at(self, t: float) -> float | None:
        """The progress after the last trade at or before t (None: before the coin's first trade)."""
        while self.times and t < self.times[0] and not self.reached_start:
            self._page(self.sigs[0]["signature"])
        i = bisect.bisect_right(self.times, t) - 1
        while i >= 0:
            tx = self.ch.tx(self.sigs[i]["signature"])
            ev = None
            for name, d in events_of(tx) if tx else []:
                if name == "TradeEvent" and d["mint"] == self.coin["mint"]:
                    ev = d
            if ev is not None and ev["virtual_token_reserves"]:
                vt, rt = ev["virtual_token_reserves"], ev["real_token_reserves"]
                if rt > 0:
                    vq = ev.get("virtual_quote_reserves") or ev["virtual_sol_reserves"]
                    self.k = self.k or vq * vt
                return ((vt - rt) / vt) ** 2
            i -= 1                            # not a trade of this coin (a create, a failed leg, another program)
        return None


def entry_of(cv: Curve, g: float) -> dict:
    """The rule's entry on a graduate (see METHOD): {'bought': bool, 'why', 'look', 'fill', 'frac_fill'}."""
    f_g = cv.frac_at(g - 1)
    if f_g is None:
        return {"bought": False, "why": "no trade before the last second"}
    # walk back from the graduation until under 85%
    steps = [GRID_S * 2 ** i for i in range(12)]           # 5 s .. ~2.8 h
    hi_t, lo_t = g, None
    for s in steps:
        t = g - s
        f = cv.frac_at(t)
        if f is None or f < LEVEL:
            lo_t = t
            break
        hi_t = t
    if lo_t is None:
        return {"bought": False, "why": "at 85%+ for over 2.8 h"}
    # bisect for the first 5-s grid time at 85%+ between lo_t (under) and hi_t (at or over, or g)
    lo, hi = lo_t, hi_t
    while hi - lo > GRID_S:
        mid = lo + GRID_S * max(1, round((hi - lo) / 2 / GRID_S))
        if mid >= hi:
            break
        f = cv.frac_at(mid)
        if f is not None and f >= LEVEL:
            hi = mid
        else:
            lo = mid
    sight = hi
    if sight >= g:
        return {"bought": False, "why": "graduated before a scan saw 85%"}
    look = sight + LOOK_S
    while look < g and look < sight + WAIT_S:
        f = cv.frac_at(look)
        if f is not None and LEVEL <= f <= MAX_LEVEL:
            fill = look + FILL_S
            if fill >= g:
                return {"bought": False, "why": "the curve completed before the fill", "sight": sight, "look": look}
            ff = cv.frac_at(fill)
            return {"bought": True, "sight": sight, "look": look, "fill": fill, "frac_fill": ff,
                    "frac_look": f, "why": ""}
        look += EVERY_S
    return {"bought": False, "why": "graduated during the wait" if look >= g else "wait ran out", "sight": sight}


def exits_of(ch: Chain, coin: dict) -> dict | None:
    """The pool's price (in the quote, per token, raw units) after the agent's buys near g+30 and g+294..306, and the
    graduation price; None without the agent."""
    later, first = agent_buys(ch, coin["pool"], coin["quote"])
    if not later:
        return None
    g = coin["g"]
    rel = [(s["blockTime"] - g, s) for s in later]
    hyb = [x for x in rel if x[0] <= HYB_S]
    sale = [x for x in rel if x[0] >= SALE_FROM_S]
    sale = sale[0] if sale and sale[0][0] <= SALE_BY_S else ([x for x in rel if x[0] < SALE_BY_S] or [None])[-1]

    def price(x):
        if x is None:
            return None, None
        tx = ch.tx(x[1]["signature"])
        ev = next((d for n, d in events_of(tx) if n == "BoostBuyAndBurnEvent"), None) if tx else None
        if ev is None or not ev["base_reserves_after"]:
            return None, x[0]
        return (ev["real_quote_reserves_after"] + ev["virtual_quote_reserves"]) / ev["base_reserves_after"], x[0]

    p_h, t_h = price(hyb[-1] if hyb else None)
    p_s, t_s = price(sale)
    buys = rhythm([s["blockTime"] - g for s in later])
    gaps = [b - a for a, b in zip(buys, buys[1:])]
    return {"p_open": coin["quote_in"] / coin["tokens_in"], "p_hyb": p_h, "t_hyb": t_h, "p_sale": p_s,
            "t_sale": t_s, "agent_txs": len(later), "buys": len(buys), "first_s": buys[0] if buys else None,
            "last_s": buys[-1] if buys else None, "gap_s": st.median(gaps) if gaps else None}


def cmd_outcome(args) -> None:
    ch = Chain()
    out = D / "outcome.jsonl"
    rows = jl_load(out)
    done = {r["mint"] for r in rows}
    # the split into parts is made over what was left after the first --done-prefix rows (so a part that stopped can
    # be restarted on exactly its own coins while the others run)
    done_split = {r["mint"] for r in rows[:args.done_prefix]} if args.done_prefix is not None else done
    start, end = ts_of(args.start), min(ts_of(args.end), CUTOFF)
    todo = []
    for r in coins():
        if not r.get("pool") or r["mint"] in done_split or not r.get("has_mig"):
            continue
        if r.get("mayhem_pool") or r.get("mayhem") or not r.get("boost"):
            continue
        if not (start <= r["g"] < end):
            continue
        if r["g"] >= CUTOFF:
            raise SystemExit("BLINDING: a coin graduated at or after the cutoff")
        if args.quote != "all" and NAME[r["quote"]] != args.quote:
            continue
        todo.append(r)
    todo.sort(key=lambda r: r["g"])
    todo = [c for i, c in enumerate(todo) if i % args.parts == args.part and c["mint"] not in done]
    print(f"{len(todo)} coins: {Counter(NAME[r['quote']] for r in todo)}", flush=True)
    for i, c in enumerate(todo):
        t0 = time.time()
        try:
            cv = Curve(ch, c)
            e = entry_of(cv, c["g"])
            row = {"mint": c["mint"], "quote": c["quote"], "g": c["g"], "day": day(c["g"]), **e, "k": cv.k}
            if e["bought"] or args.all_exits:
                x = exits_of(ch, c)
                row.update(x or {"no_agent": True})
        except RuntimeError as exc:          # the public RPC gave up: left for the next run
            print(f"  {i + 1}/{len(todo)} skipped: {exc}", flush=True)
            continue
        jl_add(out, row)
        print(f"  {i + 1}/{len(todo)} {NAME[c['quote']]:>4} {day(c['g'])} {'bought' if e['bought'] else e['why']}"
              f" ({ch.rpc.calls} calls, {time.time() - t0:.0f} s)", flush=True)


# ------------------------------------------------------------------------------------------------------ quote prices

GT = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{}/ohlcv/minute"
QUOTE_POOLS = {"PUMP": "BofA2ViUSudPBTUms2KRuG6AHNeMawjNfwqTJDgx5BKW",    # Orca PUMP/SOL: PUMP in SOL
               "USDC": "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"}    # Orca SOL/USDC: SOL in USDC


def cmd_quotepx(args) -> None:
    """Each quote's price in SOL, 5-minute candles from GeckoTerminal over [--start, --end): daily medians and the
    spread of 5-minute moves (what a hold of ~5-10 minutes in the quote adds)."""
    h = httpx.Client(timeout=30)
    out = {}
    start, end = ts_of(args.start), min(ts_of(args.end), CUTOFF)
    for q, pool in QUOTE_POOLS.items():
        rows, before = {}, int(end)
        while before > start:
            r = h.get(GT.format(pool), params={"aggregate": 5, "limit": 1000, "before_timestamp": before,
                                               "currency": "token"})
            time.sleep(2.5)
            xs = (r.json().get("data") or {}).get("attributes", {}).get("ohlcv_list") or []
            if not xs:
                break
            rows.update({int(x[0]): float(x[4]) for x in xs})
            before = min(int(x[0]) for x in xs)
        closes = sorted((t, (c if q == "PUMP" else 1 / c)) for t, c in rows.items() if start <= t < end)
        out[q] = closes
        rets = [b / a - 1 for (ta, a), (tb, b) in zip(closes, closes[1:]) if tb - ta == 300]
        by_day = defaultdict(list)
        for t, c in closes:
            by_day[day(t)].append(c)
        print(f"  {q} in SOL: {len(closes)} candles; daily medians "
              f"{ {d[5:]: round(st.median(v), 8) for d, v in sorted(by_day.items())} }; 5-min moves sd "
              f"{st.pstdev(rets) * 100:.2f}%, mean {st.mean(rets) * 100:+.3f}%")
    (D / "quotepx.json").write_text(json.dumps(out))


# ------------------------------------------------------------------------------------------------------ jupiter

JUP = "https://lite-api.jup.ag/swap/v1/quote"


def jup_quote(h: httpx.Client, a: str, b: str, amount: int) -> dict | None:
    for _ in range(4):
        r = h.get(JUP, params={"inputMint": a, "outputMint": b, "amount": amount, "slippageBps": 300,
                               "restrictIntermediateTokens": "true"})
        time.sleep(1.2)
        if r.status_code == 200:
            return r.json()
        time.sleep(3)
    return None


def cmd_jupiter(args) -> None:
    """Round trips SOL -> X -> SOL on Jupiter's quotes (no transaction): what a quote leg costs at our sizes."""
    h = httpx.Client(timeout=30)
    rows = []
    for size in (0.05, 0.1):
        lam = int(size * 1e9)
        for q in (USDC_MINT, PUMP_MINT):
            a = jup_quote(h, SOL_MINT, q, lam)
            b = jup_quote(h, q, SOL_MINT, int(a["outAmount"])) if a else None
            if a and b:
                rt = (int(b["outAmount"]) / lam - 1) * 100
                rows.append({"size": size, "quote": NAME[q], "round_trip_pct": rt,
                             "route_in": [x["swapInfo"]["label"] for x in a["routePlan"]],
                             "route_out": [x["swapInfo"]["label"] for x in b["routePlan"]],
                             "impact_in_pct": float(a["priceImpactPct"]) * 100,
                             "impact_out_pct": float(b["priceImpactPct"]) * 100})
                print(f"  {size} SOL <-> {NAME[q]}: round trip {rt:+.3f}% via {rows[-1]['route_in']} / "
                      f"{rows[-1]['route_out']}", flush=True)
    for spec in args.coin or []:
        label, mint = spec.split("=", 1)
        for size in (0.05, 0.1):
            a = jup_quote(h, SOL_MINT, mint, int(size * 1e9))
            b = jup_quote(h, mint, SOL_MINT, int(a["outAmount"])) if a else None
            if not a or not b:
                print(f"  {label}: no route at {size} SOL")
                rows.append({"size": size, "coin": label, "route": None})
                continue
            def hop(quote: dict) -> list[str]:
                outs = [x["swapInfo"]["outputMint"] for x in quote["routePlan"]]
                return [NAME.get(m, "coin" if m == mint else "other") for m in outs]
            rows.append({"size": size, "coin": label, "route_in": [x["swapInfo"]["label"] for x in a["routePlan"]],
                         "hops_in": hop(a), "route_out": [x["swapInfo"]["label"] for x in b["routePlan"]],
                         "hops_out": hop(b), "impact_in_pct": float(a["priceImpactPct"]) * 100,
                         "impact_out_pct": float(b["priceImpactPct"]) * 100,
                         "coin_round_trip_pct": (int(b["outAmount"]) / (size * 1e9) - 1) * 100})
            r = rows[-1]
            print(f"  {label} {size} SOL: in {r['route_in']} -> {r['hops_in']}, out {r['route_out']} -> "
                  f"{r['hops_out']}; round trip {r['coin_round_trip_pct']:+.2f}% (impact in "
                  f"{r['impact_in_pct']:.3f}%, out {r['impact_out_pct']:.3f}%)", flush=True)
    (D / "jupiter.json").write_text(json.dumps({"at": utc(time.time()), "rows": rows}, indent=1))


# ------------------------------------------------------------------------------------------------------ report

def costs(quote: str, jup: dict) -> dict:
    """The audited round trip at SIZE_SOL for each quote (see METHOD): SideCosts.realistic for SOL; the same with the
    quote's PumpSwap schedule and Jupiter's SOL <-> quote round trip for the others."""
    from memebot.config import Config
    from memebot.risk.costs import CostModel
    from memebot.strategy.boost import SideCosts

    real = SideCosts.realistic(CostModel(Config().execution), SIZE_SOL)
    swap = 0.0
    if quote != "SOL":
        legs = [r["round_trip_pct"] for r in jup.get("rows", []) if r.get("quote") == quote and "round_trip_pct" in r]
        # Jupiter's quoted round trips read -0.04% to +0.04% (no measurable cost); 0.1 points are charged anyway
        swap = max(-st.mean(legs) if legs else 0.0, SWAP_FLOOR_PTS)
    pool_fee = {"SOL": None, "USDC": None, "PUMP": 0.30}[quote]   # exotic flat (FeeConfig); USDC: stable tiers ~ SOL's
    sell = real.sell_amm_pct + (pool_fee - 1.25 if pool_fee is not None else 0.0)
    return {"buy": real.buy_pct + swap / 2, "sell": sell + swap / 2, "fixed": real.fixed_pct, "swap_rt": swap,
            "round_trip": real.buy_pct + sell + real.fixed_pct + swap}


def net(gross_x: float, c: dict) -> float:
    return (gross_x * (1 - c["buy"] / 100) * (1 - c["sell"] / 100) - c["fixed"] / 100 - 1) * 100


def boot_days(rows: list[dict], key: str, n: int = 4000, seed: int = 26) -> tuple[float, float, float]:
    """Mean a buy with a 90% interval resampling whole days."""
    by = defaultdict(list)
    for r in rows:
        by[r["day"]].append(r[key])
    days = sorted(by)
    rnd = random.Random(seed)
    means = []
    for _ in range(n):
        xs = [x for d in (rnd.choice(days) for _ in days) for x in by[d]]
        if xs:
            means.append(st.mean(xs))
    means.sort()
    return st.mean(r[key] for r in rows), means[int(0.05 * len(means))], means[int(0.95 * len(means)) - 1]


def cmd_report(_args) -> None:
    jup = json.loads((D / "jupiter.json").read_text()) if (D / "jupiter.json").exists() else {}
    census = jl_load(D / "census.jsonl")
    print("== CENSUS (all dates; counts, times and amounts only)")
    cc = json.loads((D / "complete_curves.json").read_text())
    print("  complete curves:", dict(Counter((NAME[x["quote"]], "Mayhem" if x["mayhem"] else "plain") for x in cc)))
    print("  plain curves read:", dict(Counter((NAME[r["quote"]], r["state"]) for r in census)))
    found = coins()
    nonsol = [r for r in found if NAME[r["quote"]] != "SOL"]
    by_month = Counter((NAME[r["quote"]], datetime.fromtimestamp(r["g"], timezone.utc).strftime("%Y-%m"))
                       for r in nonsol if r.get("buys", 0) >= 3)
    for q in ("USDC", "PUMP"):
        print(f"  {q} plain boosted graduations by month:",
              {m: n for (qq, m), n in sorted(by_month.items()) if qq == q})
    first_day, last_day = "2026-10-01", day(time.time() - 86400)
    for q in ("USDC", "PUMP"):
        xs = Counter(day(r["g"]) for r in nonsol if NAME[r["quote"]] == q and r.get("buys", 0) >= 3
                     and first_day <= day(r["g"]) <= last_day)
        days = [day(ts_of(first_day) + 86400 * i) for i in range(int((ts_of(last_day) - ts_of(first_day)) / 86400) + 1)]
        pre = [xs.get(d, 0) for d in days if d < "2026-10-17"]
        post = [xs.get(d, 0) for d in days if d >= "2026-10-17"]
        print(f"  {q} a day, Oct 1-16: mean {st.mean(pre):.1f} (max {max(pre)}); Oct 17-{last_day[-2:]}: mean "
              f"{st.mean(post):.1f} (max {max(post)}); by day {[xs.get(d, 0) for d in days]}")
    ratio = defaultdict(list)
    for r in found:
        if r.get("boost") and r.get("quote_in"):
            ratio[NAME[r["quote"]]].append(r["boost"] / r["quote_in"])
    for q, xs in ratio.items():
        print(f"  BOOST / quote moved to the pool, {q}: median {st.median(xs):.5f} (min {min(xs):.5f}, max "
              f"{max(xs):.5f}, n {len(xs)})")
    seeds = defaultdict(list)
    for r in found:
        if r.get("quote_in") and r.get("boost"):
            seeds[NAME[r["quote"]]].append(r["quote_in"] / (1073 / 279.9 - 1))
    for q, xs in seeds.items():
        print(f"  implied curve seed (quote moved / 2.8335), {q}: median {st.median(xs):,.0f} raw "
              f"(10-90% {sorted(xs)[len(xs) // 10]:,.0f} - {sorted(xs)[len(xs) * 9 // 10]:,.0f})")
    print("== BUYBACK RHYTHM (mechanism; USDC and PUMP from the census, SOL from the outcome step's controls)")
    rh = [r for r in nonsol] + [{**r, "quote": SOL_MINT} for r in jl_load(D / "outcome.jsonl")
                                if NAME[r["quote"]] == "SOL" and r.get("buys") is not None]
    for period, lo, hi in (("before Oct 17", 0, CUTOFF), ("Oct 17 on", CUTOFF, 1e12)):
        print(f"  {period}:")
        print_buyback([r for r in rh if lo <= r["g"] < hi])
    if (D / "buyback.jsonl").exists():
        bb = jl_load(D / "buyback.jsonl")
        print("  last buy's signer:", dict(Counter((NAME[r["quote"]], (r["signer"] or "?")[:6]) for r in bb)),
              "vault left after it:", dict(Counter((NAME[r["quote"]], r["left_after_last"]) for r in bb)))

    rows = list({r["mint"]: r for r in reversed(jl_load(D / "outcome.jsonl"))}.values())   # once a coin (parallel runs)
    if any(r["g"] >= CUTOFF for r in rows):
        raise SystemExit("BLINDING: outcome rows at or after the cutoff")
    print(f"== OUTCOME (graduated before {utc(CUTOFF)} UTC; graduates only)")
    for q in ("SOL", "USDC", "PUMP"):
        print(f"  costs {q}: " + ", ".join(f"{k} {v:.2f}" for k, v in costs(q, jup).items()))
    for r in rows:
        if not (r.get("p_sale") and r.get("k")):
            continue
        p_grad = r["k"] / VT_END ** 2
        r["x_open"], r["x_sale"] = r["p_open"] / p_grad, r["p_sale"] / p_grad
        r["x_hyb"] = r["p_hyb"] / p_grad if r.get("p_hyb") else None
        if r["bought"] and r.get("frac_fill"):
            entry = r["frac_fill"] * p_grad
            exit_h = r["p_hyb"] if (r.get("p_hyb") and r["p_hyb"] < HYB_X * p_grad) else r["p_sale"]
            c = costs(NAME[r["quote"]], jup)
            r["net_sale"] = net(r["p_sale"] / entry, c)
            r["net_hyb"] = net(exit_h / entry, c)
            r["net_sale_best"] = net(r["p_sale"] / (LEVEL * p_grad), c)
    print("  the graduates' path (x the graduation price, medians; all read graduates, bought or not):")
    for q in ("SOL", "USDC", "PUMP"):
        xs = [r for r in rows if NAME[r["quote"]] == q and "x_sale" in r]
        if not xs:
            continue
        sale = sorted(r["x_sale"] for r in xs)
        print(f"    {q:>4}: {len(xs)} graduates, open {st.median(r['x_open'] for r in xs):.3f}, g+30 "
              f"{st.median(r['x_hyb'] for r in xs if r['x_hyb']):.3f}, sale {st.median(sale):.3f} (q25 "
              f"{sale[len(sale) // 4]:.3f}, q75 {sale[len(sale) * 3 // 4]:.3f}); at 1x+ at the sale "
              f"{sum(x >= 1 for x in sale) / len(sale):.0%}, at 2x+ {sum(x >= 2 for x in sale) / len(sale):.0%}")
    print("  the rule (one 5-s phase):")
    for q in ("SOL", "USDC", "PUMP"):
        xs = [r for r in rows if NAME[r["quote"]] == q]
        if xs:
            why = Counter(r["why"] or "bought" for r in xs)
            print(f"    {q:>4}: {len(xs)} graduates, bought {why.pop('bought', 0)} "
                  f"({sum(r['bought'] for r in xs) / len(xs):.0%}); not bought: {dict(why)}")
    priced = [r for r in rows if "net_sale" in r]
    for q in ("SOL", "USDC", "PUMP"):
        xs = [r for r in priced if NAME[r["quote"]] == q]
        if not xs:
            continue
        days = sorted({r["day"] for r in xs})
        print(f"  {q}: {len(xs)} buys over {len(days)} days ({days[0]} .. {days[-1]}); entry median "
              f"{st.median(r['frac_fill'] for r in xs):.3f}, sale {st.median(r['x_sale'] for r in xs):.3f}x")
        for key, label in (("net_sale", "300 s sale"), ("net_hyb", "hybrid"), ("net_sale_best", "sale, entry 0.85")):
            m, lo, hi = boot_days(xs, key) if len(days) > 1 else (st.mean(r[key] for r in xs), float("nan"),
                                                                   float("nan"))
            jack = [r[key] for r in xs if r[key] >= JACKPOT]
            body = [r[key] for r in xs if r[key] < JACKPOT]
            print(f"     {label:>16}: {m:+.1f}% a buy [{lo:+.1f}, {hi:+.1f}], median "
                  f"{st.median(r[key] for r in xs):+.1f}%, jackpots {len(jack)} ({len(jack) / len(xs):.0%}, "
                  f"{sum(jack) / 100:+.1f} stakes), without them {st.mean(body) if body else float('nan'):+.1f}%")
        by_d = defaultdict(list)
        for r in xs:
            by_d[r["day"]].append(r["net_sale"])
        print("     by day (300 s sale):", {d[5:]: f"{st.mean(v):+.0f}% ({len(v)})" for d, v in sorted(by_d.items())})
    print(f"  with never-graduates at {NEVER_PCT:+.0f}% a buy (F's, TAILS_OCT26.md; their share among buys s):")
    for q in ("SOL", "USDC", "PUMP"):
        xs = [r for r in priced if NAME[r["quote"]] == q]
        for key in ("net_sale", "net_hyb"):
            if xs:
                m = st.mean(r[key] for r in xs)
                be = m / (m - NEVER_PCT) if m > 0 else 0.0
                print(f"    {q:>4} {key}: " + ", ".join(f"s {s:.0%} -> {(1 - s) * m + s * NEVER_PCT:+.1f}%"
                                                     for s in (0.10, 0.15, 0.25)) + f"; break-even s {be:.0%}")
    for q in ("PUMP", "USDC"):
        for key in ("net_sale", "net_hyb"):
            d, lo, hi = paired_days(priced, q, key)
            if d is not None:
                print(f"  {q} minus SOL, {key}: {d:+.1f} points a buy [{lo:+.1f}, {hi:+.1f}] (the days with "
                      f"both, resampled)")


def paired_days(rows: list[dict], q: str, key: str, n: int = 4000, seed: int = 26):
    """Mean a buy of quote q minus SOL's, over the days with buys of both, with a 90% interval resampling days."""
    by = defaultdict(lambda: ([], []))
    for r in rows:
        name = NAME[r["quote"]]
        if name in (q, "SOL"):
            by[r["day"]][name == "SOL"].append(r[key])
    days = [d for d, (a, b) in by.items() if a and b]
    if len(days) < 2:
        return None, None, None

    def diff(ds):
        a = [x for d in ds for x in by[d][0]]
        b = [x for d in ds for x in by[d][1]]
        return st.mean(a) - st.mean(b)
    rnd = random.Random(seed)
    sims = sorted(diff([rnd.choice(days) for _ in days]) for _ in range(n))
    return diff(days), sims[int(0.05 * n)], sims[int(0.95 * n) - 1]


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("config")
    p = sub.add_parser("census")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1, help="run --parts processes at once, each at 1/parts the rate")
    p.add_argument("--mayhem-sample", type=int, default=0)
    p = sub.add_parser("novault")
    p.add_argument("--since", default="2026-10-01")
    p = sub.add_parser("migrations")
    p.add_argument("--start", default="2026-10-03")
    p.add_argument("--end", default="2026-10-26")
    p = sub.add_parser("solsample")
    p.add_argument("--start", default="2026-10-01")
    p.add_argument("--end", default="2026-10-26")
    p.add_argument("--per-day", type=int, default=20)
    p = sub.add_parser("buyback")
    p.add_argument("--since", default="2026-10-19")
    p.add_argument("--per-quote", type=int, default=15)
    p = sub.add_parser("outcome")
    p.add_argument("--start", default="2026-10-03")
    p.add_argument("--end", default="2026-10-17")
    p.add_argument("--quote", default="all")
    p.add_argument("--all-exits", action="store_true")
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--parts", type=int, default=1)
    p.add_argument("--done-prefix", type=int, default=None)
    p = sub.add_parser("quotepx")
    p.add_argument("--start", default="2026-10-03")
    p.add_argument("--end", default="2026-10-17")
    p = sub.add_parser("jupiter")
    p.add_argument("--coin", action="append", help="LABEL=MINT: a coin to route SOL -> coin -> SOL (cost only)")
    sub.add_parser("report")
    args = ap.parse_args()
    D.mkdir(parents=True, exist_ok=True)
    steps = {"config": cmd_config, "census": cmd_census, "novault": cmd_novault, "migrations": cmd_migrations,
             "solsample": cmd_solsample, "buyback": cmd_buyback, "outcome": cmd_outcome, "quotepx": cmd_quotepx,
             "jupiter": cmd_jupiter, "report": cmd_report, None: cmd_report}
    steps[args.cmd](args)


if __name__ == "__main__":
    main()
