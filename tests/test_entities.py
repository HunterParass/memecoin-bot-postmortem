"""#61 entity-linked holders: supply split across wallets that one source funded."""

from solders.keypair import Keypair

from memebot.analysis.entities import FunderTracer, group_holders
from memebot.analysis.flow import CreatorRegistry
from memebot.analysis.reputation import ReputationDB
from memebot.analysis.safety import SafetyInspector
from memebot.config import SafetyConfig
from memebot.models import Stage
from memebot.portfolio.store import Store

from .conftest import make_candidate, make_snapshot
from .test_inspector import FakeJupiter, FakeRpc


def w():
    return str(Keypair().pubkey())


def test_group_holders_merges_shared_funders_and_creator_links():
    a, b, c, d, e, creator, team, exch = (w() for _ in range(8))
    top = [(a, 6.0), (b, 5.0), (c, 4.0), (d, 3.0), (e, 2.0)]
    funders = {a: team, b: team, c: exch, d: exch, e: creator}
    ent = group_holders(top, funders, creator=creator, public={exch})
    assert ent.largest_entity_pct == 11.0            # a+b share a funder
    assert ent.linked_pct == 11.0                    # c+d only share an exchange: not linked
    assert ent.creator_linked_pct == 2.0             # e was funded by the creator
    chain = group_holders([(a, 5.0), (b, 5.0)], {b: a})   # b was funded by a (another top holder)
    assert chain.largest_entity_pct == 10.0
    solo = group_holders(top, {})
    assert solo.linked_pct == 0 and solo.untraced == 5


class TraceRpc:
    """Wallet -> first funder, served as signatures + a parsed transfer transaction."""

    def __init__(self, funders, busy=()):
        self.funders = funders
        self.busy = set(busy)
        self.trace_calls = 0

    async def get_signatures(self, wallet, limit=1000):
        self.trace_calls += 1
        if wallet in self.busy:
            return [{"signature": f"s{i}"} for i in range(1000)]
        return [{"signature": f"new-{wallet}"}, {"signature": f"first-{wallet}"}]

    async def call(self, method, params):
        self.trace_calls += 1
        wallet = params[0].removeprefix("first-")
        src = self.funders.get(wallet)
        ix = [{"parsed": {"type": "transfer", "info": {"source": src, "destination": wallet, "lamports": 1}}}] if src else []
        return {"transaction": {"message": {"instructions": ix}}, "meta": {}}


async def test_tracer_caches_forever_and_skips_busy_wallets():
    store = Store(":memory:")
    a, b, old, f = w(), w(), w(), w()
    rpc = TraceRpc({a: f, b: f}, busy={old})
    tr = FunderTracer(store, rpc, public_funder_min=3)
    got = await tr.funders([a, b, old])
    assert got[a] == f and got[b] == f and got[old] == ""
    n = rpc.trace_calls
    assert (await tr.funders([a, b, old])) == got and rpc.trace_calls == n     # served from the cache
    assert not tr.is_public(f)
    others = [w() for _ in range(2)]
    rpc.funders.update({o: f for o in others})
    await tr.funders(others)
    assert tr.is_public(f)                                                # funded 4 wallets now


class HolderRpc(FakeRpc, TraceRpc):
    def __init__(self, owners, funders):
        FakeRpc.__init__(self)
        TraceRpc.__init__(self, funders)
        self.owners = owners

    async def get_largest_accounts(self, mint):
        return [{"address": f"acc{i}", "uiAmount": amt} for i, (_, amt) in enumerate(self.owners)]

    async def get_multiple_accounts_parsed(self, addrs):
        m = {f"acc{i}": o for i, (o, _) in enumerate(self.owners)}
        return [{"data": {"parsed": {"info": {"owner": m[x]}}}} for x in addrs]


async def test_pretrade_rejects_a_hidden_single_holder():
    team = w()
    wallets = [w() for _ in range(4)]
    owners = [(x, 40_000_000.0) for x in wallets]                         # 4 wallets x 4% each
    rpc = HolderRpc(owners, {x: team for x in wallets})
    store = Store(":memory:")
    insp = SafetyInspector(SafetyConfig(), rpc, FakeJupiter(True), None, CreatorRegistry(), ReputationDB(store, rpc))
    cand = make_candidate("MINTX", Stage.MIGRATED)
    ok, why = await insp.pretrade_check(cand, make_snapshot("MINTX"), 0.1)
    assert not ok and "4 wallets with one funder hold 16.0%" in why
    # the same wallets with different funders are fine
    rpc2 = HolderRpc(owners, {x: w() for x in wallets})
    insp2 = SafetyInspector(SafetyConfig(), rpc2, FakeJupiter(True), None, CreatorRegistry(), ReputationDB(Store(":memory:"), rpc2))
    assert (await insp2.pretrade_check(cand, make_snapshot("MINTX"), 0.1))[0]
    off = SafetyInspector(SafetyConfig(check_linked_holders=False), rpc, FakeJupiter(True), None, CreatorRegistry(),
                          ReputationDB(Store(":memory:"), rpc))
    assert off.tracer is None and (await off.pretrade_check(cand, make_snapshot("MINTX"), 0.1))[0]


class FakePumpFun:
    def __init__(self, coins):
        self.coins = coins
        self.calls = 0

    async def creator_history(self, creator, exclude_mint=None):
        from memebot.data.pumpfun import CreatorHistory

        self.calls += 1
        if self.coins is None:
            raise RuntimeError("pump.fun rate limited")
        others = [c for c in self.coins if c["mint"] != exclude_mint]
        return CreatorHistory(len(others), sum(c["complete"] for c in others))


async def test_creator_history_rejects_serial_launchers_and_never_blocks_on_errors():
    def inspector(coins):
        rpc = HolderRpc([(w(), 1_000_000.0)], {})
        return SafetyInspector(SafetyConfig(check_linked_holders=False), rpc, FakeJupiter(True), None,
                               CreatorRegistry(), ReputationDB(Store(":memory:"), rpc), pumpfun=FakePumpFun(coins))

    cand = make_candidate("MINTX", Stage.MIGRATED)
    cand.creator = w()
    serial = [{"mint": f"m{i}", "complete": i == 0} for i in range(25)]
    rep = await inspector(serial).inspect(cand, make_snapshot("MINTX"))
    assert not rep.passed and any("serial launcher: 25" in f for f in rep.hard_fails)
    dead = [{"mint": f"m{i}", "complete": False} for i in range(6)]
    rep = await inspector(dead).inspect(cand, make_snapshot("MINTX"))
    assert any("never graduated" in f for f in rep.hard_fails)
    good = [{"mint": "MINTX", "complete": True}, {"mint": "older", "complete": True}]
    rep = await inspector(good).inspect(cand, make_snapshot("MINTX"))
    assert rep.checks["creator_history_launches"] == 1 and not any("launch" in f for f in rep.hard_fails)
    broken = inspector(None)
    rep = await broken.inspect(cand, make_snapshot("MINTX"))
    assert "creator_history_launches" not in rep.checks          # a failed lookup never rejects
    curve = make_candidate("CURVEX", Stage.CURVE)
    curve.creator = cand.creator
    insp = inspector(serial)
    await insp.inspect(curve, make_snapshot("CURVEX"))
    assert insp.pumpfun.calls == 0                                # not looked up for curve launches
