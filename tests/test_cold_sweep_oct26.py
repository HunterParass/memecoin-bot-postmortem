"""The cold sweep (Ideas #32; Oct 26, round 4; research/COLD_SWEEP_OCT26.md): the bankroll above cold_sweep.keep_sol,
and the vault's USDC, leave the trading wallet for the owner's cold address in one transfer checked before signing.
Fakes only: a node that runs transfers on its own ledger, throwaway keypairs, nothing on the network."""

import argparse
import asyncio
import base64
import io
import os
from pathlib import Path

import pytest
from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from memebot.config import Config, ExecutionConfig, load_config, setting_problem
from memebot.constants import ASSOCIATED_TOKEN_PROGRAM, TOKEN_PROGRAM, USDC_MINT
from memebot.engine import Engine
from memebot.execution import cold_sweep as cs
from memebot.execution.accounts import TokenAccount
from memebot.execution.live import LiveExecutor
from memebot.execution.paper import PaperExecutor
from memebot.execution.route_build import COMPUTE_BUDGET, SYSTEM_PROGRAM
from memebot.execution.wallet import Wallet
from memebot.notify.base import Notifier
from memebot.portfolio.store import Store
from memebot.utils.clock import SimClock

BH = str(Hash.default())
NOW = 1_790_000_000.0
DAY = 86_400.0
LAMPORTS = 1_000_000_000


@pytest.fixture(autouse=True)
def no_real_home(monkeypatch, tmp_path):
    """Never the owner's real ~/.memebot: every pin in these tests lives in a throwaway folder."""
    monkeypatch.setattr(cs, "PIN_PATH", tmp_path / "home" / ".memebot" / "cold_address.json")
    monkeypatch.setattr(LiveExecutor, "poll_s", 0.0)
    monkeypatch.setattr(LiveExecutor, "expiry_wait_s", 0.2)


def addr() -> str:
    return str(Keypair().pubkey())


def token_data(owner: str, mint: str, raw: int) -> dict:
    data = bytes(Pubkey.from_string(mint)) + bytes(Pubkey.from_string(owner)) + raw.to_bytes(8, "little") + bytes(93)
    return {"lamports": 2_039_280, "data": [base64.b64encode(data).decode(), "base64"]}


