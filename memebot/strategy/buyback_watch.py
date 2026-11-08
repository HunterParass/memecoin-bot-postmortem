"""Early warning for a change in pump.fun's BOOST buyback, the mechanism BOOST's whole edge depends on.

On-chain (pump.fun's pump_amm IDL, checked Oct 26 2026; research/BOOST_MONITOR_OCT26.md): the migration that graduates a
coin funds a boost vault, the wrapped-SOL account of the PDA ["boost_vault", pool], with 17.5845 SOL (Mayhem coins get
none). The boost authority named in PumpSwap's global config then spends it into the pool in `boost_buy_and_burn` buys,
~29 of them ~12 s apart, the last ~345 s after the migration, and the last one closes the vault.

The shadow book shows a change days late and through noise; this reads it from the chain within hours. Ten minutes
after each graduation the stream reported (the bot's own coins, and `buyback_watch_per_hour` of the newest others that
are SOL-quoted and not Mayhem): the pool and the vault (one getMultipleAccounts), the vault's transactions (one
getSignaturesForAddress), the migration, the last buy and the first buy at or after 294 s (three getTransaction):
5 requests a boosted coin, 1 for a Mayhem or other-quote one, 2 for an unboosted one (its curve, for the farmed check).
Each graduation's numbers go to the journal (buyback_probes). A number has changed when 12 of the last 20 coins sit
outside its band around the 7-day baseline on the same side (7 of the last 20 SOL graduations for the share boosted):
one message says what changed, from what to what, and one when it's back. Nov 8 (research/BOOST_FUTURE_NOV08.md): the
gaps' spread (randomized timing), the SOL left for our sale (a front-loaded or early-ending buyback) and, when coins
stop being boosted, whether they were farmed (an anti-farm rule) or organic (BOOST ending). Nothing here trades: the
on-chain switch (boost_enabled) is engine.boost_watch_once's, which pauses BOOST buys while it's off.
"""

from __future__ import annotations

import base64
import logging
import statistics
import struct
import time
from dataclasses import dataclass

from solders.pubkey import Pubkey

from ..constants import PUMP_AMM_PROGRAM, SOL_MINT, TOKEN_PROGRAM
from ..data.pool_price import bonding_curve_address, canonical_pool, pool_kept_fees_sol, pool_virtual_quote_sol
from ..data.solana_rpc import derive_ata, derive_pda
from ..utils.usage import budget_tight

log = logging.getLogger(__name__)

PROBE_VERSION = 2              # 2 (Nov 8): gap_spread_s, left_at_sale_sol, farmed on unboosted coins
PROBE_AFTER_S = 600.0          # the buyback ends ~345-360 s after the migration
SALE_S = 294.0                 # the bot's sale window opens here (exits.boost_agent_from_s); the bid left then matters
FARM_SIGS = 20                 # crowd_watch.FARM_SIGS: a curve with fewer signatures before its migration was farmed
LOOKBACK_S = 6 * 3600.0        # older graduations aren't read: the rules want the current numbers
RETRY_S = 300.0                # a failed read, or a buyback still running, is read again this much later...
TRIES = 6                      # ...this many times in all; then kept as it is (running) or as unreadable
MAX_OWN = 3                    # the bot's own coins read in one pass (each pass reads at most one other)
SIG_LIMIT = 1000               # a vault has ~31 transactions, and up to ~60 more that failed (Oct 26)
RUNNING_LEFT = 1_000_000       # lamports: a vault with more than this left and a buy in the last 2 min still buys
WINDOW_N = 20                  # each rule reads the last 20 coins that have its number
BASELINE_S = 7 * 86400.0       # the baseline: the coins read in the 7 days before those 20
BASELINE_MIN = 30              # with fewer, Oct 26's measured values stand in
KV_KEY = "buyback_watch"
LAMPORTS = 1e9
# PumpSwap Pool (pump_amm IDL): quote mint, its SOL vault, the Mayhem and cashback flags
QUOTE_MINT_AT, QUOTE_VAULT_AT, MAYHEM_AT, CASHBACK_AT = 75, 171, 243, 244
SOL_BYTES = bytes(Pubkey.from_string(SOL_MINT))
# the boost authority on Oct 26 (PumpSwap's global config): the expected signer until the config has been read
REF_AUTHORITY = "HTVZVEQMBsNanubDPTs3CxDAEGNFQHJY8c1441iy2S5r"


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    unit: str
    ref: float             # Oct 26's value (research/BOOST_MONITOR_OCT26.md): the baseline until there is one
    tol_rel: float = 0.0   # the band around the baseline: the larger of these
    tol_abs: float = 0.0
    k: int = 12            # coins of the last WINDOW_N outside the band, on one side, that make a change
    fmt: str = ".1f"
    share: bool = False    # a yes/no per coin, shown as the share of the last WINDOW_N
    # Nov 6: a fixed line besides the band, which follows the baseline and so would let small steps add up (Nov 4's
    # retiming moved the last buy from ~339 s to ~327 s, inside the band): floor_k of the last WINDOW_N under it alert
    floor: float | None = None
    floor_k: int = 5
    low_only: bool = False     # a rise is good news for the sale, not a change to message about

    def band(self, center: float) -> tuple[float, float]:
        tol = max(self.tol_abs, self.tol_rel * abs(center))
        return center - tol, center + tol

    def show(self, x: float) -> str:
        return f"{x:{self.fmt}}{self.unit}"


