"""Crowding watch D: is the BOOST trade getting crowded? (Nov 7, the owner's yes; Ideas #366, #367, #374, #375)

The edge is the buyback agent's ~17.6 SOL; others who bought the curve's last stretch sell into it too. Each extra
SOL they take out before our sale costs ~2 points a buy (research/BOOST_CROWDING_NOV06.md), and 1-1.5 SOL a coin of
it would cancel the plan's +3%, long before a result could show it. So the bot watches the crowd itself.

MECHANISM ONLY: tokens, counts, slots and times. No price, no SOL amount, no result is read or kept (blinding:
ideas.md section 1). A curve trade's price is used only to find the last stretch (80-100% of the graduation price,
the rule's own definition).

For a sample of the bot's own boosted graduations (PER_DAY a day, PROBE_AFTER_S after the migration, from the buyback
monitor's reads: strategy/buyback_watch.py):
- the curve's last 300 trades before the migration (data/chain_tape.py): the LATE BUYERS, wallets buying at 80-100%;
- the TOP of them by tokens bought there: each one's token account (derived, so a closed one is still read) and its
  transactions from the migration to WATCH_S after it (its balance before the first one is its bag at the migration);
- the agent's buys (the boost vault's signatures): their slots.
Kept per coin: late buyers, followed, the share of the followed bags out before SALE_S (the measure to watch: it went
with worse exits before Oct 17, -0.39), dumpers (half the bag or more out by WATCH_S), the share of their tokens out
at 240-306 s (around our sale), and their outgoing transactions 0-AFTER_SLOTS slots after an agent buy against the
count chance gives. And for a sample of the other boosted graduations, whether the coin was FARMED: its whole curve
history a few transactions (research/MEV_SNIPERS_NOV06.md: 21 of 39 on Nov 6), the kind of loophole pump.fun may
close, which could change BOOST for every coin.

Shown in `memebot report` and `memebot doctor` as the last 7 days' medians beside the research's reference numbers.
No alert yet: one waits for ~4 weeks of the bot's own baseline (N1's advice). Nothing here trades.
Cost: ~70 Helius credits a coin read (~21k a month), 2 a farmed check (~3k); none while the month's budget is tight.
"""

from __future__ import annotations

import logging
import statistics

from ..constants import TOKEN_PROGRAM
from ..data.pool_price import bonding_curve_address, canonical_pool
from ..data.solana_rpc import RpcError, derive_ata
from ..utils.usage import budget_tight
from .boost import GRAD_PRICE_SOL
from .buyback_watch import boost_vault, split_sigs

log = logging.getLogger(__name__)

# 2 (Nov 16, research/PUMP_CHANGES_NOV15.md item 1, the owner's yes): since pump.fun's Oct 8 release the buy that
# completes a curve lands in the migration's own second and can keep buying into the pool (PostCompleteBuyEvent). v1
# read the tape to `blockTime < t0` and the bags from t0, so it dropped that finisher, or took its bag before its
# buy. v2 reads the migration's second too, adds the finisher's pool part (the curve's post_complete_base_out) to its
# late-stretch tokens, and takes a bag after the wallet's moves in that second. The summary reads one version.
VERSION = 2
POST_COMPLETE_BASE_OUT_AT = 150   # the curve account: u64, the tokens the completing buy took past the curve
PROBE_AFTER_S = 600.0          # the buyback has ended (~327 s) and the bags' first moves are on the chain
LOOKBACK_S = 6 * 3600.0
PER_DAY = 10                   # the bot's own coins read a day
FARM_PER_DAY = 48              # the other boosted coins checked for farming a day
TOP = 10                       # the biggest late buyers followed
LATE_FRAC = 0.80               # the last stretch: 80-100% of the graduation price
SALE_S, WATCH_S = 294.0, 360.0
NEAR_SALE = (240.0, 306.0)
AFTER_SLOTS = 2
TX_CAP = 5                     # a wallet's transactions read in its window
SIG_LIMIT = 25
FARM_SIGS = 20                 # a curve with fewer signatures than this in all was bought out at once
KV_KEY = "crowd_watch"
KEEP = 600
DAY = 86400.0
# the research's numbers to read the medians against (BOOST_CROWDING_NOV06.md; MEV_SNIPERS_NOV06.md)
REFERENCE = {"out_294": "0.57-0.58", "dumpers": "8 before Oct 17, 14 after", "near_sale": "1-5% before, 14% after",
             "farmed": "54% on Nov 6"}