class Chain:
    """A node with its own ledger: it runs System transfers, idempotent token-account creates and TransferChecked
    (a copy for a simulation, the ledger itself for a send) and charges the base and priority fees."""

    def __init__(self, lamports: dict[str, int], tokens: dict[str, tuple[str, str, int]] | None = None) -> None:
        self.lamports = dict(lamports)
        self.tokens = dict(tokens or {})   # token account -> (owner, mint, raw)
        self.sent: list[str] = []
        self.fees: dict[str, int] = {}
        self.landing = True                # False: sends vanish
        self.history_fails = False         # the last look in the node's history errors (outcome unknown)
        self.tamper = None                 # changes what a simulation answers
        self.stale = False                 # the same blockhash every time

    def _run(self, b64: str, lam: dict, tok: dict) -> int:
        msg = VersionedTransaction.from_bytes(base64.b64decode(b64)).message
        keys = [str(k) for k in msg.account_keys]
        limit, price = 200_000, 0
        for ix in msg.instructions:
            prog, accs, d = keys[ix.program_id_index], [keys[i] for i in ix.accounts], bytes(ix.data)
            if prog == COMPUTE_BUDGET:
                limit = int.from_bytes(d[1:5], "little") if d[0] == 2 else limit
                price = int.from_bytes(d[1:9], "little") if d[0] == 3 else price
            elif prog == SYSTEM_PROGRAM:
                n = int.from_bytes(d[4:12], "little")
                lam[accs[0]] -= n
                lam[accs[1]] = lam.get(accs[1], 0) + n
            elif prog == ASSOCIATED_TOKEN_PROGRAM and accs[1] not in tok:
                tok[accs[1]] = (accs[2], accs[3], 0)
                lam[keys[0]] -= 2_039_280
            elif prog == TOKEN_PROGRAM:
                n = int.from_bytes(d[1:9], "little")
                o, m, raw = tok[accs[0]]
                tok[accs[0]] = (o, m, raw - n)
                o2, m2, raw2 = tok[accs[2]]
                tok[accs[2]] = (o2, m2, raw2 + n)
        fee = 5_000 + limit * price // 1_000_000
        lam[keys[0]] -= fee
        return fee

    async def simulate_transaction(self, b64, watch=None):
        lam, tok = dict(self.lamports), dict(self.tokens)
        self._run(b64, lam, tok)
        accounts = [token_data(*tok[a][:2], tok[a][2]) if a in tok else ({"lamports": lam[a]} if a in lam else None)
                    for a in watch or []]
        value = {"err": None, "accounts": accounts, "unitsConsumed": 450}
        return {"value": self.tamper(value) if self.tamper else value}

    async def send_transaction(self, b64, skip_preflight=True):
        sig = str(VersionedTransaction.from_bytes(base64.b64decode(b64)).signatures[0])
        if sig not in self.fees and self.landing:
            self.sent.append(b64)
            self.fees[sig] = self._run(b64, self.lamports, self.tokens)
        return sig

    async def signature_status(self, sig, search_history=False):
        if search_history and self.history_fails:
            raise RuntimeError("node unavailable")
        return {"confirmationStatus": "confirmed", "err": None, "slot": 7} if sig in self.fees else None

    async def get_transaction(self, sig):
        return {"slot": 7, "meta": {"err": None, "fee": self.fees[sig]}} if sig in self.fees else None

    async def get_balance_sol(self, owner):
        return self.lamports.get(owner, 0) / LAMPORTS

    async def get_latest_blockhash(self):
        self.hashes = getattr(self, "hashes", 0) + 1   # a new one each time, as the chain moves on
        return BH if self.stale else str(Hash(self.hashes.to_bytes(32, "little")))

    async def get_token_accounts(self, owner):
        return [TokenAccount(address=a, mint=m, program=TOKEN_PROGRAM, amount=raw, decimals=6, state="initialized",
                             lamports=2_039_280) for a, (o, m, raw) in self.tokens.items() if o == owner]


class Inbox(Notifier):
    def __init__(self) -> None:
        super().__init__()
        self.msgs: list[tuple[str, str]] = []

    async def send(self, kind, text):
        self.msgs.append((kind, text))


def sweep_cfg(**kw):
    c = Config().cold_sweep
    c.enabled = True
    for k, v in kw.items():
        setattr(c, k, v)
    return c


def live(chain: Chain, kp: Keypair) -> LiveExecutor:
    ex = LiveExecutor(ExecutionConfig(confirm_timeout_s=0.1), Wallet(kp), chain, None, None)
    ex.rows = []
    ex.on_attempt = ex.rows.append
    return ex


def pinned(path: Path, address: str) -> Path:
    cs.write_pin(address, path, NOW - DAY)
    return path


# ---- the guard ----------------------------------------------------------------------------------------------------