# Oct 25-26, 62 boosted coins (research/BOOST_MONITOR_OCT26.md): 17.584505 SOL on every one, 26-31 buys, every gap's
# median 12 s, the first buy 0-7 s after the migration (three at 18-34 s), the last at 328-357 s, all signed by HTVZ;
# every SOL-quoted coin that wasn't Mayhem boosted (62 of 62). The bands sit well outside that spread.
METRICS = (
    Metric("spent_sol", "SOL bought per coin", " SOL", 17.5845, tol_rel=0.05, fmt=".2f"),
    Metric("buys", "buys per coin", "", 29.0, tol_rel=0.10, tol_abs=3.0, fmt=".0f"),
    Metric("gap_s", "seconds between buys", " s", 12.0, tol_rel=0.25, tol_abs=2.0),
    Metric("first_s", "first buy after graduation", " s", 2.0, tol_abs=20.0, fmt=".0f"),
    # the bot sells on the agent's buy from 294 s, by 306 s at the latest: an end ~20 s earlier is worth knowing
    Metric("last_s", "last buy after graduation", " s", 340.0, tol_rel=0.06, tol_abs=20.0, fmt=".0f", floor=312.0),
    # Nov 8 (research/BOOST_FUTURE_NOV08.md): the gaps' spread (p90 - p10; 1 s on every coin read Nov 5-8, the
    # block times being whole seconds) catches randomized timing, which keeps the median gap; the SOL the vault still
    # held when the sale window opens (2.1-2.4 SOL in 3-4 buys since Nov 4) catches a front-loaded or early-ending
    # buyback where it bites: the bid our 294-306 s sale lands into
    Metric("gap_spread_s", "spread of the gaps between buys (p90 - p10)", " s", 1.0, tol_abs=4.0, fmt=".0f"),
    Metric("left_at_sale_sol", "SOL still to be spent when the sale window opens (294 s)", " SOL", 2.3,
           tol_abs=1.2, fmt=".2f", floor=1.0, low_only=True),
    Metric("boosted", "SOL graduations boosted", "", 1.0, tol_abs=0.5, k=7, fmt=".0%", share=True),
    Metric("authority", "buys signed by the config's boost authority", "", 1.0, tol_abs=0.5, fmt=".0%", share=True),
    # graduations whose PumpSwap pool the monitor can't find: pump.fun may have changed how coins migrate
    Metric("readable", "graduations the monitor could read", "", 1.0, tol_abs=0.5, k=15, fmt=".0%", share=True),
)


def boost_vault(pool: str) -> str:
    """The pool's boost vault: the wrapped-SOL account of the PDA ["boost_vault", pool] (pump_amm IDL)."""
    return derive_ata(derive_pda([b"boost_vault", pool], PUMP_AMM_PROGRAM), SOL_MINT, TOKEN_PROGRAM)


def _raw(acc: dict | None) -> bytes | None:
    data = (acc or {}).get("data")
    try:
        return base64.b64decode(data[0]) if isinstance(data, list) and data else None
    except (TypeError, ValueError):
        return None


