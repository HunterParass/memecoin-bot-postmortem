"""Hard safety filters. A token must pass all of them before it is scored.

The rule is "fail closed": if we can't confirm that the mint and freeze
authorities are revoked, the token is rejected. Soft problems add risk
points, which the scorer subtracts.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from ..config import ReputationConfig, SafetyConfig
from ..constants import DANGEROUS_TOKEN2022_EXTENSIONS, LAMPORTS_PER_SOL, SOL_MINT
from ..data.jupiter import Jupiter, JupTokenInfo
from ..data.rugcheck import RugCheck, RugReport
from ..data.solana_rpc import MintInfo, SolanaRpc
from ..models import Candidate, MarketSnapshot, SafetyReport, Stage
from .flow import CreatorRegistry, FlowFeatures
from .entities import FunderTracer, group_holders
from .holders import HolderStats, compute_holder_stats, owner_from_parsed_account
from .reputation import CreatorRep, ReputationDB
from .scoring import twitter_link_kind

log = logging.getLogger(__name__)

# RugCheck "danger" risks that are expected for brand-new tokens and are
# already covered by our own liquidity/holder checks.
IGNORED_RUGCHECK_RISKS = {"low liquidity", "low amount of lp providers"}


@dataclass
class SafetyInputs:
    mint: str
    stage: Stage = Stage.UNKNOWN
    mint_info: MintInfo | None = None
    holders: HolderStats | None = None
    jup: JupTokenInfo | None = None
    rug: RugReport | None = None
    creator: str | None = None
    creator_launches_24h: int = 0
    creator_is_dumper: bool = False
    dev_initial_buy_pct: float | None = None
    sell_route_ok: bool | None = None
    sell_impact_pct: float | None = None
    flow: FlowFeatures | None = None
    reputation: CreatorRep | None = None
    snapshot: MarketSnapshot | None = None
    socials: dict[str, str] | None = None


def _check_authorities(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    mi, jup = inp.mint_info, inp.jup
    if mi is not None:
        mint_auth_revoked = mi.mint_authority is None
        freeze_revoked = mi.freeze_authority is None
    elif jup is not None:
        mint_auth_revoked = jup.mint_authority_disabled
        freeze_revoked = jup.freeze_authority_disabled
    else:
        rep.fail("no mint data: cannot verify authorities")
        return
    rep.checks["mint_authority_revoked"] = mint_auth_revoked
    rep.checks["freeze_authority_revoked"] = freeze_revoked
    if cfg.require_mint_authority_revoked and mint_auth_revoked is not True:
        rep.fail("mint authority not revoked (supply can be inflated)")
    if cfg.require_freeze_authority_revoked and freeze_revoked is not True:
        rep.fail("freeze authority not revoked (honeypot risk)")


def _check_token2022(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    mi = inp.mint_info
    if mi is None or not mi.extensions:
        return
    rep.checks["token2022_extensions"] = sorted(mi.extensions)
    if not cfg.reject_dangerous_token2022:
        return
    for ext, state in mi.extensions.items():
        if ext in DANGEROUS_TOKEN2022_EXTENSIONS:
            rep.fail(f"dangerous Token-2022 extension: {ext}")
        elif ext == "transferHook":
            if state.get("programId"):
                rep.fail("transfer hook program set (sells can be blocked)")
        elif ext == "defaultAccountState":
            if str(state.get("accountState", "")).lower() == "frozen":
                rep.fail("new token accounts start frozen")
        elif ext == "transferFeeConfig":
            newer = state.get("newerTransferFee") or {}
            older = state.get("olderTransferFee") or {}
            bps = max(int(newer.get("transferFeeBasisPoints") or 0), int(older.get("transferFeeBasisPoints") or 0))
            rep.checks["transfer_fee_bps"] = bps
            if bps > cfg.max_transfer_fee_bps:
                rep.fail(f"transfer tax {bps / 100:.2f}%")
        elif ext == "mintCloseAuthority":
            if state.get("closeAuthority"):
                rep.warn("mint close authority set", 5)
        elif ext == "confidentialTransferMint":
            rep.warn("confidential transfers enabled (hidden amounts)", 10)


def _check_holders(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    h = inp.holders
    if h is not None and h.accounts_checked:
        rep.checks["top1_pct"] = round(h.top1_pct, 2)
        rep.checks["top10_pct"] = round(h.top10_pct, 2)
        rep.checks["creator_pct"] = round(h.creator_pct, 2)
        if h.top1_pct > cfg.max_top1_holder_pct:
            rep.fail(f"single wallet holds {h.top1_pct:.1f}% of supply")
        if h.top10_pct > cfg.max_top10_holder_pct:
            rep.fail(f"top 10 wallets hold {h.top10_pct:.1f}% of supply")
        if h.creator_pct > cfg.max_creator_holding_pct:
            rep.fail(f"creator holds {h.creator_pct:.1f}% of supply")
        elif h.top10_pct > cfg.max_top10_holder_pct * 0.75:
            rep.warn(f"top-10 concentration {h.top10_pct:.1f}% is elevated", 5)
    elif inp.jup is not None and inp.jup.top_holders_pct is not None:
        rep.checks["jup_top_holders_pct"] = inp.jup.top_holders_pct
        if inp.jup.top_holders_pct > 60:
            rep.warn(f"Jupiter top-holders {inp.jup.top_holders_pct:.0f}%", 12)
    else:
        rep.warn("holder distribution unknown", 8)


def _check_jupiter(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    j = inp.jup
    if j is None:
        return
    rep.checks["organic_score"] = j.organic_score
    rep.checks["jup_verified"] = j.is_verified
    if cfg.reject_jupiter_sus and j.is_sus:
        rep.fail("flagged suspicious by Jupiter (audit.isSus)")
    if j.dev_balance_pct is not None and j.dev_balance_pct > cfg.max_creator_holding_pct:
        rep.fail(f"dev holds {j.dev_balance_pct:.1f}% (Jupiter audit)")
    if j.organic_score is not None and j.organic_score < cfg.min_organic_score:
        if inp.stage in (Stage.MIGRATED, Stage.ESTABLISHED):
            rep.fail(f"organic score {j.organic_score:.0f} < {cfg.min_organic_score:.0f} (mostly bot activity)")
        else:
            rep.warn(f"low organic score {j.organic_score:.0f}", 6)


def _check_rugcheck(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    r = inp.rug
    if r is None:
        return
    rep.checks["rugcheck_score"] = r.score
    rep.checks["rugcheck_score_normalised"] = r.score_normalised
    if r.rugged:
        rep.fail("RugCheck marks token as rugged")
    if r.score_normalised is not None and r.score_normalised > cfg.max_rugcheck_score_normalised:
        rep.fail(f"RugCheck risk score {r.score_normalised:.0f}/100")
    if cfg.reject_rugcheck_danger_risks:
        for risk in r.danger_risks:
            if risk.name.lower() not in IGNORED_RUGCHECK_RISKS:
                rep.fail(f"RugCheck danger: {risk.name}")
    for risk in r.risks:
        if risk.level.lower() == "warn":
            rep.warn(f"RugCheck: {risk.name}", 3)


def _check_creator(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    rep.checks["creator_launches_24h"] = inp.creator_launches_24h
    if inp.creator_launches_24h > cfg.max_creator_launches_24h:
        rep.fail(f"serial launcher: creator made {inp.creator_launches_24h} tokens in 24h")
    if inp.creator_is_dumper:
        rep.fail("creator previously dumped on buyers")
    if inp.dev_initial_buy_pct is not None:
        rep.checks["dev_initial_buy_pct"] = round(inp.dev_initial_buy_pct, 2)
        if inp.dev_initial_buy_pct > cfg.max_dev_initial_buy_pct:
            rep.fail(f"dev bought {inp.dev_initial_buy_pct:.1f}% of supply at launch")


def _check_reputation(inp: SafetyInputs, rcfg: ReputationConfig, rep: SafetyReport) -> None:
    r = inp.reputation
    if r is None:
        return
    rep.checks["creator_launches_total"] = r.launches
    rep.checks["creator_graduated"] = r.graduated
    rep.checks["creator_rugged"] = r.rugged
    if r.funder:
        rep.checks["creator_funder"] = r.funder
        rep.checks["funder_rugger_creators"] = r.funder_rugger_creators
    if r.rugged >= rcfg.max_creator_rugs:
        rep.fail(f"creator's past tokens collapsed {r.rugged} times")
    elif r.rugged:
        rep.warn(f"creator had {r.rugged} token collapse before", 10)
    if r.dumped:
        rep.fail("creator dumped on buyers before")
    if r.funder and r.funder_rugger_creators >= rcfg.max_funder_rugger_creators:
        rep.fail(f"creator was funded by a wallet behind {r.funder_rugger_creators} collapsed launches")
    if r.history_launches is not None:
        rep.checks["creator_history_launches"] = r.history_launches
        rep.checks["creator_history_graduated"] = r.history_graduated
        if rcfg.max_creator_launches and r.history_launches >= rcfg.max_creator_launches:
            rep.fail(f"serial launcher: {r.history_launches} earlier pump.fun launches")
        elif (rcfg.max_launches_without_graduation and r.history_launches >= rcfg.max_launches_without_graduation
              and not r.history_graduated):
            rep.fail(f"creator's {r.history_launches} earlier launches never graduated")
    prior = max(0, r.launches - 1)
    if prior >= 10:
        rep.warn(f"creator has launched {r.launches} tokens (serial deployer)", 15)
    elif prior >= 3:
        rep.warn(f"creator has launched {r.launches} tokens", 8)
    if r.graduated and not r.rugged:
        rep.warn(f"creator has {r.graduated} graduated token(s): bonus", -min(10.0, rcfg.graduation_bonus_points * r.graduated))


def _check_market(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    """Manipulation and fragility tells visible in plain market data (USENIX 2026: 83% of
    >100% memecoin runs showed wash trading or thin-pool price inflation)."""
    socials = {**(inp.snapshot.socials if inp.snapshot else {}), **(inp.socials or {})}
    # The evidence (1.1% graduation vs 9.5% for a profile link) is about bonding-curve tokens; after
    # graduation a tweet link did no worse than a profile link in 26,996 real outcomes.
    if inp.stage == Stage.CURVE and twitter_link_kind(socials.get("twitter")) == "tweet":
        rep.warn("X link points at someone else's tweet (tweet-riding: 1.1% graduation vs 9.5% for a profile)", 6)
    s = inp.snapshot
    if s is None or inp.stage == Stage.CURVE:
        return
    fdv = s.fdv_usd or s.market_cap_usd
    if fdv and s.liquidity_usd:
        ratio = fdv / s.liquidity_usd
        rep.checks["fdv_liq_ratio"] = round(ratio, 1)
        if ratio > cfg.max_fdv_to_liquidity:
            rep.fail(f"FDV is {ratio:.0f}x pool liquidity (fragile)")
    if s.price_change_5m is not None and s.price_change_5m >= 25 and s.buys_5m is not None and s.buys_5m < 8:
        rep.warn(f"+{s.price_change_5m:.0f}% in 5m on only {s.buys_5m} buys (thin-pool inflation)", 12)
    if s.volume_1h and s.volume_6h:
        spike = s.volume_1h * 6 / s.volume_6h
        if spike >= 8 and (s.organic_score is not None and s.organic_score < 30):
            rep.warn(f"volume spiked {spike:.0f}x with low organic activity (wash trading?)", 10)


def _check_sell_route(inp: SafetyInputs, cfg: SafetyConfig, rep: SafetyReport) -> None:
    if inp.sell_route_ok is None:
        return
    rep.checks["sell_route_ok"] = inp.sell_route_ok
    rep.checks["sell_impact_pct"] = inp.sell_impact_pct
    if not inp.sell_route_ok:
        rep.fail("no sell route found (possible honeypot)")
    elif inp.sell_impact_pct is not None and inp.sell_impact_pct > cfg.max_sell_route_impact_pct:
        rep.fail(f"test sell has {inp.sell_impact_pct:.1f}% price impact")


def _check_flow(inp: SafetyInputs, rep: SafetyReport) -> None:
    f = inp.flow
    if f is None or f.n_trades == 0:
        return
    if f.creator_sold:
        if inp.stage == Stage.CURVE:
            rep.fail(f"creator already sold {f.creator_sell_sol:.2f} SOL")
        else:
            rep.warn("creator has sold", 10)
    if f.early_burst_buyers >= 8 and inp.stage == Stage.CURVE:
        # (for a graduated pool, a burst at opening is migration snipers, not a bundle)
        rep.warn(f"{f.early_burst_buyers} buyers in the first 2s (likely bundled)", 15)
    # Crowd footprints (CROWD_RESEARCH.md)
    if f.follow_wave >= 8 and f.follow_wave_age_s is not None and f.follow_wave_age_s <= 300:
        rep.warn(f"copy-trade wave: {f.follow_wave} wallets bought within 15s of one large buy "
                 f"{f.follow_wave_age_s / 60:.0f} min ago (the leader usually sells into them)", 8)
    if f.early_exited_share is not None and f.early_exited_share < 0.2 and f.age_s <= 3600:
        rep.warn(f"early buyers still loaded: only {f.early_exited_share:.0%} of the first buyers have sold", 6)
    if f.fast_flip_share > 0.3:
        rep.warn(f"{f.fast_flip_share:.0%} of wallets buy and sell within 10s (bots)", 6)
    if f.repeat_size_share > 0.3:
        rep.warn(f"{f.repeat_size_share:.0%} of buys repeat the same size (bump bots)", 6)
    if f.wash_wallet_share > 0.3:
        rep.warn(f"{f.wash_wallet_share:.0%} of wallets round-trip (wash trading)", 10)
    if f.tiny_trade_share > 0.4:
        rep.warn(f"{f.tiny_trade_share:.0%} dust trades (bump bots)", 8)
    if f.top_buyer_share > 0.35:
        rep.warn(f"one buyer is {f.top_buyer_share:.0%} of buy volume", 10)
    if f.sniper_ring_share > 0.5:
        rep.warn(f"{f.sniper_ring_share:.0%} of early buyers are serial snipers (dump risk)", 8)


def evaluate_safety(inp: SafetyInputs, cfg: SafetyConfig, rcfg: ReputationConfig | None = None) -> SafetyReport:
    rep = SafetyReport(mint=inp.mint, passed=True)
    _check_reputation(inp, rcfg or ReputationConfig(), rep)
    _check_authorities(inp, cfg, rep)
    _check_token2022(inp, cfg, rep)
    _check_holders(inp, cfg, rep)
    _check_jupiter(inp, cfg, rep)
    _check_rugcheck(inp, cfg, rep)
    _check_creator(inp, cfg, rep)
    _check_sell_route(inp, cfg, rep)
    _check_market(inp, cfg, rep)
    _check_flow(inp, rep)
    return rep


class SafetyInspector:
    """Gathers safety inputs from the live APIs, then runs `evaluate_safety`."""

    HOLDERS_TTL_S = 600.0
    HOLDERS_RETRY_S = 120.0
    RUGCHECK_TTL_S = 600.0
    MAX_CACHE = 5000

    def __init__(
        self,
        cfg: SafetyConfig,
        rpc: SolanaRpc,
        jupiter: Jupiter,
        rugcheck: RugCheck | None,
        creators: CreatorRegistry,
        reputation: ReputationDB | None = None,
        rep_cfg: ReputationConfig | None = None,
        pumpfun=None,
    ) -> None:
        self.cfg = cfg
        self.pumpfun = pumpfun  # PumpFunApi: creators' full launch history
        self.rpc = rpc
        self.jupiter = jupiter
        self.rugcheck = rugcheck
        self.creators = creators
        self.reputation = reputation
        self.rep_cfg = rep_cfg or ReputationConfig()
        # Mint data barely changes (a revoked authority can't come back), so it's cached
        # for good. Holders and RugCheck are refreshed every 10 minutes. This keeps the bot
        # inside free RPC tiers (Helius free = 1M credits/month).
        self.tracer = FunderTracer(reputation.store, rpc, self.cfg.public_funder_min) \
            if (reputation is not None and self.cfg.check_linked_holders) else None
        self._mint_cache: dict[str, MintInfo] = {}
        self._holders_cache: dict[str, tuple[float, HolderStats | None]] = {}
        self._holders_failed: dict[str, float] = {}
        self._rug_cache: dict[str, tuple[float, RugReport | None]] = {}

    def _trim(self, cache: dict) -> None:
        if len(cache) > self.MAX_CACHE:
            for k in list(cache)[: len(cache) - self.MAX_CACHE]:
                cache.pop(k, None)

    async def _mint_info(self, mint: str) -> MintInfo | None:
        if mint in self._mint_cache:
            return self._mint_cache[mint]
        mi = await self.rpc.get_mint_info(mint)
        if mi is not None and mi.mint_authority is None and mi.freeze_authority is None:
            self._mint_cache[mint] = mi  # only cache final (revoked) states
            self._trim(self._mint_cache)
        return mi

    async def _rug(self, mint: str) -> RugReport | None:
        hit = self._rug_cache.get(mint)
        if hit and time.time() - hit[0] < self.RUGCHECK_TTL_S:
            return hit[1]
        assert self.rugcheck is not None
        rep = await self.rugcheck.summary(mint)
        self._rug_cache[mint] = (time.time(), rep)
        self._trim(self._rug_cache)
        return rep

    async def pretrade_check(self, cand: Candidate, snap: MarketSnapshot | None,
                             size_sol: float | None = None) -> tuple[bool, str]:
        """Expensive last-second checks, run only when a buy is about to happen: a round-trip
        quote at the real size, then the entity-linked holder check."""
        ok, why = await self._roundtrip_check(cand, snap, size_sol)
        if not ok:
            return ok, why
        if self.tracer is not None and self.cfg.check_linked_holders:
            try:
                return await self._linked_holders_check(cand)
            except Exception as exc:  # the extra check must not block trading when the RPC hiccups
                log.debug("linked-holder check failed for %s: %s", cand.mint, exc)
        return True, ""

    async def _linked_holders_check(self, cand: Candidate) -> tuple[bool, str]:
        mi = self._mint_cache.get(cand.mint) or await self._mint_info(cand.mint)
        creator = cand.creator
        holders = await self._holders(cand.mint, mi, creator)
        if holders is None or not holders.top_wallets:
            return True, ""
        assert self.tracer is not None
        wallets = [w for w, _ in holders.top_wallets if not w.startswith("unknown:")]
        funders = await self.tracer.funders(wallets)
        public = {f for f in set(funders.values()) if f and self.tracer.is_public(f)}
        creator_funder = None
        if creator and self.reputation is not None:
            rep = self.reputation.get(creator)
            creator_funder = rep.funder if rep else None
        ent = group_holders([(w, p) for w, p in holders.top_wallets if w in wallets], funders, creator,
                            creator_funder, public)
        cfg = self.cfg
        if ent.largest_entity_pct > cfg.max_top1_holder_pct:
            big = next(e for e in ent.entities if len(e.wallets) >= 2 and e.pct == ent.largest_entity_pct)
            return False, f"{len(big.wallets)} wallets with one funder hold {big.pct:.1f}% (hidden single holder)"
        if ent.creator_linked_pct > cfg.max_creator_holding_pct:
            return False, f"creator-linked wallets hold {ent.creator_linked_pct:.1f}% of supply"
        if ent.linked_pct > cfg.max_linked_pct:
            return False, f"linked wallet groups hold {ent.linked_pct:.1f}% of supply"
        return True, ""

    async def _roundtrip_check(self, cand: Candidate, snap: MarketSnapshot | None,
                               size_sol: float | None = None) -> tuple[bool, str]:
        """With `size_sol`, a real round trip at the position size: quote the buy, then quote
        selling exactly what that buy returns. That catches honeypots, pools too thin for our
        size, and hidden taxes in one number. Otherwise a small test sell."""
        if cand.stage == Stage.CURVE or not self.cfg.check_sell_route:
            return True, ""
        try:
            if size_sol:
                lamports = int(size_sol * LAMPORTS_PER_SOL)
                buy = await self.jupiter.order(SOL_MINT, cand.mint, lamports)
                if buy.out_amount <= 0:
                    return False, "no buy route found"
                sell = await self.jupiter.order(cand.mint, SOL_MINT, buy.out_amount)
                if sell.out_amount <= 0:
                    return False, "no sell route found (possible honeypot)"
                loss = (1 - sell.out_amount / lamports) * 100
                if loss > self.cfg.max_roundtrip_loss_pct:
                    return False, f"round trip at {size_sol:.3f} SOL loses {loss:.1f}% (thin pool or hidden tax)"
                return True, ""
            mi = self._mint_cache.get(cand.mint)
            ok, impact = await self._sell_route(cand.mint, snap, mi.decimals if mi else 6)
        except Exception as exc:
            return False, f"sell-route check failed: {exc}"
        if ok is False:
            return False, "no sell route found (possible honeypot)"
        if impact is not None and impact > self.cfg.max_sell_route_impact_pct:
            return False, f"test sell has {impact:.1f}% price impact"
        return True, ""

    async def _holders(self, mint: str, mint_info: MintInfo | None, creator: str | None) -> HolderStats | None:
        if mint_info is None:
            return None
        hit = self._holders_cache.get(mint)
        if hit and time.time() - hit[0] < self.HOLDERS_TTL_S:
            return hit[1]
        if time.time() < self._holders_failed.get(mint, 0.0):
            return None  # failed a moment ago (rate limit): don't hammer the RPC every pass
        try:
            stats = await self._fetch_holders(mint, mint_info, creator)
        except Exception:
            self._holders_failed[mint] = time.time() + self.HOLDERS_RETRY_S
            self._trim(self._holders_failed)
            raise
        self._holders_cache[mint] = (time.time(), stats)
        self._trim(self._holders_cache)
        return stats

    async def _fetch_holders(self, mint: str, mint_info: MintInfo, creator: str | None) -> HolderStats | None:
        largest = await self.rpc.get_largest_accounts(mint)
        addrs = [a["address"] for a in largest if a.get("address")]
        accounts = await self.rpc.get_multiple_accounts_parsed(addrs) if addrs else []
        owners = {addr: owner_from_parsed_account(acc) for addr, acc in zip(addrs, accounts)}
        return compute_holder_stats(largest, owners, mint_info.ui_supply, creator)

    async def _sell_route(
        self, mint: str, snap: MarketSnapshot | None, decimals: int
    ) -> tuple[bool | None, float | None]:
        if not self.cfg.check_sell_route or snap is None or not snap.price_usd or not snap.sol_price_usd:
            return None, None
        test_sol = 0.1
        tokens = test_sol * snap.sol_price_usd / snap.price_usd
        amount = int(tokens * 10**decimals)
        if amount <= 0:
            return None, None
        order = await self.jupiter.order(mint, SOL_MINT, amount)
        if order.out_amount <= 0:
            return False, None
        impact = order.price_impact_pct
        if impact is None:
            got_sol = order.out_amount / LAMPORTS_PER_SOL
            impact = max(0.0, (1 - got_sol / test_sol) * 100)
        return True, impact

    async def inspect(
        self,
        cand: Candidate,
        snap: MarketSnapshot | None = None,
        flow: FlowFeatures | None = None,
        jup: JupTokenInfo | None = None,
    ) -> SafetyReport:
        mint = cand.mint
        inp = SafetyInputs(
            mint=mint,
            stage=cand.stage,
            creator=cand.creator,
            dev_initial_buy_pct=cand.dev_initial_buy_pct,
            flow=flow,
            jup=jup,
            snapshot=snap,
            socials=dict(cand.socials),
        )

        inp_errors: list[str] = []

        async def safe(coro, label: str):
            try:
                return await coro
            except Exception as exc:
                log.debug("safety %s failed for %s: %s", label, mint, exc)
                inp_errors.append(label)
                return None

        tasks = [safe(self._mint_info(mint), "mint")]
        if jup is None:
            tasks.append(safe(self.jupiter.token_infos([mint]), "jupiter"))
        if self.rugcheck is not None and self.cfg.use_rugcheck:
            tasks.append(safe(self._rug(mint), "rugcheck"))
        results = await asyncio.gather(*tasks)
        inp.mint_info = results[0]
        idx = 1
        if jup is None:
            infos = results[idx] or {}
            inp.jup = infos.get(mint) if isinstance(infos, dict) else None
            idx += 1
        if self.rugcheck is not None and self.cfg.use_rugcheck:
            inp.rug = results[idx]

        creator = cand.creator or (inp.jup.dev if inp.jup else None) or (inp.rug.creator if inp.rug else None)
        inp.creator = creator
        inp.creator_launches_24h = self.creators.launches_24h(creator)
        inp.creator_is_dumper = bool(creator and creator in self.creators.dumpers)
        inp.holders = await safe(self._holders(mint, inp.mint_info, creator), "holders")
        if self.reputation is not None and creator:
            if self.rep_cfg.trace_funders:
                await safe(self.reputation.trace_funder(creator), "funder")
            inp.reputation = self.reputation.get(creator)
        # graduated coins only: the evidence is about them, and the endpoint is too slow for every launch
        if self.pumpfun is not None and creator and self.rep_cfg.creator_history and cand.stage != Stage.CURVE:
            hist = await safe(self.pumpfun.creator_history(creator, exclude_mint=mint), "creator history")
            if hist is not None:
                if inp.reputation is None:
                    inp.reputation = CreatorRep(creator)
                inp.reputation.history_launches = hist.launches
                inp.reputation.history_graduated = hist.graduated
        # The honeypot test-sell costs a Jupiter call, so it runs in pretrade_check() instead.
        rep = evaluate_safety(inp, self.cfg, self.rep_cfg)
        if inp_errors:
            rep.checks["data_errors"] = inp_errors
        return rep