def test_a_plain_sweep_passes_and_anything_else_is_refused_before_signing():
    me, cold, thief = addr(), addr(), addr()
    cs.check_transfer(cs.sol_transfer(me, cold, 840_000_000, BH, 0.0001), me, cold, 840_000_000)
    with pytest.raises(cs.UnsafeTransfer, match="not to the pinned"):       # a tampered destination
        cs.check_transfer(cs.sol_transfer(me, thief, 840_000_000, BH, 0.0001), me, cold, 840_000_000)
    with pytest.raises(cs.UnsafeTransfer, match="sweep computed"):          # more than the computed excess
        cs.check_transfer(cs.sol_transfer(me, cold, 5_000_000_000, BH, 0.0001), me, cold, 840_000_000)
    with pytest.raises(cs.UnsafeTransfer, match="priority fee"):            # a fee that drains the wallet
        cs.check_transfer(cs.sol_transfer(me, cold, 840_000_000, BH, 0.5), me, cold, 840_000_000)
    two = MessageV0.try_compile(Pubkey.from_string(me), [
        transfer(TransferParams(from_pubkey=Pubkey.from_string(me), to_pubkey=Pubkey.from_string(cold),
                                lamports=840_000_000)),
        transfer(TransferParams(from_pubkey=Pubkey.from_string(me), to_pubkey=Pubkey.from_string(thief), lamports=1))],
        [], Hash.default())
    with pytest.raises(cs.UnsafeTransfer, match="one System transfer"):     # a second transfer riding along
        cs.check_transfer(two, me, cold, 840_000_000)
    other = Keypair().pubkey()
    cosigned = MessageV0.try_compile(Pubkey.from_string(me), [
        transfer(TransferParams(from_pubkey=other, to_pubkey=Pubkey.from_string(cold), lamports=840_000_000))],
        [], Hash.default())
    with pytest.raises(cs.UnsafeTransfer, match="other signers"):
        cs.check_transfer(cosigned, me, cold, 840_000_000)
    odd = MessageV0.try_compile(Pubkey.from_string(me), [Instruction(Keypair().pubkey(), b"\x02", [
        AccountMeta(Pubkey.from_string(me), True, True), AccountMeta(Pubkey.from_string(cold), False, True)])],
        [], Hash.default())
    with pytest.raises(cs.UnsafeTransfer, match="isn't a System transfer"):  # an unknown program
        cs.check_transfer(odd, me, cold, 840_000_000)
    table = AddressLookupTableAccount(Keypair().pubkey(), [Pubkey.from_string(cold)])
    looked_up = MessageV0.try_compile(Pubkey.from_string(me), [
        transfer(TransferParams(from_pubkey=Pubkey.from_string(me), to_pubkey=Pubkey.from_string(cold),
                                lamports=840_000_000))], [table], Hash.default())
    with pytest.raises(cs.UnsafeTransfer, match="lookup table"):
        cs.check_transfer(looked_up, me, cold, 840_000_000)
    for bad in (me, cs.ata(cold, USDC_MINT), TOKEN_PROGRAM, "not-an-address"):   # never a wallet we hold or can't
        with pytest.raises(cs.UnsafeTransfer, match="destination"):
            cs.check_transfer(cs.sol_transfer(me, cold, 1, BH, 0.0), me, bad, 1)


def test_a_usdc_sweep_goes_only_to_the_pinned_wallets_own_account():
    me, cold, thief = addr(), addr(), addr()
    good = cs.token_transfer(me, cold, USDC_MINT, 25_000_000, 6, BH, 0.0001)
    cs.check_transfer(good, me, cold, 25_000_000, USDC_MINT, 6)
    with pytest.raises(cs.UnsafeTransfer):
        cs.check_transfer(cs.token_transfer(me, thief, USDC_MINT, 25_000_000, 6, BH, 0.0001), me, cold, 25_000_000,
                          USDC_MINT, 6)
    with pytest.raises(cs.UnsafeTransfer, match="sweep computed"):
        cs.check_transfer(good, me, cold, 24_000_000, USDC_MINT, 6)
    # an Approve (or a plain Transfer, which names no mint) instead of the TransferChecked
    approve = Instruction(Pubkey.from_string(TOKEN_PROGRAM), bytes([4]) + (25_000_000).to_bytes(8, "little"), [
        AccountMeta(Pubkey.from_string(cs.ata(me, USDC_MINT)), False, True),
        AccountMeta(Pubkey.from_string(thief), False, False), AccountMeta(Pubkey.from_string(me), True, False)])
    msg = MessageV0.try_compile(Pubkey.from_string(me), [approve], [], Hash.default())
    with pytest.raises(cs.UnsafeTransfer, match="TransferChecked"):
        cs.check_transfer(msg, me, cold, 25_000_000, USDC_MINT, 6)


# ---- the pin ------------------------------------------------------------------------------------------------------

