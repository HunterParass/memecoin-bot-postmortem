"""Discovery: turn API feeds into Candidates.

Sources:
  - PumpPortal WebSocket: new pump.fun tokens (curve strategy) and graduations
  - DexScreener: latest token profiles and boosts (projects paying for visibility)
  - Jupiter Tokens V2: top trending / top organic-score tokens
"""

from __future__ import annotations

import logging
import time

from ..data.dexscreener import DexScreener
from ..data.jupiter import Jupiter, parse_token
from ..data.pumpportal import PumpCreate, PumpMigration
from ..models import Candidate, MarketSnapshot, Stage

log = logging.getLogger(__name__)

AMM_DEXES = {"pumpswap", "raydium", "meteora", "orca", "meteoradbc", "raydium-clmm", "raydium-cpmm"}
CURVE_DEXES = {"pumpfun", "pump.fun", "launchlab", "bonk", "raydium-launchlab", "meteora-dbc"}
MIGRATED_MAX_AGE_H = 6.0


def candidate_from_create(ev: PumpCreate) -> Candidate:
    return Candidate(
        mint=ev.mint,
        source="pumpportal:new",
        symbol=ev.symbol,
        name=ev.name,
        stage=Stage.CURVE,
        creator=ev.creator,
        created_at=ev.ts,
        first_seen=ev.ts,
        launchpad=ev.pool,
        dev_initial_buy_pct=ev.dev_buy_pct,
        uri=ev.uri,
    )


def candidate_from_migration(ev: PumpMigration) -> Candidate:
    return Candidate(
        mint=ev.mint,
        source="pumpportal:migration",
        stage=Stage.MIGRATED,
        migrated_at=ev.ts,
        first_seen=ev.ts,
        launchpad="pump",
    )


def resolve_stage(cand: Candidate, snap: MarketSnapshot | None, now: float) -> Stage:
    """Work out the lifecycle stage from where the token trades now and how old the pair is."""
    if snap is None:
        return cand.stage
    dex = (snap.dex_id or "").lower()
    if dex in CURVE_DEXES:
        return Stage.CURVE
    if cand.stage == Stage.CURVE and (dex in AMM_DEXES or (snap.curve_progress or 0) >= 1.0):
        cand.migrated_at = cand.migrated_at or snap.pair_created_at or now
        return Stage.MIGRATED
    if cand.stage == Stage.CURVE:
        return Stage.CURVE
    age = snap.age_hours(now)
    if age is None:
        return cand.stage if cand.stage != Stage.UNKNOWN else Stage.ESTABLISHED
    if age <= MIGRATED_MAX_AGE_H and (cand.stage == Stage.MIGRATED or dex == "pumpswap"):
        cand.migrated_at = cand.migrated_at or snap.pair_created_at
        return Stage.MIGRATED
    return Stage.ESTABLISHED


async def poll_dexscreener(dex: DexScreener, profiles: bool, boosts: bool) -> list[Candidate]:
    out: list[Candidate] = []
    now = time.time()
    try:
        if profiles:
            for p in await dex.latest_profiles():
                if p.get("tokenAddress"):
                    out.append(Candidate(mint=p["tokenAddress"], source="dexscreener:profile", first_seen=now))
        if boosts:
            for b in await dex.latest_boosts():
                if b.get("tokenAddress"):
                    out.append(Candidate(mint=b["tokenAddress"], source="dexscreener:boost", first_seen=now,
                                         tags={"boosted"}))
    except Exception as exc:
        log.warning("dexscreener discovery failed: %s", exc)
    return out


async def poll_jupiter(jup: Jupiter, interval: str) -> list[Candidate]:
    out: list[Candidate] = []
    now = time.time()
    for category in ("toptrending", "toporganicscore"):
        try:
            for d in await jup.category(category, interval, limit=50):
                info = parse_token(d)
                if not info.mint:
                    continue
                out.append(
                    Candidate(
                        mint=info.mint,
                        source=f"jupiter:{category}",
                        symbol=info.symbol,
                        name=info.name,
                        creator=info.dev,
                        created_at=info.created_at,
                        migrated_at=info.graduated_at,
                        first_seen=now,
                        launchpad=info.launchpad,
                        socials=info.socials,
                        stage=Stage.MIGRATED if info.graduated_at and now - info.graduated_at < MIGRATED_MAX_AGE_H * 3600
                        else Stage.UNKNOWN,
                    )
                )
        except Exception as exc:
            log.warning("jupiter %s discovery failed: %s", category, exc)
    return out
