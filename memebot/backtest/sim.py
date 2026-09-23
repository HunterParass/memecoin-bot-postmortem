"""Synthetic memecoin market for exercising the whole bot offline.

IMPORTANT: this is a stress test and a demo, not evidence of profitability.
The token lifecycles below are rough caricatures of real behaviour (most
tokens bleed or rug, a few pump, very few run), with noisy, only partially
predictive signals. The simulator is useful for:
  - checking that the whole pipeline runs end to end
  - checking that safety filters, sizing, circuit breakers and exits behave
  - comparing config changes against each other on the SAME seed
Only paper trading on real data (and then small live size) tells you
whether the bot actually makes money.
"""

from __future__ import annotations

import bisect
import math
import random
import string
from dataclasses import dataclass, field

from ..analysis.flow import FlowFeatures
from ..analysis.holders import HolderStats
from ..analysis.safety import SafetyInputs, evaluate_safety
from ..config import Config
from ..data.jupiter import JupTokenInfo
from ..data.solana_rpc import MintInfo
from ..constants import TOKEN_2022_PROGRAM, TOKEN_PROGRAM
from ..models import Candidate, MarketSnapshot, SafetyReport, Stage
from ..utils.clock import SimClock

SUPPLY = 1_000_000_000

# archetype: (probability for migrated, probability for established)
ARCHETYPES = {
    "rug": (0.22, 0.08),
    "bleed": (0.40, 0.35),
    "pump_dump": (0.22, 0.22),
    "runner": (0.06, 0.10),
    "chop": (0.10, 0.25),
}


@dataclass
class SimToken:
    mint: str
    symbol: str
    archetype: str
    stage: Stage
    born: float
    pair_created_at: float
    price: float
    liquidity: float
    base_liquidity: float
    start_price: float
    params: dict = field(default_factory=dict)
    # history columns (parallel lists, for fast windowed lookups)
    ts: list[float] = field(default_factory=list)
    prices: list[float] = field(default_factory=list)
    vols: list[float] = field(default_factory=list)
    buys: list[int] = field(default_factory=list)
    sells: list[int] = field(default_factory=list)
    # safety-relevant properties
    mint_auth: bool = False
    freeze_auth: bool = False
    dangerous_ext: str | None = None
    top10_pct: float = 20.0
    top1_pct: float = 4.0
    organic: float = 50.0
    socials: dict[str, str] = field(default_factory=dict)
    creator: str = ""
    dead: bool = False

    def window(self, now: float, seconds: float) -> int:
        return bisect.bisect_left(self.ts, now - seconds)


def _mint(rng: random.Random) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    return "".join(rng.choice(alphabet) for _ in range(40)) + "pump"