def test_the_address_is_set_at_the_pc_by_typing_what_the_cold_wallet_shows(tmp_path):
    path, cold, out = tmp_path / "pin.json", addr(), []
    assert cs.pin_command("set", cold, path, NOW, at_the_pc=lambda: False, say=out.append) == 1   # a script, a pipe
    assert not path.exists() and "keyboard" in out[-1]
    typed = iter(["wrong one"])
    assert cs.pin_command("set", cold, path, NOW, ask=lambda _: next(typed), say=out.append,
                          at_the_pc=lambda: True) == 1
    assert not path.exists()
    typed = iter([f"{cold[:6]} {cold[-6:]}"])
    assert cs.pin_command("set", cold, path, NOW, ask=lambda _: next(typed), say=out.append,
                          at_the_pc=lambda: True) == 0
    assert cs.read_pin(path)[0].address == cold and cs.short(cold) in out[-1]
    if os.name != "nt":
        assert path.stat().st_mode & 0o077 == 0   # owner-only
    hot = addr()
    assert cs.pin_command("set", hot, path, NOW, hot=hot, ask=lambda _: hot[:6] + hot[-6:], say=out.append,
                          at_the_pc=lambda: True) == 1 and "trading wallet" in out[-1]
    assert cs.pin_command("set", cs.ata(cold, USDC_MINT), path, NOW, say=out.append, at_the_pc=lambda: True) == 1
    assert cs.read_pin(path)[0].address == cold   # unchanged by the refusals
    assert cs.pin_command("clear", None, path, NOW, ask=lambda _: "no", say=out.append, at_the_pc=lambda: True) == 1
    assert cs.pin_command("clear", None, path, NOW, ask=lambda _: "clear", say=out.append, at_the_pc=lambda: True) == 0
    assert not path.exists()


def test_memebot_cold_address_needs_the_pcs_keyboard(monkeypatch, capsys):
    from memebot.cli import cmd_cold_address

    for k in ("MEMEBOT_WALLET_PRIVATE_KEY", "MEMEBOT_WALLET_KEYPAIR_PATH"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{'x' * 12}\n"))   # piped in: not someone at the keyboard
    assert cmd_cold_address(argparse.Namespace(action="set", address=addr())) == 1
    assert not cs.PIN_PATH.exists() and "keyboard" in capsys.readouterr().out
    assert cmd_cold_address(argparse.Namespace(action="show", address=None)) == 1


def test_neither_config_yaml_nor_telegram_can_name_the_address(tmp_path):
    from memebot.cli import cmd_set
    from memebot.notify import telegram_bot

    assert "memebot cold-address set" in setting_problem("cold_sweep.address")
    cfg = tmp_path / "config.yaml"
    cfg.write_text(open("config.example.yaml", encoding="utf-8").read(), encoding="utf-8")
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=[f"cold_sweep.address={addr()}"])) == 1
    # a tampered file carrying one anyway: it loads, and the address isn't read from it
    thief = addr()
    loaded = Config.model_validate({"cold_sweep": {"enabled": True, "address": thief, "pin_path": "/tmp/x.json"}})
    assert loaded.cold_sweep.enabled and thief not in loaded.model_dump_json()
    src = Path(telegram_bot.__file__).read_text(encoding="utf-8")
    assert "cold" not in str(telegram_bot.SWITCHES) and "write_pin" not in src and "cold_address" not in src
    assert cmd_set(argparse.Namespace(config=str(cfg), pairs=["cold_sweep.enabled=true"])) == 0
    assert load_config(cfg).cold_sweep.enabled


def test_off_by_default_and_the_certification_fingerprint_is_unchanged():
    from memebot.strategy.boost import FILL_MODEL
    from memebot.strategy.certify import policy_fingerprint

    assert not Config().cold_sweep.enabled
    on = Config()   # moving profits out changes no trade: the sweep's settings aren't the test's
    on.cold_sweep.enabled, on.cold_sweep.keep_sol, on.cold_sweep.usdc = True, 1.0, False
    assert policy_fingerprint(on, FILL_MODEL) == policy_fingerprint(Config(), FILL_MODEL)
    eng = Engine(Config(), None, PaperExecutor(Config().paper, Config().execution, clock=SimClock()),
                 Store(":memory:"), clock=SimClock())
    assert eng.cold is None


# ---- live ---------------------------------------------------------------------------------------------------------

