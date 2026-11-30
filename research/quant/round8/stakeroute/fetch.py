"""Download the history (PLAN.md section 2) into <raw>/<source>/, one new folder per source. Re-running skips files
already there. Steps that need the validator list (rewards, mev, credits, stakes) read frozen.json.

  python -I research/quant/round8/stakeroute/fetch.py --raw <scratch>/r8stakeroute/hist --only jito kamino ...

  jito     Jito's daily pool TVL and supply (JitoSOL's value)
  kamino   daily oracle history of each LST reserve (Kamino main market) and INF + SOL in the GM-Sanctum market
  llama    DefiLlama's daily APY chart for each LST pool (the second source)
  now      each LST's on-chain value and fees now, and Sanctum's public value API (staleness check)
  vh       every validator-history account, decoded to vh.npz (stake, credits, commission, MEV per epoch)
  times    the block time of each epoch's first slot
  rewards  getInflationReward on the 50 validators' vote accounts, every epoch
  credits  the 50 vote accounts' own epochCredits (last 64 epochs)
  mev      Jito's kobe per-validator MEV history for the 50
  exact    real stake accounts of a few of the 50 and their exact rewards at sampled epochs
  binance  daily closes of BTCUSDT and SOLUSDT
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
from solders.pubkey import Pubkey

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
from common import KAMINO_MAIN, LSTS, VH_PROGRAM, Client, values_now  # noqa: E402

HERE = Path(__file__).resolve().parent
GM_SANCTUM = "eNLm5e5KVDX2vEcCkt75PpZ2GMfXcZES3QrFshgpVzp"
KAMINO_SOL_RESERVE = "d4A2prbA2whesmvHaL88BH6Ewn5N4bTSU2Ze8P6Bc4Q"      # main market SOL (round 8)
GM_RESERVES = {"INF": "HRqCpwgsHBqHWqyuaf683cvPaWJgJf6fGuTWQVv1YZaC", "SOL": "HaVsdBb4mM"}   # SOL's filled in below
LLAMA_POOLS = {   # DefiLlama yields pool ids (yields.llama.fi/pools, Nov 30 2026): the LST's own liquid-staking pool
    "JitoSOL": "0e7d0722-9054-4907-8593-567b353c0900", "mSOL": "b3f93865-5ec8-4662-90a0-11808e0aa2bd",
    "bnSOL": "9e709e57-84eb-496b-82ce-2e8f6a17db1b", "jupSOL": "52bd72a7-9e81-4112-abb4-71673e8de9bf",
    "bSOL": "387d6732-59f0-4ae0-8a88-aba75a5cbe4a", "INF": "3075a746-bdd1-4aac-bcd5-b035abee2622",
    "dSOL": "296651fc-25f6-4434-b8ec-17c2af9808da", "hSOL": "d7e101d6-8e6c-4348-9c5f-62398872a301",
    "vSOL": "8b46fdde-a5e4-4574-9926-6ba8047f4fca", "JSOL": "177d0a37-d0fb-4b18-b290-f46bbe8d307f",
    "pSOL": "7f5c2e8b-0428-431b-ba6e-571c38a57010", "bbSOL": "f76cc844-73a2-4cc7-8de7-f9fb874c626d",
    "dfdvSOL": "568bbb48-dc88-4313-b1cc-ab1d4e763d6d"}
SANCTUM_SYMBOLS = {"JitoSOL": "jitoSOL", "mSOL": "mSOL", "bnSOL": "bnSOL", "jupSOL": "jupSOL", "bSOL": "bSOL",
                   "INF": "INF", "dSOL": "dSOL", "hSOL": "hSOL", "vSOL": "vSOL", "JSOL": "jSOL", "pSOL": "pSOL",
                   "bbSOL": "bbSOL", "dfdvSOL": "dfdvSOL"}
FIRST_EPOCH, LAST_EPOCH = 585, 1101
SLOTS = 432_000
VH_SIZE, VH_HDR, VH_N, VH_ENT = 65856, 320, 512, 128


def save(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def frozen_votes() -> list[str]:
    return json.loads((HERE / "frozen.json").read_text())["validators"]["votes"]


def jito(c: Client, raw: Path) -> None:
    f = raw / "jito" / "stake_pool_stats.json"
    if f.exists():
        return
    r = c.post("https://kobe.mainnet.jito.network/api/v1/stake_pool_stats", {
        "bucket_type": "Daily", "range_filter": {"start": "2022-11-01T00:00:00Z", "end": "2026-11-30T23:59:59Z"},
        "sort_by": {"field": "BlockTime", "order": "Asc"}}, timeout=180)
    r.raise_for_status()
    save(f, r.content)
    print("jito: done")


def kamino(c: Client, raw: Path) -> None:
    gm = json.loads((raw.parent / "kmarkets" / f"{GM_SANCTUM}.json").read_text())
    GM_RESERVES["SOL"] = next(x["reserve"] for x in gm if x["liquidityToken"] == "SOL")
    jobs = [(KAMINO_MAIN, n, v[2]) for n, v in LSTS.items() if v[2]] + [(KAMINO_MAIN, "SOL", KAMINO_SOL_RESERVE)]
    jobs += [(GM_SANCTUM, f"gm_{n}", res) for n, res in GM_RESERVES.items()]
    cuts = [dt.date(2023, 12, 1), dt.date(2024, 10, 1), dt.date(2025, 10, 1), dt.date(2026, 12, 1)]
    for market, name, res in jobs:
        for a, b in zip(cuts, cuts[1:]):
            f = raw / "kamino" / f"{name}_{a}.json"
            if f.exists():
                continue
            r = c.get(f"https://api.kamino.finance/kamino-market/{market}/reserves/{res}/metrics/history",
                      params={"env": "mainnet-beta", "start": a.isoformat(), "end": b.isoformat(), "frequency": "day"},
                      timeout=180)
            if r.status_code != 200:
                print(f"kamino {name} {a}: HTTP {r.status_code}")
                continue
            save(f, r.content)
    print("kamino: done")


def llama(c: Client, raw: Path) -> None:
    for n, pool in LLAMA_POOLS.items():
        f = raw / "llama" / f"{n}.json"
        if f.exists():
            continue
        r = c.get(f"https://yields.llama.fi/chart/{pool}", timeout=120)
        if r.status_code != 200:
            print(f"llama {n}: HTTP {r.status_code}")
            continue
        save(f, r.content)
    print("llama: done")


def now(c: Client, raw: Path) -> None:
    v = values_now(c)
    syms = ",".join(SANCTUM_SYMBOLS.values())
    r = c.get("https://extra-api.sanctum.so/v1/sol-value/current", params=[("lst", s) for s in syms.split(",")])
    v["sanctum_sol_value"] = r.json() if r.status_code == 200 else {"err": r.status_code}
    save(raw / "now" / "values_now.json", json.dumps(v, indent=1).encode())
    print("now: done")


def decode_vh(raw: bytes) -> np.ndarray:
    """One validator-history account -> rows (epoch, stake, credits, commission, mev_commission, mev_earned, rank),
    sorted by epoch; unset fields keep the program's sentinel (all bits set). Layout checked on Figment (PLAN.md)."""
    rows = []
    for i in range(VH_N):
        o = VH_HDR + VH_ENT * i
        stake, epoch, mevc, credits, comm = struct.unpack_from("<QHHIB", raw, o)
        rank, = struct.unpack_from("<I", raw, o + 28)
        mev, = struct.unpack_from("<I", raw, o + 40)
        if epoch == 0xFFFF:
            continue
        if stake == 0xFFFF_FFFF_FFFF_FFFF:       # unset: kept as -1 so it fits an int64
            stake = -1
        rows.append((epoch, stake, credits, comm, mevc, mev, rank))
    a = np.array(sorted(rows), dtype=np.int64) if rows else np.zeros((0, 7), dtype=np.int64)
    return a