class SimMarket:
    """Implements the MarketData protocol on synthetic data."""

    def __init__(self, cfg: Config, clock: SimClock, seed: int = 7,
                 migrations_per_hour: float = 12.0, trending_per_hour: float = 6.0) -> None:
        self.cfg = cfg
        self.clock = clock
        self.rng = random.Random(seed)
        self.tokens: dict[str, SimToken] = {}
        self.pending: list[Candidate] = []
        self.migrations_per_hour = migrations_per_hour
        self.trending_per_hour = trending_per_hour
        self.sol = 117.0
        self.sol_hist: list[tuple[float, float]] = [(clock.now(), self.sol)]

    # ------------------------------------------------------------ generation
    def _pick_archetype(self, stage: Stage) -> str:
        idx = 0 if stage == Stage.MIGRATED else 1
        r, acc = self.rng.random(), 0.0
        for name, probs in ARCHETYPES.items():
            acc += probs[idx]
            if r <= acc:
                return name
        return "bleed"

    def _spawn(self, stage: Stage) -> SimToken:
        rng, now = self.rng, self.clock.now()
        arch = self._pick_archetype(stage)
        if stage == Stage.MIGRATED:
            mcap = rng.uniform(45_000, 90_000)
            liq = rng.uniform(18_000, 40_000)
            pair_created = now
        else:
            mcap = math.exp(rng.uniform(math.log(300_000), math.log(25_000_000)))
            liq = mcap * rng.uniform(0.06, 0.25)
            pair_created = now - rng.uniform(2, 72) * 3600
        price = mcap / SUPPLY
        sym = "".join(rng.choice(string.ascii_uppercase) for _ in range(rng.randint(3, 6)))
        t = SimToken(mint=_mint(rng), symbol=sym, archetype=arch, stage=stage, born=now,
                     pair_created_at=pair_created, price=price, liquidity=liq, base_liquidity=liq,
                     start_price=price, creator=_mint(rng)[:44])
        # Lifecycle parameters (per-second log drifts; 0.0001/s ~= +43% per hour)
        if arch == "rug":
            t.params = {"t_rug": rng.uniform(120, 3600), "drift": rng.uniform(0.00005, 0.0003)}
        elif arch == "bleed":
            t.params = {"drift": -rng.uniform(0.00003, 0.00015)}
        elif arch == "pump_dump":
            t.params = {"t_top": rng.uniform(300, 2700), "up": rng.uniform(0.0001, 0.0006),
                        "down": -rng.uniform(0.0002, 0.0008)}
        elif arch == "runner":
            t.params = {"drift": rng.uniform(0.00004, 0.00016), "t_end": rng.uniform(1800, 4 * 3600)}
        else:
            t.params = {"drift": 0.0}
        t.params["vol"] = rng.uniform(0.004, 0.012)
        # Safety properties, correlated with archetype (bad actors cut corners)
        bad = arch in ("rug", "pump_dump")
        t.mint_auth = rng.random() < (0.10 if bad else 0.02)
        t.freeze_auth = rng.random() < (0.10 if bad else 0.02)
        if rng.random() < (0.06 if bad else 0.01):
            t.dangerous_ext = "permanentDelegate"
        t.top10_pct = max(5.0, rng.gauss(34 if arch == "rug" else 22, 10))
        t.top1_pct = max(1.0, min(t.top10_pct * 0.6, rng.gauss(t.top10_pct / 4, 3)))
        base_org = {"rug": 30, "bleed": 38, "pump_dump": 48, "runner": 62, "chop": 45}[arch]
        t.organic = max(1.0, min(99.0, rng.gauss(base_org, 18)))
        p_tg = {"rug": 0.25, "bleed": 0.35, "pump_dump": 0.5, "runner": 0.7, "chop": 0.45}[arch]
        if rng.random() < p_tg:
            t.socials["telegram"] = f"https://t.me/{sym.lower()}"
        if rng.random() < p_tg + 0.15:
            t.socials["twitter"] = f"https://x.com/{sym.lower()}"
        if rng.random() < p_tg - 0.1:
            t.socials["website"] = f"https://{sym.lower()}.fun"
        # Seed some history so windows are meaningful
        for k in range(12, 0, -1):
            self._record(t, now - k * 30, price * math.exp(rng.gauss(0, 0.01)), rng.uniform(200, 2000), 0.0)
        self.tokens[t.mint] = t
        return t

    def _drift(self, t: SimToken, age: float) -> float:
        p = t.params
        a = t.archetype
        if a == "pump_dump":
            return p["up"] if age < p["t_top"] else p["down"]
        if a == "runner":
            return p["drift"] if age < p["t_end"] else -abs(p["drift"]) * 0.8
        return p.get("drift", 0.0)

    def _record(self, t: SimToken, ts: float, price: float, vol_usd: float, drift: float) -> None:
        # Buy/sell counts are noisy but lean toward the true drift direction (partially predictive).
        n = max(1, int(vol_usd / self.rng.uniform(40, 120)))
        lean = 0.5 + max(-0.25, min(0.25, drift * 80 + self.rng.gauss(0, 0.18)))
        b = sum(1 for _ in range(min(n, 400)) if self.rng.random() < lean)
        t.ts.append(ts)
        t.prices.append(price)
        t.vols.append(vol_usd)
        t.buys.append(b)
        t.sells.append(min(n, 400) - b)

    def step(self, dt: float) -> None:
        rng, now = self.rng, self.clock.now() + dt
        # SOL random walk (small)
        self.sol *= math.exp(rng.gauss(0, 0.0004 * math.sqrt(dt)))
        self.sol_hist.append((now, self.sol))
        # arrivals
        for stage, rate in ((Stage.MIGRATED, self.migrations_per_hour), (Stage.ESTABLISHED, self.trending_per_hour)):
            lam = rate * dt / 3600
            for _ in range(self._poisson(lam)):
                t = self._spawn(stage)
                self.pending.append(Candidate(
                    mint=t.mint, source="sim:migration" if stage == Stage.MIGRATED else "sim:trending",
                    symbol=t.symbol, stage=stage if stage == Stage.MIGRATED else Stage.UNKNOWN,
                    creator=t.creator, migrated_at=t.born if stage == Stage.MIGRATED else None,
                    first_seen=now, socials=dict(t.socials),
                ))
        # evolve prices
        for t in list(self.tokens.values()):
            if t.dead:
                continue
            age = now - t.born
            drift = self._drift(t, age)
            vol = t.params["vol"]
            shock = rng.gauss(0, vol * math.sqrt(dt / 10))
            # Fat left tail: whale dumps are more common and bigger than squeezes.
            if rng.random() < 0.006 * dt / 10:
                shock -= rng.uniform(0.12, 0.45)
            if rng.random() < 0.003 * dt / 10:
                shock += rng.uniform(0.08, 0.30)
            new_price = t.price * math.exp(drift * dt + shock)
            if t.archetype == "rug" and age >= t.params["t_rug"] and not t.params.get("rugged"):
                new_price = t.price * rng.uniform(0.03, 0.2)
                t.liquidity *= rng.uniform(0.08, 0.3)
                t.params["rugged"] = True
            t.price = max(1e-12, new_price)
            if not t.params.get("rugged"):
                t.liquidity = t.base_liquidity * math.sqrt(t.price / t.start_price)
            activity = (abs(drift) * 4000 + 0.3) * (t.liquidity / 25_000) ** 0.6
            vol_usd = max(0.0, rng.gauss(1, 0.4)) * activity * 400 * dt / 10
            self._record(t, now, t.price, vol_usd, drift)
            # retire dead tokens to keep the sim fast
            if age > 8 * 3600 or t.price < t.start_price * 0.02:
                t.dead = True

    def _poisson(self, lam: float) -> int:
        l, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= l:
                return k
            k += 1

    def drain_candidates(self) -> list[Candidate]:
        out, self.pending = self.pending, []
        return out

    # --------------------------------------------------------- MarketData API
    def _snapshot(self, t: SimToken, now: float) -> MarketSnapshot:
        def change(seconds: float) -> float | None:
            i = t.window(now, seconds)
            if i >= len(t.prices):
                return None
            return (t.prices[-1] / t.prices[i] - 1) * 100

        def sums(seconds: float) -> tuple[float, int, int]:
            i = t.window(now, seconds)
            return sum(t.vols[i:]), sum(t.buys[i:]), sum(t.sells[i:])

        v5, b5, s5 = sums(300)
        v1, b1, s1 = sums(3600)
        v6, _, _ = sums(6 * 3600)
        # organic buyers scale with real activity and the token's organic quality
        org_buyers = int(b1 * t.organic / 100 * 0.3)
        return MarketSnapshot(
            mint=t.mint, ts=now, price_usd=t.price, price_sol=t.price / self.sol,
            liquidity_usd=t.liquidity, market_cap_usd=t.price * SUPPLY, fdv_usd=t.price * SUPPLY,
            volume_5m=v5, volume_1h=v1, volume_6h=v6, volume_24h=v6,
            buys_5m=b5, sells_5m=s5, buys_1h=b1, sells_1h=s1,
            price_change_5m=change(300), price_change_1h=change(3600), price_change_6h=change(6 * 3600),
            pair_address=t.mint[:32], dex_id="pumpswap" if t.stage == Stage.MIGRATED else "raydium",
            pair_created_at=t.pair_created_at,
            holder_count=int(200 + (now - t.born) / 20 + t.organic * 10),
            organic_score=t.organic, organic_buyers_1h=org_buyers,
            net_buyers_1h=int((b1 - s1) * 0.2), traders_1h=int((b1 + s1) * 0.4),
            sol_price_usd=self.sol, socials=dict(t.socials), sources=["sim"],
        )

    async def snapshots(self, mints: list[str], enrich: bool = True) -> dict[str, MarketSnapshot]:
        now = self.clock.now()
        return {m: self._snapshot(self.tokens[m], now) for m in mints if m in self.tokens}

    async def sol_price(self) -> float | None:
        return self.sol

    async def sol_change_24h(self) -> float | None:
        now = self.clock.now()
        past = [p for ts, p in self.sol_hist if ts <= now - 86_400]
        base = past[-1] if past else self.sol_hist[0][1]
        return (self.sol / base - 1) * 100

    async def safety(self, cand: Candidate, snap: MarketSnapshot | None, flow: FlowFeatures | None) -> SafetyReport:
        t = self.tokens.get(cand.mint)
        if t is None:
            return SafetyReport(mint=cand.mint, passed=False, hard_fails=["unknown token"])
        exts = {t.dangerous_ext: {}} if t.dangerous_ext else {}
        mi = MintInfo(mint=t.mint, program=TOKEN_2022_PROGRAM if exts else TOKEN_PROGRAM, decimals=6,
                      supply=SUPPLY * 10**6, mint_authority="X" if t.mint_auth else None,
                      freeze_authority="X" if t.freeze_auth else None, extensions=exts)
        holders = HolderStats(top1_pct=t.top1_pct, top10_pct=t.top10_pct, accounts_checked=20)
        jup = JupTokenInfo(
            mint=t.mint, symbol=t.symbol, name=t.symbol, decimals=6, token_program=mi.program,
            holder_count=snap.holder_count if snap else None, mint_authority_disabled=not t.mint_auth,
            freeze_authority_disabled=not t.freeze_auth, top_holders_pct=t.top10_pct, is_sus=False,
            organic_score=t.organic, organic_label=None, is_verified=False, tags=[],
            first_pool_created_at=t.pair_created_at, created_at=t.born, graduated_at=None, launchpad="pump",
            dev=t.creator, dev_balance_pct=None, dev_mints=None, socials=dict(t.socials), raw={},
        )
        inp = SafetyInputs(mint=t.mint, stage=cand.stage, mint_info=mi, holders=holders, jup=jup,
                           creator=t.creator, sell_route_ok=not t.params.get("rugged", False) or t.liquidity > 1000,
                           sell_impact_pct=None, flow=flow, snapshot=snap)
        return evaluate_safety(inp, self.cfg.safety)

    async def pretrade_check(self, cand: Candidate, snap: MarketSnapshot | None,
                             size_sol: float | None = None) -> tuple[bool, str]:
        t = self.tokens.get(cand.mint)
        if t is None or (t.params.get("rugged") and t.liquidity < 1000):
            return False, "no sell route found (possible honeypot)"
        return True, ""