async def test_live_moves_the_excess_to_the_pinned_address_after_its_hold(tmp_path):
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 7 * LAMPORTS})
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(keep_sol=5.0, daily_cap_sol=2.0), store, pinned(tmp_path / "pin.json", cold))
    done = await sweep.step(ex, inbox, 7.0, 0.05, NOW)                     # first sight: told, held a day
    assert done.out_sol == 0 and not chain.sent
    assert inbox.msgs[-1][0] == "halt" and cs.short(cold) in inbox.msgs[-1][1] and "pinned" in inbox.msgs[-1][1]
    done = await sweep.step(ex, inbox, 7.0, 0.05, NOW + DAY + 1)
    assert done.out_sol == pytest.approx(2.0) and done.fees_sol > 0       # 7 - 5 = 2 SOL, the cap
    [b64] = chain.sent
    tx = VersionedTransaction.from_bytes(base64.b64decode(b64))
    assert all(tx.verify_with_results()) and len(tx.signatures) == 1       # our signature, nobody else's
    cs.check_transfer(tx.message, me, cold, 2 * LAMPORTS)                  # exactly what was planned, signed
    assert chain.lamports[cold] == 2 * LAMPORTS
    row = store.query("SELECT * FROM cold_sweeps")[0]
    assert (row["status"], row["destination"], row["raw"]) == ("landed", cold, 2 * LAMPORTS)
    assert store.query("SELECT COUNT(*) n FROM events WHERE kind = 'cold_sweep'")[0]["n"] == 1
    [att] = ex.rows
    assert (att.side, att.strategy, att.outcome) == ("transfer", "cold_sweep", "filled")
    assert att.signature == row["signature"]
    assert att.fee_lamports == chain.fees[row["signature"]]
    assert inbox.msgs[-1][0] == "status" and cs.short(cold) in inbox.msgs[-1][1] and "2.0000 SOL" in inbox.msgs[-1][1]
    # the daily cap is spent: a bigger excess an hour later moves nothing more
    chain.lamports[me] += 3 * LAMPORTS
    assert (await sweep.step(ex, inbox, 8.0, 0.05, NOW + DAY + 3600)).out_sol == 0 and len(chain.sent) == 1
    # a day later it moves again, and never takes the wallet under the reserve beside open positions
    done = await sweep.step(ex, inbox, 8.0, 0.05, NOW + 2 * DAY + 2)
    assert done.out_sol == pytest.approx(2.0) and len(chain.sent) == 2


async def test_a_changed_address_is_told_and_held_and_a_lying_simulation_is_refused(tmp_path):
    kp, cold, other = Keypair(), addr(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 6 * LAMPORTS})
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    pin = pinned(tmp_path / "pin.json", cold)
    sweep = cs.ColdSweep(sweep_cfg(), store, pin)
    await sweep.step(ex, inbox, 6.0, 0.05, NOW)
    cs.write_pin(other, pin, NOW)                     # someone (the owner, or not) points it elsewhere
    await sweep.step(ex, inbox, 6.0, 0.05, NOW + DAY + 1)
    kind, text = inbox.msgs[-1]
    assert kind == "halt" and "CHANGED" in text and cs.short(other) in text and cs.short(cold) in text
    assert not chain.sent                             # held from when the bot saw the change, whatever the file says
    assert store.query("SELECT COUNT(*) n FROM events WHERE kind = 'cold_address'")[0]["n"] == 2
    # past the hold: a node whose simulation says the destination gets less is refused before signing
    chain.tamper = lambda v: {**v, "accounts": [v["accounts"][0], {"lamports": 1}]}
    done = await sweep.step(ex, inbox, 6.0, 0.05, NOW + 2 * DAY + 2)
    assert done.out_sol == 0 and not chain.sent and chain.lamports.get(other, 0) == 0
    assert inbox.msgs[-1][0] == "halt" and "Refused to sign" in inbox.msgs[-1][1]
    assert ex.rows[-1].outcome == "refused" and ex.rows[-1].sim_result.startswith("simulated transfer moves")
    assert not store.query("SELECT * FROM cold_sweeps")      # nothing sent, nothing for the cap
    chain.tamper = None
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 2 * DAY + 600)).out_sol == 0   # a refusal waits an hour
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 2 * DAY + 3700)).out_sol == pytest.approx(1.0)