def read_pool(acc: dict | None) -> dict | None:
    """What the probe needs from a PumpSwap pool account (base64): SOL-quoted or not, the Mayhem and cashback flags, the
    BOOST it was credited (its virtual SOL plus the fees it holds) and its SOL vault. None when it isn't a pool."""
    raw = _raw(acc)
    if raw is None or acc.get("owner") != PUMP_AMM_PROGRAM or len(raw) < 261:
        return None
    return {"quote_sol": raw[QUOTE_MINT_AT:QUOTE_MINT_AT + 32] == SOL_BYTES, "mayhem": raw[MAYHEM_AT] == 1,
            "cashback": raw[CASHBACK_AT] == 1,
            "boost_sol": round((pool_virtual_quote_sol(acc) or 0.0) + pool_kept_fees_sol(acc), 6),
            "quote_vault": str(Pubkey.from_bytes(raw[QUOTE_VAULT_AT:QUOTE_VAULT_AT + 32]))}


def token_amount(acc: dict | None) -> int | None:
    """An SPL token account's raw amount (base64), None when it's closed or isn't one."""
    raw = _raw(acc)
    if raw is None or acc.get("owner") != TOKEN_PROGRAM or len(raw) < 72:
        return None
    return struct.unpack_from("<Q", raw, 64)[0]


def split_sigs(sigs: list[dict]) -> tuple[dict | None, list[dict], int]:
    """(the vault's first successful transaction: the migration that funded it, the successful ones after it in order,
    how many failed after it)."""
    sigs = sorted((s for s in sigs if s.get("blockTime") is not None),
                  key=lambda s: (s.get("slot") or 0, s["blockTime"]))
    i = next((i for i, s in enumerate(sigs) if s.get("err") is None), None)
    if i is None:
        return None, [], 0
    later = sigs[i + 1:]
    return sigs[i], [s for s in later if s.get("err") is None], sum(s.get("err") is not None for s in later)


def agent_rhythm(times: list[float]) -> list[float]:
    """The buys in the agent's rhythm, oldest first: back from the last transaction while each gap is 8-60 s (12 s, or
    a turn or a few missed). A transaction under 8 s from the next is skipped: other wallets retrying the migration in
    the first seconds (1-3 of them on most coins, Oct 26), now and then two in one second."""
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


def _keys(tx: dict) -> list[str]:
    msg = tx["transaction"]["message"]
    loaded = tx["meta"].get("loadedAddresses") or {}
    return list(msg["accountKeys"]) + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def _balance(tx: dict, keys: list[str], which: str, address: str) -> int | None:
    for b in tx["meta"].get(which) or []:
        if keys[b["accountIndex"]] == address:
            return int(b["uiTokenAmount"]["amount"])
    return None


def vault_amounts(tx: dict | None, vault: str, quote_vault: str) -> dict | None:
    """A transaction's token balances (no event layout to keep up with): the vault before and after it (None: not
    there, as before the migration or after the buy that closes it), the SOL it put in the pool, and its signer."""
    try:
        keys = _keys(tx)
        a, b = (_balance(tx, keys, w, quote_vault) for w in ("preTokenBalances", "postTokenBalances"))
        return {"pre": _balance(tx, keys, "preTokenBalances", vault),
                "post": _balance(tx, keys, "postTokenBalances", vault),
                "into_pool": b - a if a is not None and b is not None else None, "signer": keys[0]}
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def summarize(pool: dict | None, left: int | None, sigs: list[dict] | None, mig: dict | None, last: dict | None,
              now: float) -> dict:
    """One graduation's buyback: its state (boosted, unboosted, ineligible: Mayhem or not SOL-quoted, no_pool), and for
    a boosted coin its buys, their times after the migration (first_s, last_s, the median gap_s), the SOL funded and
    spent, what's left and who signed the last buy. `mig`/`last`: vault_amounts() of the migration and the last buy."""
    d: dict = {"v": PROBE_VERSION}
    if pool is None:
        d["state"] = "no_pool"
        return d
    d.update({k: pool[k] for k in ("quote_sol", "mayhem", "cashback", "boost_sol")})
    if not pool["quote_sol"] or pool["mayhem"]:
        d["state"] = "ineligible"
        return d
    first, later, failed = split_sigs(sigs or [])
    d.update(failed=failed, left_sol=round((left or 0) / LAMPORTS, 6))
    if mig and mig.get("post") is not None:
        d["funded_sol"] = round(mig["post"] / LAMPORTS, 6)
        if last and last.get("pre") is not None and last.get("into_pool") is not None:
            # what left the vault before the last buy, and what the last one put in the pool (it closes the vault)
            d["spent_sol"] = round((mig["post"] - last["pre"] + last["into_pool"]) / LAMPORTS, 6)
    if first is None:
        d["state"] = "unboosted"   # no vault
        return d
    t0 = float(first["blockTime"])
    buys = agent_rhythm([s["blockTime"] - t0 for s in later])
    # boosted: SOL went from the vault into the pool, or (its transactions not read yet) the agent's rhythm, which
    # the migration's retries in the first seconds can't make
    if not (d["spent_sol"] > 0.01 if "spent_sol" in d else len(buys) >= 3):
        d["state"] = "unboosted"   # a vault never funded, or one nobody bought with
        return d
    gaps = [b - a for a, b in zip(buys, buys[1:])]
    q = statistics.quantiles(gaps, n=10) if len(gaps) >= 10 else ([min(gaps), max(gaps)] if gaps else None)
    d.update(state="boosted", t0=t0, buys=len(buys), other_txs=len(later) - len(buys), first_s=buys[0],
             last_s=buys[-1], gap_s=statistics.median(gaps) if gaps else None,
             gap_spread_s=round(q[-1] - q[0], 1) if q else None,
             running=bool(left and left > RUNNING_LEFT and now - (t0 + buys[-1]) < 120))
    if buys[-1] < SALE_S:
        d["left_at_sale_sol"] = 0.0   # the buyback was over before the sale window opened
    if last and last.get("signer"):
        d["authority"] = last["signer"]
    return d


