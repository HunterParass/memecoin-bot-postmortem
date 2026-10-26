"""A live recorder for the outside-memecoin candidates (Oct 26; research/BEYOND_MEMECOINS_OCT26.md).

Some of the candidates need prices at a resolution no free archive keeps: what Jupiter would actually pay, second by
second, for SOL against what the exchanges show at the same moment, and what it pays for liquid-staking tokens (LSTs)
and other stablecoins against their redemption values. This writes those, and nothing else, to
data/beyond/rec_<start>.jsonl (one JSON object a line, every time stamp in seconds since 1970, UTC):

  {"k": "cex", "t": ...}     about every second: Binance's best bid/ask for SOLUSDT, SOLUSDC and USDCUSDT
                             (data-api.binance.vision) and Coinbase's for SOL-USD (api.exchange.coinbase.com).
  {"k": "jup", ...}          about every 1.4 s, alternating: a Jupiter quote (lite-api.jup.ag, ExactIn, 50 bps
                             slippage) selling 5 SOL for USDC and buying SOL with 500 USDC. "t0" is when the request
                             left, "t1" when the answer came back; "in"/"out" in base units; "slot" the quote's
                             context slot; "route" the venues.
  {"k": "sweep", ...}        every 20 minutes (the SOL quotes pause for ~1 minute): for 12 LSTs, Jupiter quotes
                             buying the LST with 1 SOL and 10 SOL and selling ~10 SOL's worth back; each SPL stake
                             pool's account read from the public RPC (total lamports, token supply, fees); Marinade's
                             own mSOL price (api.marinade.finance); for 7 stablecoins, quotes buying each with 1,000
                             USDC and selling 1,000 of it back.

Jupiter's free API allows about one request a second, so every Jupiter call goes through one pacing lock.
Nothing here trades or signs anything; no key is used.

  python research/beyond_recorder.py --hours 6

--stables (the data source of forward test F2 in research/BEYOND_MEMECOINS_OCT26.md; nothing else runs) writes
data/beyond/stables_<start>.jsonl: every 60 s, for USD1, USDG, PYUSD and USDT, a Jupiter quote buying the coin with
1,000 USDC and one selling 1,000 of the coin for USDC (8 quotes a minute, 1.5 s apart):
  {"k": "stab", "sym": "USD1", "t": ..., "buy": {quote}, "sell": {quote}}

  python research/beyond_recorder.py --stables --hours 24      # run on the home PC, restart it if it stops

--tokens (a descriptive staleness check for large Solana tokens, research/dex_cex_leadlag_study.py --tokens) writes
data/beyond/tokens_<start>.jsonl: Binance's book for JUPUSDT, WIFUSDT and USDCUSDT every second ({"k": "tcex"}) and
Jupiter quotes selling US$500 of JUP / WIF and buying each with 500 USDC, in turn ({"k": "tjup", "sym", "side"}).
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import threading
import time
from pathlib import Path

import httpx

OUT = Path("data/beyond")
JUP = "https://lite-api.jup.ag/swap/v1/quote"
RPC = "https://api.mainnet-beta.solana.com"
SOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
# LST mint -> (name, SPL stake pool account or None). Pools found with getProgramAccounts on the SPL stake pool
# program and Sanctum's two forks, filtered by pool_mint (offset 162), Oct 26.
LSTS = {
    "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": ("JitoSOL", "Jito4APyf642JPZPx3hGc6WWJ8zPKtRbRs4P815Awbb"),
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": ("mSOL", None),
    "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v": ("jupSOL", "8VpRhuxa7sUUepdY3kQiTmX9rS5vx4WgaXiAnXq4KCtr"),
    "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm": ("INF", None),
    "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1": ("bSOL", "stk9ApL5HeVAwPLr3TLhDXdZS8ptVu7zp6ov8HFDuMi"),
    "he1iusmfkpAdwvxLNGV8Y1iSbj4rUy6yMhEA3fotn9A": ("hSOL", "3wK2g8ZdzAH8FJ7PKr2RcvGh7V9VYson5hrVsJM5Lmws"),
    "pSo1f9nQXWgXibFtKf7NWYxb5enAM4qfP6UJSiXRQfL": ("PSOL", "pSPcvR8GmG9aKDUbn9nbKYjkxt9hxMS7kF1qqKJaPqJ"),
    "BNso1VUJnh4zcfpZa6986Ea66P6TCp59hvtNJ8b1X85": ("BNSOL", "Hr9pzexrBge3vgmBNRR8u42CNQgBXdHm4UkUN2DH4a7r"),
    "Dso1bDeDjCQxTrWHqUUi63oBvV7Mdm6WaobLbQ7gnPQ": ("dSOL", "9mhGNSPArRMHpLDMSmxAvuoizBqtBGqYdT8WGuqgxNdn"),
    "Bybit2vBJGhPF52GBdNaQfUJ6ZpThSgHBobjWZpLPb4B": ("bbSOL", "2aMLkB5p5gVvCwKkdSo5eZAL1WwhZbxezQr1wxiynRhq"),
    "vSoLxydx6akxyMD9XEcPvGYNGq6Nn66oqVb3UkGkei7": ("vSOL", "Fu9BYC6tWBo1KMKaP3CFoKfRhqv9akmy3DuYwnCyWiyC"),
    "7Q2afV64in6N6SeZsAAB81TJzwDoD6zpqmHkzi9Dcavn": ("JSOL", "CtMyWsrUtAwXWiGr9WjHT5fC3p3fgV8cyGpLTo2LJzG1"),
}
STABLES = {   # mint -> (name, decimals)
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": ("USDT", 6),
    "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": ("PYUSD", 6),
    "2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH": ("USDG", 6),
    "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB": ("USD1", 6),
    "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA": ("USDS", 6),
    "9zNQRsGLjNKwCUU5Gq5LR8beUCPzQMVMqKAi3SSZh54u": ("FDUSD", 6),
    "DEkqHyPN7GMRJ5cArtQFAWefqbZb33Hyf6s5iCwjEonT": ("USDe", 9),
}
SWEEP_EVERY = 20 * 60
JUP_GAP = 1.4


def parse_stake_pool(raw: bytes) -> dict:
    """The SPL stake pool account (the same layout in Sanctum's forks): the SOL per token and the fees a redemption
    pays. Borsh, read in order; Fee is (denominator, numerator); FutureEpoch is a 1-byte tag then a Fee if not 0."""
    o = 258
    total, supply, last_epoch = struct.unpack_from("<QQQ", raw, o)
    o += 24 + 48                       # lockup
    o += 16                            # epoch_fee

    def future(o):
        tag = raw[o]
        return o + 1 + (16 if tag else 0)

    def option_pk(o):
        return o + 1 + (32 if raw[o] else 0)

    def fee(o):
        d, n = struct.unpack_from("<QQ", raw, o)
        return o + 16, (n / d if d else 0.0)

    o = future(o)                       # next_epoch_fee
    o = option_pk(o)                    # preferred deposit validator
    o = option_pk(o)                    # preferred withdraw validator
    o, stake_dep = fee(o)
    o, stake_wd = fee(o)
    o = future(o)                       # next_stake_withdrawal_fee
    o += 1                              # stake_referral_fee
    o = option_pk(o)                    # sol_deposit_authority
    o, sol_dep = fee(o)
    o += 1                              # sol_referral_fee
    o = option_pk(o)                    # sol_withdraw_authority
    o, sol_wd = fee(o)
    return {"lamports": total, "supply": supply, "epoch": last_epoch, "stake_deposit_fee": stake_dep,
            "stake_withdrawal_fee": stake_wd, "sol_deposit_fee": sol_dep, "sol_withdrawal_fee": sol_wd}


class Recorder:
    def __init__(self, path: Path, until: float):
        self.f = path.open("a")
        self.lock = threading.Lock()
        self.jlock = threading.Lock()
        self.last_jup = 0.0
        self.until = until
        self.c = httpx.Client(timeout=15, headers={"User-Agent": "research-recorder"})

    def write(self, obj: dict) -> None:
        with self.lock:
            self.f.write(json.dumps(obj, separators=(",", ":")) + "\n")
            self.f.flush()

    def jup(self, a: str, b: str, amount: int, tries: int = 1) -> dict:
        """One quote; `tries` > 1 retries a rate-limited answer (the sweeps, where a gap loses a whole reading)."""
        for _ in range(tries - 1):
            q = self._jup(a, b, amount)
            if q.get("err") != 429:
                return q
        return self._jup(a, b, amount)

    def _jup(self, a: str, b: str, amount: int) -> dict:
        with self.jlock:
            wait = self.last_jup + JUP_GAP - time.time()
            if wait > 0:
                time.sleep(wait)
            t0 = time.time()
            self.last_jup = t0
            try:
                r = self.c.get(JUP, params={"inputMint": a, "outputMint": b, "amount": str(amount),
                                            "slippageBps": 50})
                t1 = time.time()
                if r.status_code != 200:
                    if r.status_code == 429:
                        self.last_jup = time.time() + 2.0
                    return {"t0": t0, "t1": t1, "err": r.status_code}
                q = r.json()
                return {"t0": t0, "t1": t1, "in": int(q["inAmount"]), "out": int(q["outAmount"]),
                        "slot": q.get("contextSlot"), "impact": q.get("priceImpactPct"),
                        "route": [p["swapInfo"]["label"] for p in q.get("routePlan", [])]}
            except Exception as exc:     # a dropped connection is a gap, not a crash
                return {"t0": t0, "t1": time.time(), "err": str(exc)[:80]}

    def cex_loop(self) -> None:
        syms = '["SOLUSDT","SOLUSDC","USDCUSDT"]'
        while time.time() < self.until:
            t = time.time()
            rec = {"k": "cex", "t": t}
            try:
                for x in self.c.get("https://data-api.binance.vision/api/v3/ticker/bookTicker",
                                    params={"symbols": syms}).json():
                    rec[x["symbol"]] = [float(x["bidPrice"]), float(x["askPrice"])]
                rec["tb"] = time.time()
            except Exception as exc:
                rec["bn_err"] = str(exc)[:80]
            try:
                x = self.c.get("https://api.exchange.coinbase.com/products/SOL-USD/ticker").json()
                rec["CB"] = [float(x["bid"]), float(x["ask"])]
                rec["tc"] = time.time()
            except Exception as exc:
                rec["cb_err"] = str(exc)[:80]
            self.write(rec)
            time.sleep(max(0.0, 1.0 - (time.time() - t)))

    def sweep(self) -> None:
        t = time.time()
        rec = {"k": "sweep", "t": t, "lst": {}, "stable": {}, "pools": {}}
        pools = [(m, p) for m, (_, p) in LSTS.items() if p]
        try:
            r = self.c.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
                                       "params": [[p for _, p in pools], {"encoding": "base64"}]}).json()
            for (m, _), acc in zip(pools, r["result"]["value"]):
                if acc:
                    rec["pools"][LSTS[m][0]] = parse_stake_pool(base64.b64decode(acc["data"][0]))
            rec["rpc_slot"] = r["result"]["context"]["slot"]
        except Exception as exc:
            rec["rpc_err"] = str(exc)[:120]
        try:
            rec["marinade_msol_price"] = float(self.c.get("https://api.marinade.finance/msol/price_sol").text)
        except Exception as exc:
            rec["marinade_err"] = str(exc)[:80]
        for m, (name, _) in LSTS.items():
            b1 = self.jup(SOL, m, 1_000_000_000, tries=3)
            b10 = self.jup(SOL, m, 10_000_000_000, tries=3)
            s10 = self.jup(m, SOL, b10["out"], tries=3) if "out" in b10 else {"err": "no buy"}
            rec["lst"][name] = {"buy1": b1, "buy10": b10, "sell10": s10}
        for m, (name, dec) in STABLES.items():
            b = self.jup(USDC, m, 1_000_000_000, tries=3)
            s = self.jup(m, USDC, 1000 * 10 ** dec, tries=3)
            rec["stable"][name] = {"buy1000": b, "sell1000": s}
        rec["t_end"] = time.time()
        self.write(rec)

    def jup_loop(self) -> None:
        nxt = time.time()
        side = 0
        while time.time() < self.until:
            if time.time() >= nxt:
                self.sweep()
                nxt = time.time() + SWEEP_EVERY
            if side == 0:
                q = self.jup(SOL, USDC, 5_000_000_000)
                q["side"] = "sell"
            else:
                q = self.jup(USDC, SOL, 500_000_000)
                q["side"] = "buy"
            q["k"] = "jup"
            self.write(q)
            side ^= 1

    def stables_loop(self) -> None:
        """F2's data: every 60 s, each watched stablecoin bought with 1,000 USDC and 1,000 of it sold."""
        watched = {m: v for m, v in STABLES.items() if v[0] in WATCHED}
        while time.time() < self.until:
            t = time.time()
            for m, (name, dec) in watched.items():
                b = self.jup(USDC, m, 1_000_000_000, tries=2)
                s = self.jup(m, USDC, 1000 * 10 ** dec, tries=2)
                self.write({"k": "stab", "sym": name, "t": time.time(), "buy": b, "sell": s})
            time.sleep(max(0.0, 60.0 - (time.time() - t)))


    def tokens_loop(self) -> None:
        """--tokens: Binance's book for JUPUSDT/WIFUSDT/USDCUSDT every second (a thread), and Jupiter quotes selling
        US$500 of each token and buying it with 500 USDC, in turn."""
        last = {}

        def cex():
            syms = '["' + '","'.join([v[2] for v in TOKENS.values()] + ["USDCUSDT"]) + '"]'
            while time.time() < self.until:
                t = time.time()
                rec = {"k": "tcex", "t": t}
                try:
                    for x in self.c.get("https://data-api.binance.vision/api/v3/ticker/bookTicker",
                                        params={"symbols": syms}).json():
                        rec[x["symbol"]] = [float(x["bidPrice"]), float(x["askPrice"])]
                        last[x["symbol"]] = (float(x["bidPrice"]) + float(x["askPrice"])) / 2
                    rec["tb"] = time.time()
                except Exception as exc:
                    rec["err"] = str(exc)[:80]
                self.write(rec)
                time.sleep(max(0.0, 1.0 - (time.time() - t)))

        th = threading.Thread(target=cex, daemon=True)
        th.start()
        while time.time() < self.until:
            for name, (mint, dec, sym) in TOKENS.items():
                px = last.get(sym)
                if not px:
                    time.sleep(1)
                    continue
                q = self.jup(mint, USDC, int(500 / px * 10 ** dec))
                q.update({"k": "tjup", "sym": name, "side": "sell"})
                self.write(q)
                q = self.jup(USDC, mint, 500_000_000)
                q.update({"k": "tjup", "sym": name, "side": "buy"})
                self.write(q)
        th.join(timeout=5)


WATCHED = ("USD1", "USDG", "PYUSD", "USDT")
TOKENS = {"JUP": ("JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", 6, "JUPUSDT"),
          "WIF": ("EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm", 6, "WIFUSDT")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hours", type=float, default=6.0)
    ap.add_argument("--stables", action="store_true", help="forward test F2's minute quotes only")
    ap.add_argument("--tokens", action="store_true", help="JUP and WIF on Jupiter against Binance's book")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.time()
    if a.tokens:
        path = OUT / f"tokens_{time.strftime('%Y%m%d_%H%M', time.gmtime(start))}.jsonl"
        Recorder(path, start + a.hours * 3600).tokens_loop()
        print(f"wrote {path}")
        return
    if a.stables:
        path = OUT / f"stables_{time.strftime('%Y%m%d_%H%M', time.gmtime(start))}.jsonl"
        rec = Recorder(path, start + a.hours * 3600)
        global JUP_GAP
        JUP_GAP = 1.5
        rec.stables_loop()
        print(f"wrote {path}")
        return
    path = OUT / f"rec_{time.strftime('%Y%m%d_%H%M', time.gmtime(start))}.jsonl"
    rec = Recorder(path, start + a.hours * 3600)
    th = threading.Thread(target=rec.cex_loop, daemon=True)
    th.start()
    rec.jup_loop()
    th.join(timeout=5)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