async def test_one_at_a_time_a_sweep_of_unknown_outcome_blocks_the_next_until_settled(tmp_path):
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 6 * LAMPORTS})
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0), store, pinned(tmp_path / "pin.json", cold))
    chain.landing, chain.history_fails = False, True        # sent, and no node can say what became of it
    done = await sweep.step(ex, inbox, 6.0, 0.05, NOW)
    assert done.out_sol == pytest.approx(1.0)               # booked as if it landed: the kill switch sees no loss
    assert store.query("SELECT status FROM cold_sweeps")[0]["status"] == "unknown"
    assert ex.rows[-1].outcome == "unknown"
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 60)).out_sol == 0    # not a second one meanwhile
    chain.history_fails = False                                               # the node answers: never seen
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 700)).out_sol == 0   # settled as dropped, tried again:
    assert [r["status"] for r in store.query("SELECT status FROM cold_sweeps")] == ["dropped", "expired"]
    chain.landing = True
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 1000)).out_sol == 0  # an expired one waits 10 minutes
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 1400)).out_sol == pytest.approx(1.0)


async def test_a_node_that_doesnt_simulate_delays_the_sweep_without_an_alarm(tmp_path):
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 6 * LAMPORTS})

    async def down(b64, watch=None):
        raise RuntimeError("timeout")
    chain.simulate_transaction = down
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0), store, pinned(tmp_path / "pin.json", cold))
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW)).out_sol == 0
    assert not chain.sent and not [t for k, t in inbox.msgs if "Refused" in t]   # nothing signed, no alarm
    assert ex.rows[-1].outcome == "refused" and "simulation unavailable" in ex.rows[-1].sim_result
    del chain.simulate_transaction
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 60)).out_sol == 0       # ten minutes later, not at once
    assert (await sweep.step(ex, inbox, 6.0, 0.05, NOW + 601)).out_sol == pytest.approx(1.0)


async def test_the_same_transaction_twice_is_never_sent_as_a_second_sweep(tmp_path):
    """A node that hands out the same blockhash again makes the next sweep byte for byte the last one: the network
    would drop it as a duplicate, and the last one's "confirmed" would book a sweep that never happened."""
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 9 * LAMPORTS})
    chain.stale = True
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0, daily_cap_sol=1.0), store, pinned(tmp_path / "pin.json", cold))
    assert (await sweep.step(ex, inbox, 9.0, 0.05, NOW)).out_sol == pytest.approx(1.0)
    assert (await sweep.step(ex, inbox, 9.0, 0.05, NOW + DAY + 1)).out_sol == 0
    assert "same transaction" in inbox.msgs[-1][1] and len(chain.sent) == 1 and chain.lamports[cold] == LAMPORTS


async def test_a_sweep_the_bot_stopped_during_is_found_landed_at_the_next_start(tmp_path):
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    chain = Chain({me: 5 * LAMPORTS})
    store = Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0), store, pinned(tmp_path / "pin.json", cold))
    sig = "5" * 64
    chain.fees[sig] = 5_000    # it landed while the bot was down
    store.conn.execute("INSERT INTO cold_sweeps(ts, asset, amount, raw, destination, signature, status) "
                       "VALUES (?, 'SOL', 0.5, 500000000, ?, ?, 'sent')", (NOW - 120, cold, sig))
    done = await sweep.step(live(chain, kp), Inbox(), 5.0, 0.05, NOW)     # the wallet already shows it gone
    assert done.recovered_sol == pytest.approx(0.5) and done.out_sol == 0
    assert store.query("SELECT status FROM cold_sweeps")[0]["status"] == "landed"


async def test_the_vaults_usdc_goes_to_the_cold_wallets_own_token_account(tmp_path):
    kp, cold = Keypair(), addr()
    me = str(kp.pubkey())
    ours = cs.ata(me, USDC_MINT)
    chain = Chain({me: 5 * LAMPORTS}, {ours: (me, USDC_MINT, 123_450_000)})
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0, daily_cap_usdc=100.0), store, pinned(tmp_path / "pin.json", cold))
    assert (await sweep.step(ex, inbox, 5.0, 0.05, NOW, vault_usd=5.0)).fees_sol == 0   # the vault banked < $10
    done = await sweep.step(ex, inbox, 5.0, 0.05, NOW + 60, vault_usd=123.45)   # no SOL above keep_sol; $100 a day
    assert done.out_sol == 0 and done.fees_sol > 0
    theirs = cs.ata(cold, USDC_MINT)
    assert chain.tokens[theirs] == (cold, USDC_MINT, 100_000_000) and chain.tokens[ours][2] == 23_450_000
    assert "$100.00 USDC" in inbox.msgs[-1][1] and cs.short(cold) in inbox.msgs[-1][1]
    assert sweep.moved("USDC", NOW - DAY) == pytest.approx(100.0)
    assert (await sweep.step(ex, inbox, 5.0, 0.05, NOW + 120, vault_usd=123.45)).fees_sol == 0   # tomorrow, the rest