async def probe(rpc, mints: list[str], now: float) -> dict[str, dict]:
    """summarize() for each mint's canonical pool; a mint whose reads failed is left out (tried again later)."""
    pools = {m: canonical_pool(m) for m in mints}
    vaults = {m: boost_vault(pools[m]) for m in mints}
    res = await rpc.call("getMultipleAccounts", [[a for m in mints for a in (pools[m], vaults[m])],
                                                 {"encoding": "base64", "commitment": "confirmed"}])
    accs = (res or {}).get("value") or []
    if len(accs) != 2 * len(mints):
        return {}
    out: dict[str, dict] = {}
    for i, m in enumerate(mints):
        pool, left = read_pool(accs[2 * i]), token_amount(accs[2 * i + 1])
        sigs, mig, last, first, later = None, None, None, None, []
        try:
            if pool is not None and pool["quote_sol"] and not pool["mayhem"]:
                sigs = await rpc.get_signatures(vaults[m], SIG_LIMIT)
                if len(sigs) >= SIG_LIMIT:
                    continue   # the migration may be past the page: not a reading to trust
                first, later, _ = split_sigs(sigs)
                still = bool(left and left > RUNNING_LEFT and later and now - later[-1]["blockTime"] < 120)
                if later and not still:   # a running buyback is read again later: its transactions can wait
                    mig = vault_amounts(await rpc.get_transaction(first["signature"]), vaults[m], pool["quote_vault"])
                    last = vault_amounts(await rpc.get_transaction(later[-1]["signature"]), vaults[m],
                                         pool["quote_vault"])
        except Exception as exc:
            log.debug("buyback probe of %s: %s", m, exc)
            continue
        d = summarize(pool, left, sigs, mig, last, now)
        # Nov 8: two reads that may fail without losing the coin. For a boosted coin, the vault just before its first
        # buy at or after SALE_S: the bid left for our sale (one more getTransaction, ~1 credit). For an unboosted
        # one, whether its curve was farmed (bought out at once): an anti-farm rule unboosts those and leaves the
        # bot's organic coins alone; the end of BOOST unboosts everything
        try:
            if d["state"] == "boosted" and last is not None and "left_at_sale_sol" not in d:
                t0 = float(first["blockTime"])
                at = next((s for s in later if s["blockTime"] - t0 >= SALE_S), None)
                if at is not None:
                    pre = vault_amounts(await rpc.get_transaction(at["signature"]), vaults[m], pool["quote_vault"])
                    if pre and pre.get("pre") is not None:
                        d["left_at_sale_sol"] = round(pre["pre"] / LAMPORTS, 4)
            elif d["state"] == "unboosted" and first is not None:
                curve = await rpc.call("getSignaturesForAddress", [bonding_curve_address(m),
                                                                    {"limit": FARM_SIGS, "before": first["signature"]}])
                d["farmed"] = len(curve or []) < FARM_SIGS
        except Exception as exc:
            log.debug("buyback probe extras of %s: %s", m, exc)
        out[m] = d
    return out