def vh(c: Client, raw: Path) -> None:
    out = raw / "vh" / "vh.npz"
    if out.exists():
        return
    r = c.rpc("getProgramAccounts", [VH_PROGRAM, {"encoding": "base64", "dataSlice": {"offset": 12, "length": 32},
                                                  "filters": [{"dataSize": VH_SIZE}]}])
    accs = [(x["pubkey"], base64.b64decode(x["account"]["data"][0])) for x in r["result"]]
    print(f"vh: {len(accs)} accounts")
    votes, arrays = [], []
    for i in range(0, len(accs), 50):
        chunk = accs[i:i + 50]
        res = c.rpc("getMultipleAccounts", [[k for k, _ in chunk], {"encoding": "base64"}])["result"]["value"]
        for (key, vote_bytes), acc in zip(chunk, res):
            if not acc:
                continue
            data = base64.b64decode(acc["data"][0])
            votes.append(str(Pubkey.from_bytes(vote_bytes)))
            arrays.append(decode_vh(data))
        if i % 500 == 0:
            print(f"vh: {i + len(chunk)} of {len(accs)}", flush=True)
    lens = np.array([len(a) for a in arrays])
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, votes=np.array(votes), lens=lens, rows=np.concatenate(arrays))
    print("vh: done")


def times(c: Client, raw: Path) -> None:
    f = raw / "times" / "epoch_times.json"
    got = json.loads(f.read_text()) if f.exists() else {}
    # every 4th epoch (the others are interpolated: epochs last ~2.1 days and change length slowly)
    for e in sorted(set(range(FIRST_EPOCH, LAST_EPOCH + 1, 4)) | {LAST_EPOCH}):
        if str(e) in got:
            continue
        r = c.rpc("getBlocksWithLimit", [e * SLOTS, 1])   # the first produced slot of the epoch
        if not r.get("result"):
            continue
        s = r["result"][0]
        t = c.rpc("getBlockTime", [s]).get("result")
        if t:
            got[str(e)] = [s, t]
        if e % 50 == 0:
            save(f, json.dumps(got).encode())
            print(f"times: epoch {e}", flush=True)
    save(f, json.dumps(got).encode())
    print("times: done")


