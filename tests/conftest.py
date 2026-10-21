import json
from pathlib import Path

import pytest

from memebot.config import Config
from memebot.models import Candidate, MarketSnapshot, Stage

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def cfg() -> Config:
    c = Config()
    c.paper.seed = 1
    return c


def make_snapshot(mint: str = "MINT1", now: float = 1_790_000_000.0, **kw) -> MarketSnapshot:
    base = dict(
        mint=mint, ts=now, price_usd=0.0001, price_sol=0.0001 / 117, liquidity_usd=80_000, market_cap_usd=1_000_000,
        volume_5m=8_000, volume_1h=60_000, volume_6h=200_000, buys_5m=60, sells_5m=30, buys_1h=500, sells_1h=350,
        price_change_5m=4.0, price_change_1h=30.0, price_change_6h=60.0, pair_created_at=now - 5 * 3600,
        dex_id="raydium", holder_count=1500, organic_score=65.0, organic_buyers_1h=120, net_buyers_1h=80,
        traders_1h=400, sol_price_usd=117.0, socials={"telegram": "t", "twitter": "x"},
    )
    base.update(kw)
    return MarketSnapshot(**base)


def make_candidate(mint: str = "MINT1", stage: Stage = Stage.ESTABLISHED, **kw) -> Candidate:
    return Candidate(mint=mint, source="test", symbol=kw.pop("symbol", "TEST"), stage=stage, **kw)


@pytest.fixture(autouse=True)
def _shadow_book_clock(monkeypatch):
    """The shadow book loads its journal's last 30 days of wall-clock time (boost.KEEP_S); the tests' trades sit at
    fixed dates (test_boost.NOW, Sep 21 2026), which aged out of that window on Oct 21. Its clock is pinned a day
    after NOW, so no test depends on the day it runs."""
    import time as _time
    import types

    import memebot.strategy.boost as boost

    stub = types.SimpleNamespace(**{k: getattr(_time, k) for k in dir(_time) if not k.startswith("__")})
    stub.time = lambda: 1_790_000_000.0 + 86400
    monkeypatch.setattr(boost, "time", stub)
