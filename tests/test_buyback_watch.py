"""The BOOST buyback monitor (memebot/strategy/buyback_watch.py): on-chain reads through a fake RPC, no network."""

import base64
import struct

from solders.keypair import Keypair

from memebot.constants import PUMP_AMM_PROGRAM, SOL_MINT, TOKEN_PROGRAM
from memebot.data.pool_price import bonding_curve_address, canonical_pool
from memebot.portfolio.store import Store
from memebot.strategy import buyback_watch as bw

NOW = 1_792_980_000.0
AUTH = bw.REF_AUTHORITY
FUND = 17_584_505_288   # lamports in every boost vault on Oct 26


def _b64(raw: bytes) -> dict:
    return [base64.b64encode(raw).decode(), "base64"]


def pool_account(quote_vault: str, mayhem: bool = False, sol: bool = True, virtual: int = FUND) -> dict:
    from solders.pubkey import Pubkey

    raw = bytearray(301)
    raw[75:107] = bytes(Pubkey.from_string(SOL_MINT if sol else str(Keypair().pubkey())))
    raw[171:203] = bytes(Pubkey.from_string(quote_vault))
    raw[243] = int(mayhem)
    raw[245:261] = virtual.to_bytes(16, "little", signed=True)
    return {"owner": PUMP_AMM_PROGRAM, "data": _b64(bytes(raw))}


def vault_account(amount: int) -> dict:
    raw = bytearray(165)
    struct.pack_into("<Q", raw, 64, amount)
    return {"owner": TOKEN_PROGRAM, "data": _b64(bytes(raw))}


def tx(signer: str, balances: dict[str, tuple[int | None, int | None]]) -> dict:
    """A getTransaction answer with these accounts' (pre, post) token balances (None: the account isn't there)."""
    keys = [signer] + list(balances)
    pre = [{"accountIndex": i + 1, "uiTokenAmount": {"amount": str(a)}} for i, (a, _) in enumerate(balances.values())
           if a is not None]
    post = [{"accountIndex": i + 1, "uiTokenAmount": {"amount": str(b)}} for i, (_, b) in enumerate(balances.values())
            if b is not None]
    return {"transaction": {"message": {"accountKeys": keys}},
            "meta": {"preTokenBalances": pre, "postTokenBalances": post, "loadedAddresses": {"writable": [],
                                                                                            "readonly": []}}}