def value(key: str, row: dict, authority: str | None) -> float | None:
    """A probe's reading for one rule, None when it doesn't have one."""
    state = row.get("state")
    if key == "readable":
        return None if state == "unreadable" else float(state != "no_pool")
    if key == "boosted":
        return {"boosted": 1.0, "unboosted": 0.0}.get(state)
    if state != "boosted":
        return None
    if key == "authority":   # against the authority the config named when the coin was read (a rotation isn't a fault)
        want = row.get("expected_authority") or authority or REF_AUTHORITY
        return None if not row.get("authority") else float(row["authority"] == want)
    x = row.get(key)
    return None if x is None else float(x)


def evaluate(rows: list[dict], authority: str | None = None) -> dict[str, dict]:
    """Each rule's reading of the probes (oldest first, each with its graduation time `ts`): the last WINDOW_N coins
    with the number, its baseline (the median over the BASELINE_S before them, or the reference) and its band, and how
    many of those coins sit below and above it."""
    out = {}
    for m in METRICS:
        vals = [(r["ts"], x) for r in rows if (x := value(m.key, r, authority)) is not None]
        recent = vals[-WINDOW_N:]
        start = recent[0][0] if recent else 0.0
        before = [x for ts, x in vals[:-WINDOW_N] if ts >= start - BASELINE_S] if len(vals) > WINDOW_N else []
        center = statistics.median(before) if len(before) >= BASELINE_MIN else m.ref
        lo, hi = m.band(center)
        xs = [x for _, x in recent]
        now = (statistics.fmean(xs) if m.share else statistics.median(xs)) if xs else None
        base = statistics.fmean(before) if m.share and len(before) >= BASELINE_MIN else center
        out[m.key] = {"n": len(xs), "center": center, "base": base, "base_n": len(before), "lo": lo, "hi": hi,
                      "now": now, "low": sum(x < lo for x in xs), "high": sum(x > hi for x in xs),
                      "under_floor": sum(x < m.floor for x in xs) if m.floor is not None else 0}
        if m.key == "boosted":   # Nov 8: which unboosted coins were farmed (read only for unboosted ones)
            recent_rows = [r for r in rows if value("boosted", r, authority) is not None][-WINDOW_N:]
            un = [r for r in recent_rows if r.get("state") == "unboosted"]
            out[m.key].update(unboosted=len(un), unboosted_farmed=sum(1 for r in un if r.get("farmed") is True),
                              unboosted_unknown=sum(1 for r in un if r.get("farmed") is None))
    return out


def farmed_note(s: dict) -> str:
    """For the 'boosted' alert: were the coins pump.fun stopped boosting farmed ones (an anti-farm rule, which
    leaves the bot's organic coins boosted) or organic too (BOOST ending for everyone)?"""
    un = s.get("unboosted") or 0
    if not un:
        return ""
    f, unk = s.get("unboosted_farmed") or 0, s.get("unboosted_unknown") or 0
    known = un - unk
    if not known:
        return f"; the {unk} unboosted coins' curves couldn't be read (farmed or organic: unknown)"
    if f == known:
        return (f"; all {known} unboosted coins read were FARMED (bought out at once): this looks like a rule against "
                f"BOOST farming, which would leave the bot's coins boosted; check the bot's own coins' line")
    if f == 0:
        return (f"; the {known} unboosted coins read were ORGANIC climbs like the bot's: this looks like BOOST ending "
                f"or shrinking for everyone (the on-chain switch is still on, so the bot keeps buying)")
    return f"; {f} of {known} unboosted coins read were farmed" + (f", {unk} unknown" if unk else "")


def change_text(m: Metric, s: dict, side: str) -> str:
    went = "fell" if side == "low" else "rose"
    if m.share:
        bad = s["low"] if side == "low" else s["high"]
        return (f"{m.label} {went} from {m.show(s['base'])} to {m.show(s['now'])} ({bad} of the last {s['n']} not)"
                + (farmed_note(s) if m.key == "boosted" and side == "low" else ""))
    edge = s["lo"] if side == "low" else s["hi"]
    return (f"{m.label} {went} from {m.show(s['center'])} to {m.show(s['now'])} ({s[side]} of the last {s['n']} "
            f"coins {'under' if side == 'low' else 'over'} {m.show(edge)})")


def side_of(m: Metric, s: dict) -> str | None:
    if s["n"] < WINDOW_N:
        return None
    return "low" if s["low"] >= m.k else "high" if s["high"] >= m.k and not m.low_only else None