def late_buyers(trades: list[list]) -> dict[str, float]:
    """wallet -> tokens bought at LATE_FRAC or more of the graduation price (chain_tape rows)."""
    out: dict[str, float] = {}
    for _ts, wallet, is_buy, _sol, tokens, price in trades:
        if is_buy and price >= LATE_FRAC * GRAD_PRICE_SOL:
            out[wallet] = out.get(wallet, 0.0) + tokens
    return out


def _amount(bal: dict) -> int:
    try:
        return int(((bal or {}).get("uiTokenAmount") or {}).get("amount") or 0)
    except (TypeError, ValueError):
        return 0


def token_change(tx: dict | None, wallet: str, mint: str) -> tuple[int, int] | None:
    """(the wallet's balance of `mint` before, after) the transaction, from its token balances; None if absent."""
    meta = (tx or {}).get("meta") or {}
    pre = [b for b in meta.get("preTokenBalances") or [] if b.get("owner") == wallet and b.get("mint") == mint]
    post = [b for b in meta.get("postTokenBalances") or [] if b.get("owner") == wallet and b.get("mint") == mint]
    if not pre and not post:
        return None
    return sum(_amount(b) for b in pre), sum(_amount(b) for b in post)


def coin_stats(late: dict[str, float], bags: dict[str, dict], agent_slots: list[int], t0: float,
               slot_span: int) -> dict:
    """One coin's numbers. `bags`: wallet -> {"bag": tokens at the migration, "outs": [(seconds after t0, slot,
    tokens out)]}; `agent_slots`: the agent's buys; `slot_span`: the slots from the migration to WATCH_S."""
    bag = sum(b["bag"] for b in bags.values())
    out_294 = sum(x for b in bags.values() for s, _, x in b["outs"] if s < SALE_S)
    out_all = sum(x for b in bags.values() for s, _, x in b["outs"] if s <= WATCH_S)
    near = sum(x for b in bags.values() for s, _, x in b["outs"] if NEAR_SALE[0] <= s <= NEAR_SALE[1])
    dumpers = sum(1 for b in bags.values()
                  if b["bag"] > 0 and sum(x for s, _, x in b["outs"] if s <= WATCH_S) >= 0.5 * b["bag"])
    covered = set()
    for a in agent_slots:
        covered.update(range(a, a + AFTER_SLOTS + 1))
    outs = [sl for b in bags.values() for s, sl, x in b["outs"] if s <= WATCH_S and x > 0]
    after = sum(1 for sl in outs if sl in covered)
    chance = len(outs) * min(1.0, len(covered) / max(1, slot_span))
    return {"v": VERSION, "late_n": len(late), "followed": len(bags), "out_294": out_294 / bag if bag else None,
            "dumpers": dumpers, "near_sale": near / out_all if out_all else None, "outs": len(outs),
            "after_agent": after, "after_chance": round(chance, 2)}