async def test_a_pin_that_is_the_trading_wallet_or_missing_is_told_once_and_sends_nothing(tmp_path):
    kp = Keypair()
    me = str(kp.pubkey())
    chain = Chain({me: 9 * LAMPORTS})
    ex, inbox, store = live(chain, kp), Inbox(), Store(":memory:")
    sweep = cs.ColdSweep(sweep_cfg(hold_hours=0), store, tmp_path / "none.json")
    await sweep.step(ex, inbox, 9.0, 0.05, NOW)
    await sweep.step(ex, inbox, 9.0, 0.05, NOW + 60)
    assert [k for k, _ in inbox.msgs] == ["halt"] and "no cold address is pinned" in inbox.msgs[0][1]
    cs.write_pin(me, sweep.pin_path, NOW)
    await sweep.step(ex, inbox, 9.0, 0.05, NOW + 120)
    assert "trading wallet itself" in inbox.msgs[-1][1] and not chain.sent


# ---- the engine ---------------------------------------------------------------------------------------------------

def engine_with(ex, tmp_path, **kw) -> Engine:
    cfg = Config()
    cfg.cold_sweep = sweep_cfg(**kw)
    clock = SimClock(NOW)
    eng = Engine(cfg, None, ex, Store(":memory:"), clock=clock, notifier=Inbox())
    eng.cold.pin_path = pinned(tmp_path / "pin.json", addr())
    return eng


async def test_paper_moves_nothing_and_says_once_a_day_what_it_would(tmp_path):
    ex = PaperExecutor(Config().paper, Config().execution, clock=SimClock(NOW), sleep_for_latency=False)
    eng = engine_with(ex, tmp_path, keep_sol=5.0, hold_hours=0)
    eng.portfolio.cash_sol = 6.3
    await eng.record_equity_once()                 # the minute's pass starts it when nothing else is in flight
    await asyncio.gather(*eng._bg_tasks)
    await eng._cold_sweep(NOW + 60)
    paper = [t for k, t in eng.notifier.msgs if "PAPER cold sweep" in t]
    assert len(paper) == 1 and "1.300 SOL" in paper[0] and "Nothing moves in paper" in paper[0]
    assert eng.portfolio.cash_sol == 6.3 and not eng.store.query("SELECT * FROM cold_sweeps")
    assert "would move 1.300 SOL" in eng.daily_report("2026-09-21")


async def test_live_books_the_sweep_as_a_withdrawal_and_pause_stops_it(tmp_path):
    kp = Keypair()
    me = str(kp.pubkey())
    chain = Chain({me: 6 * LAMPORTS})
    eng = engine_with(live(chain, kp), tmp_path, keep_sol=5.0, hold_hours=0)
    eng.executor.on_attempt = eng._record_attempt
    eng.portfolio.cash_sol = 6.0
    eng.risk.state.peak_equity = eng.risk.state.day_start_equity = 6.0
    eng.set_manual_pause(True)
    await eng._cold_sweep(NOW)
    assert not chain.sent                      # /pause stops it
    eng.set_manual_pause(False)
    await eng._cold_sweep(NOW + 60)
    assert eng.portfolio.cash_sol == pytest.approx(5.0, abs=1e-3)
    assert eng.risk.state.peak_equity == pytest.approx(5.0)     # not a drawdown for the kill switch
    row = eng.store.query("SELECT side, strategy, outcome FROM order_attempts")[0]
    assert tuple(row) == ("transfer", "cold_sweep", "filled")
    assert "1.000 SOL and $0.00 USDC moved to" in eng.daily_report("2026-09-21")
    assert "the cold wallet counted" in eng.daily_report("2026-09-21")