def _ago(ts: float, now: float) -> str:
    return f"{(now - ts) / 60:.0f} min" if now - ts < 7200 else f"{(now - ts) / 3600:.1f} h"


class BuybackWatch:
    def __init__(self, store, rpc, per_hour: float = 12.0) -> None:
        self.store, self.rpc, self.per_hour = store, rpc, per_hour
        self._next_other = 0.0
        self._tries: dict[str, int] = {}
        self._retry_at: dict[str, float] = {}

    def _pick(self, now: float, own: set[str]) -> list[tuple[str, float]]:
        """The bot's own graduations due, then at most one of the newest others (per_hour of them, spread out)."""
        due = [(m, g) for m, g in self.store.buyback_due(now - LOOKBACK_S, now - PROBE_AFTER_S)
               if now >= self._retry_at.get(m, 0.0)]
        picks = [x for x in due if x[0] in own][:MAX_OWN]
        # over the month's RPC budget (utils/usage.py): the bot's own coins only, the others' sample waits (Oct 26,
        # round 4: ~40k of Helius free's 1M credits a month; research/RPC_BUDGET_OCT26.md)
        if self.per_hour > 0 and now >= self._next_other and not budget_tight():
            other = next((x for x in due if x[0] not in own), None)
            if other is not None:
                picks.append(other)
                self._next_other = now + 3600.0 / self.per_hour
        return picks

    async def once(self, now: float, own: set[str], notifier) -> int:
        """Read the due graduations, keep their numbers, and say what changed. Returns how many were kept."""
        picks = self._pick(now, own)
        if not picks:
            return 0
        try:
            got = await probe(self.rpc, [m for m, _ in picks], now)
        except Exception as exc:
            log.debug("buyback probe: %s", exc)
            got = {}
        kept = 0
        for mint, g in picks:
            d = got.get(mint)
            tries = self._tries[mint] = self._tries.get(mint, 0) + 1
            if d is None or d.get("running"):
                if tries < TRIES:
                    self._retry_at[mint] = now + RETRY_S
                    continue
                d = d or {"v": PROBE_VERSION, "state": "unreadable"}
            d.update(own=mint in own, tries=tries, expected_authority=config_authority(self.store) or REF_AUTHORITY)
            if d.get("t0") is not None:
                d["seen_lag_s"] = round(g - d["t0"], 1)   # how late the stream reported the migration
            self.store.buyback_put(mint, g, now, d)
            self._tries.pop(mint, None)
            self._retry_at.pop(mint, None)
            kept += 1
            if mint not in own and d["state"] in ("ineligible", "no_pool"):
                self._next_other = now   # a Mayhem or other-quote coin (half of them) cost one read: the next one now
        if kept:
            await self.check(now, notifier)
        return kept

    async def check(self, now: float, notifier) -> list[str]:
        """Compare the last coins with the baseline; one message for what newly changed, one for what's back."""
        stats = evaluate(self.store.buyback_rows(now - BASELINE_S - LOOKBACK_S - 86400), config_authority(self.store))
        state = self.store.kv_get(KV_KEY) or {}
        active = dict(state.get("alerts") or {})
        new, back = [], []
        for m in METRICS:
            s = stats[m.key]
            side = side_of(m, s)
            if side and m.key not in active:
                text = change_text(m, s, side)
                active[m.key] = {"since": now, "side": side, "text": text}
                new.append(text)
            elif not side and m.key in active and s["n"] >= WINDOW_N and max(s["low"], s["high"]) <= m.k // 3:
                back.append(f"{m.label} {m.show(s['base'] if m.share else s['now'])}")
                active.pop(m.key)
            if m.floor is None or s["n"] < WINDOW_N:
                continue
            key, under = f"{m.key}:floor", s["under_floor"]
            if under >= m.floor_k and key not in active:
                text = (f"{m.label} {'came before' if m.key == 'last_s' else 'was under'} {m.show(m.floor)} on "
                        f"{under} of the last {s['n']} coins (median {m.show(s['now'])}): the bot sells on the "
                        f"agent's buys from 294 s, by 306 s at the latest, so "
                        + ("the buyback's end is close to the sale" if m.key == "last_s" else
                           "less than two of its buys are left to sell into"))
                active[key] = {"since": now, "side": "low", "text": text}
                new.append(text)
            elif key in active and under <= m.floor_k // 3:
                back.append(f"{m.label} {m.show(s['now'])} (under {m.show(m.floor)} on {under} of {s['n']})")
                active.pop(key)
        msgs = []
        if new:
            msgs.append(("error", "pump.fun's BOOST buyback looks different on-chain: " + "; ".join(new) + ". "
                         "Nothing in the trading changes by itself (only the on-chain switch pauses buys); the shadow "
                         "results will show it days later. research/BOOST_MONITOR_OCT26.md says what to check; "
                         "`memebot report` has the buyback line."))
        if back:
            msgs.append(("status", "pump.fun's BOOST buyback is back inside its usual range: " + "; ".join(back) + "."))
        if new or back:
            self.store.kv_set(KV_KEY, {**state, "alerts": active})
        for kind, msg in msgs:
            log.warning(msg)
            self.store.event("boost_buyback", msg, ts=now)
            await notifier.send(kind, msg)
        return [msg for _, msg in msgs]


