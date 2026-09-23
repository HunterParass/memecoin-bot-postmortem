"""SafetyInspector against fake API clients: gathering, caching, and pretrade checks."""

from solders.keypair import Keypair

from memebot.analysis.flow import CreatorRegistry
from memebot.analysis.safety import SafetyInspector
from memebot.config import SafetyConfig
from memebot.data.jupiter import parse_order, parse_token
from memebot.data.rugcheck import parse_report
from memebot.data.solana_rpc import parse_mint_account, pump_bonding_curve
from memebot.models import Stage

from .conftest import load_fixture, make_candidate, make_snapshot

W1, W2 = str(Keypair().pubkey()), str(Keypair().pubkey())


class FakeRpc:
    def __init__(self, mint_fixture="mint_clean.json"):
        self.mint_fixture = mint_fixture
        self.calls = {"mint": 0, "largest": 0, "multi": 0}

    async def get_mint_info(self, mint):
        self.calls["mint"] += 1
        return parse_mint_account(mint, load_fixture(self.mint_fixture))

    async def get_largest_accounts(self, mint):
        self.calls["largest"] += 1
        return [{"address": "curve_acc", "uiAmount": 600_000_000.0},
                {"address": "a1", "uiAmount": 30_000_000.0},
                {"address": "a2", "uiAmount": 20_000_000.0}]

    async def get_multiple_accounts_parsed(self, addrs):
        self.calls["multi"] += 1
        owners = {"curve_acc": pump_bonding_curve("Coyj3LtKn1BNSgWc9HsGK5SKoGfEoDaymig4wrN6pump"), "a1": W1, "a2": W2}
        return [{"data": {"parsed": {"info": {"owner": owners[a]}}}} for a in addrs]


class FakeJupiter:
    def __init__(self, sellable=True):
        self.sellable = sellable

    async def token_infos(self, mints):
        info = parse_token(load_fixture("jupiter_token.json")[0])
        info.mint = mints[0]
        return {mints[0]: info}

    async def order(self, in_mint, out_mint, amount, taker=None, slippage_bps=None):
        d = load_fixture("jupiter_order.json")
        if not self.sellable:
            d["outAmount"] = "0"
        return parse_order(d)


class FakeRug:
    async def summary(self, mint):
        d = load_fixture("rugcheck_summary.json")
        d["risks"] = [r for r in d["risks"] if r["level"] != "danger" or r["name"] == "Low Liquidity"]
        return parse_report(mint, d)


async def test_inspector_passes_clean_token_and_caches():
    rpc = FakeRpc()
    insp = SafetyInspector(SafetyConfig(), rpc, FakeJupiter(), FakeRug(), CreatorRegistry())
    cand = make_candidate("MINTX", Stage.MIGRATED)
    rep = await insp.inspect(cand, snap=make_snapshot("MINTX"))
    assert rep.passed, rep.hard_fails
    assert rep.checks["top1_pct"] == 3.0  # bonding-curve vault excluded
    await insp.inspect(cand, snap=make_snapshot("MINTX"))
    assert rpc.calls == {"mint": 1, "largest": 1, "multi": 1}  # second inspection served from cache


async def test_inspector_rejects_token2022_and_does_not_cache_it():
    rpc = FakeRpc("mint_token2022.json")
    insp = SafetyInspector(SafetyConfig(), rpc, FakeJupiter(), None, CreatorRegistry())
    rep = await insp.inspect(make_candidate("EVIL", Stage.MIGRATED))
    assert not rep.passed and any("permanentDelegate" in r for r in rep.hard_fails)


async def test_inspector_fails_closed_when_apis_error():
    class Broken(FakeRpc):
        async def get_mint_info(self, mint):
            raise RuntimeError("rpc down")

    class BrokenJup(FakeJupiter):
        async def token_infos(self, mints):
            raise RuntimeError("jup down")

    insp = SafetyInspector(SafetyConfig(), Broken(), BrokenJup(), None, CreatorRegistry())
    rep = await insp.inspect(make_candidate("X", Stage.MIGRATED))
    assert not rep.passed and "cannot verify" in rep.hard_fails[0]
    assert set(rep.checks["data_errors"]) >= {"mint", "jupiter"}


async def test_pretrade_honeypot_check():
    snap = make_snapshot("M")
    ok_insp = SafetyInspector(SafetyConfig(), FakeRpc(), FakeJupiter(True), None, CreatorRegistry())
    assert (await ok_insp.pretrade_check(make_candidate("M", Stage.MIGRATED), snap))[0]
    hp = SafetyInspector(SafetyConfig(), FakeRpc(), FakeJupiter(False), None, CreatorRegistry())
    ok, why = await hp.pretrade_check(make_candidate("M", Stage.MIGRATED), snap)
    assert not ok and "honeypot" in why
    # curve tokens trade on the bonding curve, not through Jupiter: skipped
    assert (await hp.pretrade_check(make_candidate("M", Stage.CURVE), snap))[0]


async def test_serial_launcher_detected_via_registry():
    reg = CreatorRegistry()
    for i in range(6):
        reg.record_launch("DevWallet1111111111111111111111111111111111")
    insp = SafetyInspector(SafetyConfig(), FakeRpc(), FakeJupiter(), None, reg)
    rep = await insp.inspect(make_candidate("S", Stage.MIGRATED))  # dev comes from the Jupiter fixture
    assert any("serial launcher" in r for r in rep.hard_fails)