class Chain:
    """Coins as the RPC would show them: the pool, the boost vault, its transactions and their token balances."""

    def __init__(self) -> None:
        self.accounts: dict[str, dict | None] = {}
        self.sigs: dict[str, list[dict]] = {}
        self.txs: dict[str, dict] = {}
        self.curves: dict[str, int] = {}   # Nov 8: a coin's curve signatures before its migration (farmed: few)
        self.calls: list[str] = []
        self.fail = False

    def coin(self, t0: float, fund: int = FUND, buys: int = 29, first_s: int = 3, gap_s: int = 12, mayhem=False,
             sol=True, pool=True, retries: int = 1, signer: str = AUTH, spend: int | None = None,
             left: int = 0, gaps: list[int] | None = None, sizes: list[int] | None = None,
             curve_sigs: int = 1000) -> str:
        """A graduation at t0 whose vault was funded with `fund` and bought `buys` times; `spend` (default all of
        it) went into the pool, `left` stays in an open vault. Other wallets retry the migration `retries` times.
        Nov 8: `gaps` sets each gap between buys (default gap_s), `sizes` each buy's lamports (default even), and
        `curve_sigs` how many transactions the coin's curve had before the migration (a farmed coin: a handful)."""
        mint = str(Keypair().pubkey())
        p = canonical_pool(mint)
        vault, qv = bw.boost_vault(p), str(Keypair().pubkey())
        self.accounts[p] = pool_account(qv, mayhem, sol, fund) if pool else None
        self.accounts[vault] = vault_account(left) if left else None
        self.curves[bonding_curve_address(mint)] = curve_sigs
        if not pool or not sol:
            return mint
        sigs = [{"signature": f"{mint}-mig", "slot": 1000, "blockTime": t0, "err": None}]
        self.txs[f"{mint}-mig"] = tx("MIGRATOR", {vault: (None, fund if fund else None), qv: (0, 85_000_000_000)})
        for r in range(retries):   # other wallets' migrations, a second in
            sigs.append({"signature": f"{mint}-retry{r}", "slot": 1002 + r, "blockTime": t0 + 1, "err": None})
        if mayhem or not fund:
            self.sigs[vault] = sigs if not mayhem else sigs[:1]
            return mint
        spend = fund - left if spend is None else spend
        gaps = gaps or [gap_s] * (buys - 1)
        times = [first_s]
        for g in gaps[:buys - 1]:
            times.append(times[-1] + g)
        if sizes is None:
            sizes = [spend // buys] * (buys - 1)
            sizes.append(spend - (spend // buys) * (buys - 1))   # the last buy spends the rest; `left` is refunded
        held = fund
        for i in range(buys):
            sigs.append({"signature": f"{mint}-buy{i}", "slot": 1010 + 50 * i, "blockTime": t0 + times[i],
                         "err": None})
            after = (left or None) if i == buys - 1 else held - sizes[i]
            self.txs[f"{mint}-buy{i}"] = tx(signer, {vault: (held, after),
                                                    qv: (100_000_000_000, 100_000_000_000 + sizes[i])})
            held -= sizes[i]
        self.sigs[vault] = sigs
        return mint

    async def call(self, method, params):
        self.calls.append(method)
        if self.fail:
            raise RuntimeError("rpc down")
        if method == "getSignaturesForAddress":   # the curve before the migration (the farmed check)
            n = min(self.curves.get(params[0], 0), params[1].get("limit", 1000))
            return [{"signature": f"c{i}", "slot": 900 + i, "blockTime": 1.0, "err": None} for i in range(n)]
        assert method == "getMultipleAccounts"
        return {"value": [self.accounts.get(a) for a in params[0]]}

    async def get_signatures(self, address, limit=100):
        self.calls.append("getSignaturesForAddress")
        return list(reversed(self.sigs.get(address, [])))   # newest first, as the RPC answers

    async def get_transaction(self, sig):
        self.calls.append("getTransaction")
        return self.txs.get(sig) or tx("x", {})


class Notifier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send(self, kind, text):
        self.sent.append((kind, text))


def test_the_boost_vault_is_the_live_one():
    # a live pool and its vault (Oct 26, the vault's first transaction funded it with 17.584505827 SOL)
    pool = "AH99opgYkANBuSSvqQXsucfRwWGfuM37p4GKS67u5rEB"
    assert bw.boost_vault(pool) == "DwMUn6kgoJ1UBMVjUhkgt8g58qU8owf1NHiTHtCbe5bh"


def test_the_agent_rhythm_skips_the_migration_retries():
    # retries at 0-1 s, buys every 12 s from 2 s with a missed turn (24 s), two transactions in one second mid-way
    times = [0, 1, 2, 14, 26, 50, 62, 62, 74]
    assert bw.agent_rhythm(times) == [2, 14, 26, 50, 62, 74]
    assert bw.agent_rhythm([]) == [] and bw.agent_rhythm([5]) == [5]
    assert bw.agent_rhythm([0, 100, 112]) == [100, 112]   # a pause over a minute ends the run


async def test_a_probe_reads_a_boosted_coin_in_five_requests():
    chain = Chain()
    mint = chain.coin(NOW - 900, retries=2)
    got = (await bw.probe(chain, [mint], NOW))[mint]
    assert got["state"] == "boosted" and got["buys"] == 29 and got["other_txs"] == 2
    assert got["first_s"] == 3 and got["last_s"] == 3 + 12 * 28 and got["gap_s"] == 12
    assert got["funded_sol"] == got["spent_sol"] == round(FUND / 1e9, 6) and got["authority"] == AUTH
    assert got["boost_sol"] == round(FUND / 1e9, 6) and not got["running"] and got["left_sol"] == 0
    # the migration, the last buy and (Nov 8) the first buy at or after 294 s
    assert chain.calls == ["getMultipleAccounts", "getSignaturesForAddress"] + ["getTransaction"] * 3
    assert got["gap_spread_s"] == 0 and abs(got["left_at_sale_sol"] - 4 * (FUND // 29) / 1e9) < 1e-3


async def test_a_probe_tells_mayhem_unboosted_and_missing_pools_apart():
    chain = Chain()
    mayhem, usdc, gone, unfunded = (chain.coin(NOW - 900, mayhem=True), chain.coin(NOW - 900, sol=False),
                                    chain.coin(NOW - 900, pool=False), chain.coin(NOW - 900, fund=0))
    short = chain.coin(NOW - 900, spend=9_000_000_000, left=0)   # the agent spent only 9 SOL of the 17.58
    got = await bw.probe(chain, [mayhem, usdc, gone, unfunded, short], NOW)
    assert got[mayhem]["state"] == "ineligible" and got[mayhem]["mayhem"]
    assert got[usdc]["state"] == "ineligible" and not got[usdc]["quote_sol"]
    assert got[gone]["state"] == "no_pool" and got[unfunded]["state"] == "unboosted"
    assert got[short]["spent_sol"] == 9.0 and got[short]["funded_sol"] == round(FUND / 1e9, 6)
    # Mayhem, other quotes and missing pools cost no more than the one shared read; the unboosted coin's curve is
    # read once more (farmed or not, Nov 8)
    assert chain.calls.count("getMultipleAccounts") == 1 and chain.calls.count("getSignaturesForAddress") == 3
    assert got[unfunded]["farmed"] is False


async def test_a_running_buyback_is_read_again_later_and_a_dead_rpc_gives_up():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    mint = chain.coin(NOW - 700, first_s=3, buys=29, gap_s=24, left=5_000_000_000)   # slower: still buying
    store.graduate_put(mint, NOW - 700, {"pool": "pump-amm"})
    w = bw.BuybackWatch(store, chain, per_hour=60)
    assert await w.once(NOW, set(), note) == 0 and not store.buyback_rows(0)
    assert chain.calls.count("getTransaction") == 0          # its transactions wait for the end
    assert await w.once(NOW + 60, set(), note) == 0           # not due again yet
    chain.accounts[bw.boost_vault(canonical_pool(mint))] = None   # done: the last buy closed the vault
    assert await w.once(NOW + bw.RETRY_S, set(), note) == 1
    (row,) = store.buyback_rows(0)
    assert row["state"] == "boosted" and row["gap_s"] == 24 and row["tries"] == 2
    dead = Chain()
    m2 = dead.coin(NOW - 700)
    store.graduate_put(m2, NOW - 700, {"pool": "pump-amm"})
    dead.fail = True
    w = bw.BuybackWatch(store, dead, per_hour=3600)
    for k in range(bw.TRIES):
        await w.once(NOW + k * bw.RETRY_S, set(), note)
    assert [r["state"] for r in store.buyback_rows(0) if r["mint"] == m2] == ["unreadable"]


async def test_own_coins_come_first_and_others_are_spread_out():
    store, chain = Store(":memory:"), Chain()
    others = [chain.coin(NOW - 3000 + i) for i in range(5)]
    mine = chain.coin(NOW - 4000)
    for m in others + [mine]:
        store.graduate_put(m, chain.sigs[bw.boost_vault(canonical_pool(m))][0]["blockTime"], {"pool": "pump-amm"})
    store.graduate_put("TOO_NEW", NOW - 60, {"pool": "pump-amm"})
    store.graduate_put("TOO_OLD", NOW - bw.LOOKBACK_S - 60, {"pool": "pump-amm"})
    w = bw.BuybackWatch(store, chain, per_hour=12)
    assert await w.once(NOW, {mine}, Notifier()) == 2
    got = {r["mint"]: r for r in store.buyback_rows(0)}
    assert got[mine]["own"] and got[others[-1]]["state"] == "boosted"   # the newest other
    assert await w.once(NOW + 60, {mine}, Notifier()) == 0                # the next other comes 5 min later
    assert await w.once(NOW + 300, {mine}, Notifier()) == 1
    assert "TOO_NEW" not in {r["mint"] for r in store.buyback_rows(0)}


async def _feed(store, w, chain, note, t, n, **kw):
    """n graduations, one every 3 min from t, each read when due; returns the time after them."""
    for _ in range(n):
        m = chain.coin(t, **kw)
        store.graduate_put(m, t, {"pool": "pump-amm"})
        t += 180
        await w.once(t + bw.PROBE_AFTER_S, set(), note)
    return t


async def test_a_smaller_buyback_alerts_once_and_says_when_it_is_back():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    store.kv_set("pumpswap_config", {"boost_enabled": True, "buyback_bps": 5000, "boost_authority": AUTH})
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 60)
    assert len(store.buyback_rows(0)) == 60 and not note.sent    # a normal day: nothing to say
    t = await _feed(store, w, chain, note, t, 11, fund=9_000_000_000, buys=15, gap_s=23)
    assert not note.sent                                             # 11 of 20 changed: not yet
    t = await _feed(store, w, chain, note, t, 1, fund=9_000_000_000, buys=15, gap_s=23)
    assert len(note.sent) == 1 and note.sent[0][0] == "error"
    msg = note.sent[0][1]
    assert "SOL bought per coin fell from 17.58 SOL to" in msg and "(12 of the last 20 coins under 16.71 SOL)" in msg
    assert "buys per coin fell from 29" in msg and "Nothing in the trading changes" in msg
    t = await _feed(store, w, chain, note, t, 5, fund=9_000_000_000, buys=15, gap_s=23)
    assert len(note.sent) == 1                                       # said once
    line, changes = bw.summary(store, t + 1000)
    assert changes and "SOL bought per coin fell" in changes[0]
    assert any("CHANGED" in x for x in bw.report_lines(store, t + 1000))
    assert any(ok is False and "BOOST buyback changed" in text for ok, text in bw.doctor_lines(store, t + 1000))
    t = await _feed(store, w, chain, note, t, 20)                    # back to normal
    assert len(note.sent) == 2 and note.sent[1][0] == "status" and "back inside its usual range" in note.sent[1][1]
    assert not bw.summary(store, t + 1000)[1]


async def test_fewer_coins_boosted_or_another_signer_alert_too():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 40)
    for i in range(20):   # pump.fun boosts only half the coins now
        t = await _feed(store, w, chain, note, t, 1, fund=FUND if i % 2 else 0)
    assert len(note.sent) == 1 and "SOL graduations boosted fell from 100% to 65%" in note.sent[0][1]
    store2, chain2, note2 = Store(":memory:"), Chain(), Notifier()
    w2 = bw.BuybackWatch(store2, chain2, per_hour=3600)
    t = await _feed(store2, w2, chain2, note2, NOW, 20, signer="NEWSIGNER")
    assert "buys signed by the config's boost authority fell from 100% to 0%" in note2.sent[0][1]


async def test_a_rotated_authority_the_config_names_is_not_a_change():
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    store.kv_set("pumpswap_config", {"boost_enabled": True, "boost_authority": AUTH})
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 30)
    store.kv_set("pumpswap_config", {"boost_enabled": True, "boost_authority": "NEWAUTH"})   # the hourly read saw it
    await _feed(store, w, chain, note, t, 25, signer="NEWAUTH")
    assert not note.sent   # engine.boost_watch_once already said the authority changed


async def test_the_rules_hold_on_noisy_normal_coins():
    """Oct 26's spread (research/BOOST_MONITOR_OCT26.md): 28-31 buys, the last at 325-362 s, a first buy now and then
    late, a retry or two; 200 coins of it raise nothing."""
    import random

    rnd = random.Random(7)
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = NOW - 2 * 86400
    for _ in range(200):
        kw = {"buys": rnd.choice([28, 29, 29, 30, 30, 30, 31]), "first_s": rnd.choice([2, 3, 5, 7, 13, 17]),
              "retries": rnd.choice([0, 1, 1, 2, 3])}
        if rnd.random() < 0.3:
            kw = {"mayhem": True}
        t = await _feed(store, w, chain, note, t, 1, **kw)
    assert not note.sent


async def test_the_engine_reads_its_own_coins_and_never_touches_trading():
    from tests.test_boost import NOW as BNOW
    from tests.test_boost import boost_engine

    eng = boost_engine([10.0] * 20)
    note, chain = Notifier(), Chain()
    eng.notifier = note
    assert await eng.buyback_watch_once() == 0                      # not set up
    eng.buyback_watch = bw.BuybackWatch(eng.store, chain, per_hour=0)
    mine = chain.coin(BNOW - 900)
    eng.store.graduate_put(mine, BNOW - 900, {"pool": "pump-amm"})
    eng.store.graduate_put(chain.coin(BNOW - 900), BNOW - 900, {"pool": "pump-amm"})
    eng.shadow.trades[0].mint = mine
    assert await eng.buyback_watch_once() == 1                      # per_hour 0: the bot's own coins only
    assert [r["own"] for r in eng.store.buyback_rows(0)] == [True]
    eng.store.kv_set(bw.KV_KEY, {"alerts": {"spent_sol": {"since": BNOW, "side": "low", "text": "x"}}})
    assert eng._boost_can_buy(BNOW)[0] and not eng.boost_switched_off   # an alert never changes the trading
    eng.offline_since = BNOW
    assert await eng.buyback_watch_once() == 0


async def test_a_newly_decoded_config_field_is_not_a_change_but_a_new_authority_is():
    from tests.test_boost import _global_config, boost_engine

    eng = boost_engine([10.0] * 20)
    note = Notifier()

    class Rpc:
        raw = _global_config(True)

        async def call(self, method, params):
            return {"value": {"data": [base64.b64encode(self.raw).decode(), "base64"]}}

    class Pools:
        rpc = Rpc()

    eng.notifier, eng.pool_prices = note, Pools()
    # the journal of a bot from before Oct 26 knows no authority
    eng.store.kv_set("pumpswap_config", {"lp_fee_bps": 20, "protocol_fee_bps": 5, "coin_creator_fee_bps": 5,
                                         "buyback_bps": 5000, "boost_enabled": True})
    assert await eng.boost_watch_once() is False and not note.sent
    assert eng.store.kv_get("pumpswap_config")["boost_authority"] == "11111111111111111111111111111111"
    from solders.pubkey import Pubkey

    raw = bytearray(Rpc.raw)
    raw[907:939] = bytes(Pubkey.from_string(AUTH))
    Pools.rpc.raw = bytes(raw)
    assert await eng.boost_watch_once() is True
    assert len(note.sent) == 1 and f"boost_authority 11111111111111111111111111111111 -> {AUTH}" in note.sent[0][1]
    assert eng._boost_can_buy(1_790_000_000.0)[0]   # a new signer alerts; only the switch pauses buys


def test_report_and_doctor_before_anything_was_read():
    store = Store(":memory:")
    assert "nothing read yet" in bw.report_lines(store, NOW)[0]
    assert bw.doctor_lines(store, NOW) == [(None, bw.doctor_lines(store, NOW)[0][1])]
    store.kv_set("pumpswap_config", {"boost_enabled": False, "buyback_bps": 5000, "boost_authority": AUTH})
    assert bw.doctor_lines(store, NOW)[0][0] is False and "OFF" in bw.report_lines(store, NOW)[-1]


async def test_a_buyback_ending_before_312_s_alerts_on_a_fixed_line():
    """Nov 6 (research/LAUNCHPADS_NOV06.md): pump.fun retimed the agent on Nov 4 (last buy ~339 s -> ~327 s), inside
    the band that follows the baseline. A fixed line under the bot's sale window (294-306 s) alerts on 5 of 20."""
    store, chain, note = Store(":memory:"), Chain(), Notifier()
    store.kv_set("pumpswap_config", {"boost_enabled": True, "buyback_bps": 5000, "boost_authority": AUTH})
    w = bw.BuybackWatch(store, chain, per_hour=3600)
    t = await _feed(store, w, chain, note, NOW - 86400, 60)          # last buy at 3 + 28 x 12 = 339 s
    t = await _feed(store, w, chain, note, t, 4, gap_s=11)           # 3 + 28 x 11 = 311 s: 4 of 20 under 312 s
    assert not note.sent
    t = await _feed(store, w, chain, note, t, 1, gap_s=11)
    assert len(note.sent) == 1 and note.sent[0][0] == "error"
    msg = note.sent[0][1]
    assert "last buy after graduation came before 312 s on 5 of the last 20 coins" in msg and "294 s" in msg
    assert "seconds between buys" not in msg                         # 11 s is still inside that band
    assert any(ok is False and "came before 312 s" in text for ok, text in bw.doctor_lines(store, t + 1000))
    t = await _feed(store, w, chain, note, t, 20)                    # back to 339 s
    assert len(note.sent) == 2 and "back inside its usual range" in note.sent[1][1] and "under 312 s" in note.sent[1][1]