def config_authority(store) -> str | None:
    return (store.kv_get("pumpswap_config") or {}).get("boost_authority")


def summary(store, now: float) -> tuple[str | None, list[str]]:
    """(the last coins' numbers in one line, the changes in force), or (None, []) before any probe."""
    rows = store.buyback_rows(now - BASELINE_S - LOOKBACK_S - 86400)
    if not rows:
        return None, []
    s = evaluate(rows, config_authority(store))
    m = {x.key: x for x in METRICS}

    def num(key: str) -> str:
        return m[key].show(s[key]["now"]) if s[key]["now"] is not None else "?"
    b, r = s["boosted"], [x for x in rows if x.get("state") == "boosted"]
    last = max(x["probed_at"] for x in rows)
    line = (f"{len(rows)} graduations read in 8 days, the last {_ago(last, now)} ago; over the last "
            f"{s['spent_sol']['n']} boosted: {num('spent_sol')} a coin in {num('buys')} buys {num('gap_s')} apart, "
            f"the first {num('first_s')} and the last {num('last_s')} after graduation; "
            f"{round((b['now'] or 0) * b['n'])} of the last {b['n']} SOL graduations boosted"
            + (f", signed by {r[-1]['authority'][:6]}…" if r and r[-1].get("authority") else ""))
    alerts = (store.kv_get(KV_KEY) or {}).get("alerts") or {}
    return line, [f"{a['text']} (since {time.strftime('%b %d %H:%M', time.gmtime(a['since']))} UTC)"
                  for a in alerts.values()]


def report_lines(store, now: float) -> list[str]:
    """`memebot report`: the buyback's own numbers and any change in force."""
    line, changes = summary(store, now)
    conf = store.kv_get("pumpswap_config") or {}
    out = []
    if line is None:
        out.append("  BOOST buyback on-chain: nothing read yet (10 min after each graduation the migration stream "
                   "reports)")
    else:
        out.append(f"  BOOST buyback on-chain: {line}; "
                   + ("CHANGED: " + "; ".join(changes) if changes else "inside its 7-day range"))
    if conf:
        out.append(f"  PumpSwap's BOOST switch (read hourly): {'ON' if conf.get('boost_enabled') else 'OFF'}, "
                   f"{conf.get('buyback_bps')} bps of fees to the buyback"
                   + (f", authority {conf['boost_authority'][:6]}…" if conf.get("boost_authority") else ""))
    return out


def doctor_lines(store, now: float) -> list[tuple[bool | None, str]]:
    """`memebot doctor`: FIX when the buyback changed or the switch is off, NOTE when the monitor is idle."""
    out: list[tuple[bool | None, str]] = []
    conf = store.kv_get("pumpswap_config") or {}
    if conf and not conf.get("boost_enabled"):
        out.append((False, "pump.fun's BOOST buyback is switched OFF on-chain: BOOST buys are paused until it's back"))
    line, changes = summary(store, now)
    if line is None:
        out.append((None, "BOOST buyback monitor: nothing read yet (it reads graduations 10 min after the stream "
                          "reports them)"))
        return out
    rows = store.buyback_rows(now - 6 * 3600)
    if not rows:
        out.append((None, "BOOST buyback monitor: no graduation read in 6 h (is the migration stream up?)"))
    if changes:
        out.append((False, "BOOST buyback changed: " + "; ".join(changes) + " (research/BOOST_MONITOR_OCT26.md)"))
    else:
        out.append((True, f"BOOST buyback: {line}"))
    return out