class CrowdWatch:
    def __init__(self, store, rpc, tape) -> None:
        self.store, self.rpc, self.tape = store, rpc, tape
        self._failed: dict[str, int] = {}

    def _state(self) -> dict:
        return self.store.kv_get(KV_KEY) or {"coins": [], "farm": []}

    def _due(self, now: float, rows: list[dict], st: dict) -> tuple[list[dict], list[dict]]:
        done = {c["mint"] for c in st["coins"]} | {c["mint"] for c in st["farm"]}
        boosted = [r for r in rows if r.get("state") == "boosted" and r.get("t0") and r["mint"] not in done
                   and now - LOOKBACK_S <= r["t0"] <= now - PROBE_AFTER_S and self._failed.get(r["mint"], 0) < 3]
        day_own = sum(1 for c in st["coins"] if c["at"] > now - DAY)
        day_farm = sum(1 for c in st["farm"] if c["at"] > now - DAY)
        own = [r for r in boosted if r.get("own")][:max(0, min(1, PER_DAY - day_own))]
        other = [r for r in boosted if not r.get("own")][:max(0, min(1, FARM_PER_DAY - day_farm))]
        return own, other

    async def once(self, now: float) -> int:
        """Read at most one own coin and one other a pass. Returns how many were kept."""
        if budget_tight():
            return 0
        st = self._state()
        own, other = self._due(now, self.store.buyback_rows(now - LOOKBACK_S - DAY), st)
        kept = 0
        for r in own:
            try:
                d = await self.read_coin(r["mint"], float(r["t0"]))
            except Exception as exc:
                self._failed[r["mint"]] = self._failed.get(r["mint"], 0) + 1
                log.debug("crowd watch of %s: %s", r["mint"], exc)
                continue
            st["coins"].append({"mint": r["mint"], "at": now, "g": r["t0"], **d})
            kept += 1
        for r in other:
            try:
                farmed = await self.farmed(r["mint"])
            except Exception as exc:
                farmed = None
                log.debug("farm check of %s: %s", r["mint"], exc)
            if farmed is None:
                self._failed[r["mint"]] = self._failed.get(r["mint"], 0) + 1
                continue
            st["farm"].append({"mint": r["mint"], "at": now, "g": r["t0"], "farmed": farmed})
            kept += 1
        if kept:
            self.store.kv_set(KV_KEY, {"coins": st["coins"][-KEEP:], "farm": st["farm"][-KEEP:]})
        return kept

    async def farmed(self, mint: str) -> bool | None:
        """Was the coin's whole curve history a few transactions (bought out at once)? Counted back from the migration
        (the boost vault's first transaction): after it, bots keep hitting the dead curve, so its newest signatures
        say nothing. None when the vault can't tell."""
        first, _, _ = split_sigs(await self.rpc.get_signatures(boost_vault(canonical_pool(mint)), 100))
        if first is None:
            return None
        sigs = await self.rpc.call("getSignaturesForAddress", [bonding_curve_address(mint),
                                                                {"limit": FARM_SIGS, "before": first["signature"]}])
        return len(sigs or []) < FARM_SIGS

    async def post_complete_tokens(self, mint: str) -> float:
        """The tokens the completing buy took past the curve, into the new pool (0 when none, or unreadable)."""
        import base64
        import struct

        try:
            info = await self.rpc.call("getAccountInfo", [bonding_curve_address(mint), {"encoding": "base64"}])
            data = base64.b64decode((((info or {}).get("value") or {}).get("data") or [""])[0])
            if len(data) < POST_COMPLETE_BASE_OUT_AT + 8:
                return 0.0
            return struct.unpack_from("<Q", data, POST_COMPLETE_BASE_OUT_AT)[0] / 1e6
        except Exception as exc:   # a reading that can't be had leaves the finisher at its curve part
            log.debug("crowd watch: the curve of %s: %s", mint, exc)
            return 0.0

    async def read_coin(self, mint: str, t0: float) -> dict:
        trades, _ = await self.tape.trades_before(mint, t0 + 1.0, 3)   # the migration's second: the completing buy
        late = late_buyers(trades)
        finisher = next((t[1] for t in reversed(trades) if t[2]), None)
        extra = await self.post_complete_tokens(mint)
        if finisher and extra and finisher in late:
            late[finisher] += extra
        top = sorted(late, key=lambda w: -late[w])[:TOP]
        vault_sigs = await self.rpc.get_signatures(boost_vault(canonical_pool(mint)), 100)
        first, buys, _ = split_sigs(vault_sigs)
        agent_slots = [int(s["slot"]) for s in buys if s.get("slot") is not None]
        info = await self.rpc.call("getAccountInfo", [mint, {"encoding": "base64"}])
        program = ((info or {}).get("value") or {}).get("owner") or TOKEN_PROGRAM
        bags: dict[str, dict] = {}
        for w in top:
            # the wallet's own token account, derived: a bag sold out is often closed (its rent back), and a lookup by
            # owner would miss exactly those; its history stays on the chain
            acct = derive_ata(w, mint, program)
            sigs = sorted((s for s in await self.rpc.get_signatures(acct, SIG_LIMIT)
                           if not s.get("err") and s.get("blockTime") and s["blockTime"] >= t0),
                          key=lambda s: (s["blockTime"], s.get("slot") or 0))
            if len(sigs) >= SIG_LIMIT:
                continue                       # its window may be past the page: not a reading to trust
            # its moves in the migration's own second (the completing buy, its pool part) are part of its bag
            at_mig = [s for s in sigs if s["blockTime"] <= t0][-TX_CAP:]
            window = [s for s in sigs if t0 < s["blockTime"] and s["blockTime"] - t0 <= WATCH_S][:TX_CAP]
            outs, bag = [], None
            for s in at_mig:
                ch = token_change(await self.rpc.get_transaction(s["signature"]), w, mint)
                if ch is not None:
                    bag = ch[1]
            for s in window or ([] if at_mig else sigs[:1]):
                ch = token_change(await self.rpc.get_transaction(s["signature"]), w, mint)
                if ch is None:
                    continue
                if bag is None:
                    bag = ch[0]
                if s in window and ch[1] < ch[0]:
                    outs.append((s["blockTime"] - t0, int(s.get("slot") or 0), ch[0] - ch[1]))
            if bag is None and not sigs:              # no move since the migration: its balance now is its bag
                try:
                    res = await self.rpc.call("getTokenAccountBalance", [acct])
                except RpcError:
                    # the account doesn't exist: a flipper who sold out on the curve and closed it before the
                    # migration held nothing to follow (REVIEW14: it failed the whole coin, three times)
                    continue
                bag = int(((res or {}).get("value") or {}).get("amount") or 0)
            if bag is None:
                continue
            bags[w] = {"bag": bag, "outs": outs}
        return coin_stats(late, bags, agent_slots, t0, slot_span(([first] if first else []) + buys))