def rewards(c: Client, raw: Path) -> None:
    votes = frozen_votes()
    d = raw / "rewards"
    d.mkdir(parents=True, exist_ok=True)
    # an epoch range, so a few workers can share the download (each slow call is ~5 s of server time)
    lo, hi = (int(x) for x in os.environ.get("EPOCHS", f"{FIRST_EPOCH},{LAST_EPOCH}").split(","))
    for e in range(lo, hi):
        f = d / f"{e}.json"
        if f.exists():
            continue
        res = []
        for i in range(0, len(votes), 32):
            r = c.rpc("getInflationReward", [votes[i:i + 32], {"epoch": e}])
            if "error" in r:
                print(f"rewards {e}: {r['error']}")
                res = None
                break
            res += r["result"]
        if res is not None:
            save(f, json.dumps(dict(zip(votes, res))).encode())
        if e % 25 == 0:
            print(f"rewards: epoch {e}", flush=True)
    print("rewards: done")


def credits(c: Client, raw: Path) -> None:
    votes = frozen_votes()
    r = c.rpc("getMultipleAccounts", [votes, {"encoding": "jsonParsed"}])
    out = {}
    for v, acc in zip(votes, r["result"]["value"]):
        info = acc["data"]["parsed"]["info"] if acc and isinstance(acc["data"], dict) else None
        out[v] = None if info is None else {k: info.get(k) for k in (
            "epochCredits", "commission", "inflationRewardsCommissionBps", "blockRevenueCommissionBps")}
    save(raw / "credits" / "vote_accounts.json", json.dumps(out).encode())
    print("credits: done")


def mev(c: Client, raw: Path) -> None:
    for v in frozen_votes():
        f = raw / "mev" / f"{v}.json"
        if f.exists():
            continue
        r = c.get(f"https://kobe.mainnet.jito.network/api/v1/validators/{v}", timeout=120)
        save(f, r.content if r.status_code == 200 else json.dumps({"http": r.status_code}).encode())
    print("mev: done")


def exact(c: Client, raw: Path) -> None:
    """For 6 of the 50 (the 1st, 10th, 20th, 30th, 40th and 50th by size), the 32 largest stake accounts delegated to
    each now, their state now, and their exact rewards every 10th epoch plus every epoch from 1060 on."""
    votes = frozen_votes()
    pick = [votes[i] for i in (0, 9, 19, 29, 39, 49)]
    if os.environ.get("REVERSE"):              # a second worker can start from the other end
        pick = pick[::-1]
    d = raw / "exact"
    d.mkdir(parents=True, exist_ok=True)
    for v in pick:
        f = d / f"{v}_accounts.json"
        if not f.exists():
            r = c.rpc("getProgramAccounts", ["Stake11111111111111111111111111111111111111", {
                "encoding": "base64", "dataSlice": {"offset": 0, "length": 0},
                "filters": [{"memcmp": {"offset": 124, "bytes": v}}]}])
            accs = sorted(r["result"], key=lambda a: -a["account"]["lamports"])[:32]
            keys = [a["pubkey"] for a in accs]
            st = c.rpc("getMultipleAccounts", [keys, {"encoding": "jsonParsed"}])["result"]["value"]
            save(f, json.dumps({"keys": keys, "state": st}).encode())
        keys = json.loads(f.read_text())["keys"]
        epochs = sorted(set(range(FIRST_EPOCH + 5, LAST_EPOCH, 10)) | set(range(1060, LAST_EPOCH)))
        for e in epochs:
            g = d / f"{v}_{e}.json"
            if g.exists():
                continue
            r = c.rpc("getInflationReward", [keys, {"epoch": e}])
            save(g, json.dumps(r.get("result") or {"error": r.get("error")}).encode())
        print(f"exact: {v} done", flush=True)


def binance(c: Client, raw: Path) -> None:
    for sym in ("BTCUSDT", "SOLUSDT"):
        f = raw / "binance" / f"{sym}_1d.json"
        if f.exists():
            continue
        t = int(dt.datetime(2023, 12, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
        r = c.get("https://data-api.binance.vision/api/v3/klines",
                  params={"symbol": sym, "interval": "1d", "startTime": t, "limit": 1000})
        r.raise_for_status()
        rows = r.json()
        t2 = rows[-1][0] + 86_400_000
        r2 = c.get("https://data-api.binance.vision/api/v3/klines",
                   params={"symbol": sym, "interval": "1d", "startTime": t2, "limit": 1000})
        save(f, json.dumps(rows + r2.json()).encode())
    print("binance: done")


STEPS = {"jito": jito, "kamino": kamino, "llama": llama, "now": now, "vh": vh, "times": times, "rewards": rewards,
         "credits": credits, "mev": mev, "exact": exact, "binance": binance}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--only", nargs="+", required=True, choices=list(STEPS))
    a = ap.parse_args()
    raw = Path(a.raw)
    c = Client(gap=1.1, timeout=180)
    for s in a.only:
        STEPS[s](c, raw)


if __name__ == "__main__":
    main()