def slot_span(sigs: list[dict]) -> int:
    """The slots from the migration to WATCH_S after it, at the slot rate the vault's own transactions show."""
    timed = [s for s in sigs if s.get("slot") is not None and s.get("blockTime")]
    rate = 2.5                                   # ~0.4 s a slot when the vault can't tell
    if len(timed) >= 2:
        a, b = min(timed, key=lambda s: s["slot"]), max(timed, key=lambda s: s["slot"])
        if b["blockTime"] > a["blockTime"]:
            rate = (b["slot"] - a["slot"]) / (b["blockTime"] - a["blockTime"])
    return max(1, int(WATCH_S * rate))


def _median(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def summary(store, now: float, days: float = 7.0) -> str | None:
    """The last `days` days' medians, or None before any coin is read."""
    st = store.kv_get(KV_KEY) or {}
    coins = [c for c in st.get("coins") or [] if c.get("g", 0) >= now - days * DAY and c.get("v") == VERSION]
    farm = [c for c in st.get("farm") or [] if c.get("g", 0) >= now - days * DAY]
    if not coins and not farm:
        return None
    parts = []
    if coins:
        o, d, n = _median([c["out_294"] for c in coins]), _median([c["dumpers"] for c in coins]), \
            _median([c["near_sale"] for c in coins])
        after, chance = sum(c["after_agent"] for c in coins), sum(c["after_chance"] for c in coins)
        parts.append(f"{len(coins)} of the bot's coins: late bags out before 294 s "
                     f"{'-' if o is None else f'{o:.2f}'} (research {REFERENCE['out_294']}), dumpers "
                     f"{'-' if d is None else f'{d:g}'} a coin (research {REFERENCE['dumpers']}), their tokens out at "
                     f"240-306 s {'-' if n is None else f'{n:.0%}'} (research {REFERENCE['near_sale']}), sales right "
                     f"after an agent buy {after} against {chance:.0f} by chance")
    if farm:
        share = sum(c["farmed"] for c in farm) / len(farm)
        parts.append(f"farmed boosted coins {share:.0%} of {len(farm)} (research {REFERENCE['farmed']})")
    return "; ".join(parts)


def report_lines(store, now: float) -> list[str]:
    line = summary(store, now)
    if line is None:
        return ["  crowding watch D (mechanism only): nothing read yet (10 min after the bot's boosted graduations)"]
    return [f"  crowding watch D, last 7 days (mechanism only, no alert until ~4 weeks of baseline): {line}"]


def doctor_lines(store, now: float) -> list[tuple[bool | None, str]]:
    line = summary(store, now)
    if line is None:
        return [(None, "crowding watch D: nothing read yet (it reads the bot's boosted coins 10 min after graduation)")]
    return [(True, f"crowding watch D (7 days): {line}")]
