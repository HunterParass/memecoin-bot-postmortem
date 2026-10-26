"""Cold sweep (Ideas #32; Oct 26, round 4; research/COLD_SWEEP_OCT26.md): profits leave the trading wallet for an
address the bot can't spend from.

Any code that runs on the PC can read the trading wallet's key (research/SECURITY_OCT26.md), so whatever that wallet
holds can be taken: the stake, every profit left in it, and the profit vault's USDC, which sits behind the same key.
With `cold_sweep.enabled`, what the trading bankroll holds above `cold_sweep.keep_sol` (and the vault's USDC) goes to
a cold wallet the owner holds, a hardware or phone wallet whose public address is all the PC knows of it.

- The address is pinned at the PC with `memebot cold-address set` (typing characters read off the cold wallet's own
  screen), in a file outside the bot's folder (PIN_PATH): never in config.yaml, never from Telegram.
- A new or changed address is announced at once (Telegram and an instant email) and gets nothing for `hold_hours`.
- Each sweep is one plain System (SOL) or SPL Token (USDC) transfer built here and checked before signing
  (check_transfer, as route_build.check_route checks a swap): our signature only, known programs only, the pinned
  destination, the computed amount, a small fee. It is simulated, then signed and sent. At most `daily_cap_*` in any
  24 hours, and one at a time: a sweep whose outcome isn't known blocks the next until it is settled.
- Each one is journaled before it goes out (the cold_sweeps table, which the cap reads) and after (an event and its
  order_attempts row), and the owner gets a message naming the address.

Paper moves nothing: at most once a day it says what it would move.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

from ..constants import (
    ASSOCIATED_TOKEN_PROGRAM,
    LAMPORTS_PER_SOL,
    PUMP_AMM_PROGRAM,
    PUMP_PROGRAM,
    SOL_MINT,
    TOKEN_2022_PROGRAM,
    TOKEN_PROGRAM,
    USDC_MINT,
)
from ..models import Fill, Side
from .attempts import Attempt, note
from .route_build import COMPUTE_BUDGET, JUPITER_V6, SYS_TRANSFER, SYSTEM_PROGRAM, TOK_TRANSFER_CHECKED, token_amount

log = logging.getLogger(__name__)

# outside the bot's folder: no update, commit or `memebot set` writes there (research/SECURITY_OCT26.md, finding 3)
PIN_PATH = Path.home() / ".memebot" / "cold_address.json"
SHOW = 6   # characters shown and typed from each end: a vanity generator can match 4 + 4 (address poisoning)
KV_SEEN = "cold_sweep_seen"     # the address the bot last saw pinned, and since when: the hold runs from then
KV_TOLD = "cold_sweep_told"     # the last problem told (told once), and when paper last reported
SOL_UNITS = 1_000               # two compute-budget instructions and a System transfer use ~450
TOKEN_UNITS = 40_000            # an idempotent create of the cold wallet's token account (~25k) and a TransferChecked
MAX_PRIORITY_LAMPORTS = 200_000   # the most a sweep may pay above the base fee (0.0002 SOL): it races no one
BASE_FEE_LAMPORTS = 5_000
FEE_MARGIN_SOL = 0.01           # left in the wallet beyond risk.reserve_sol
RENT_LAMPORTS = 2_100_000       # the most a USDC sweep may pay to create the cold wallet's token account
SETTLE_AFTER_S = 600.0          # a sweep no node has heard of this long after it was sent never landed
# how long until the next try after each outcome ("error": a node didn't answer, nothing was sent)
RETRY_S = {"failed": 600.0, "expired": 600.0, "error": 600.0, "refused": 3600.0}
OPEN = ("sent", "unknown")      # sent, outcome not settled: it may have landed
COUNTED = ("sent", "unknown", "landed")   # what the daily cap and the result count
# never a wallet: SOL sent to a program's address or a mint is gone
PROGRAMS = {SYSTEM_PROGRAM, TOKEN_PROGRAM, TOKEN_2022_PROGRAM, ASSOCIATED_TOKEN_PROGRAM, COMPUTE_BUDGET, JUPITER_V6,
            PUMP_PROGRAM, PUMP_AMM_PROGRAM, SOL_MINT, USDC_MINT}
TABLE = """CREATE TABLE IF NOT EXISTS cold_sweeps (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, asset TEXT NOT NULL, amount REAL NOT NULL,
    raw INTEGER NOT NULL, destination TEXT NOT NULL, signature TEXT, status TEXT NOT NULL, fee_sol REAL, error TEXT,
    settled_at REAL)"""


class UnsafeTransfer(ValueError):
    """A sweep that isn't exactly the one planned: never signed."""


def short(address: str | None) -> str:
    a = address or ""
    return f"{a[:SHOW]}...{a[-SHOW:]}" if len(a) > 2 * SHOW else (a or "none")


def utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%b %d %H:%M UTC")


def address_problem(address: str, hot: str | None = None) -> str | None:
    """Why `address` can't be the cold wallet, or None. It must be a wallet's address: base58, on the ed25519 curve
    (a token account or any program-derived address is off it, and SOL sent there may be lost), not a program's or a
    mint's, and not the trading wallet."""
    try:
        pk = Pubkey.from_string(address)
    except Exception:
        return "not a Solana address"
    if str(pk) != address:
        return "not a Solana address"
    if str(pk) in PROGRAMS:
        return "a program's or a mint's address, not a wallet"
    if not pk.is_on_curve():
        return "not a wallet's address (it is off the curve: a token account or a program's account)"
    if hot and address == hot:
        return "the trading wallet itself"
    return None


def ata(owner: str, mint: str, program: str = TOKEN_PROGRAM) -> str:
    """`owner`'s associated token account for `mint`, derived here (never taken from an answer)."""
    seeds = [bytes(Pubkey.from_string(x)) for x in (owner, program, mint)]
    return str(Pubkey.find_program_address(seeds, Pubkey.from_string(ASSOCIATED_TOKEN_PROGRAM))[0])


# ---- the pin -------------------------------------------------------------------------------------------------------

@dataclass
class Pin:
    address: str
    set_at: float


def read_pin(path: Path | None = None) -> tuple[Pin | None, str | None]:
    """(the pinned address, None), or (None, why there is none to use)."""
    path = path or PIN_PATH
    if not path.exists():
        return None, f"no cold address is pinned ({path}): run `memebot cold-address set ADDRESS` at the PC"
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        address, set_at = str(d["address"]), float(d.get("set_at") or 0.0)
    except Exception:
        return None, f"the cold address file {path} can't be read: pin it again with `memebot cold-address set`"
    problem = address_problem(address)
    if problem:
        return None, f"the pinned cold address {short(address)} is {problem}"
    return Pin(address, set_at), None


def write_pin(address: str, path: Path, now: float) -> None:
    """Owner-only (0600 outside Windows, the user folder's own permissions on it), replaced in one step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"address": address, "set_at": now,
                   "note": "memebot cold sweep: a public address only, set with `memebot cold-address set`"}, f)
    os.replace(tmp, path)


def pin_command(action: str, address: str | None, path: Path | None = None, now: float = 0.0, hot: str | None = None,
                ask: Callable[[str], str] = input, say: Callable[[str], Any] = print,
                at_the_pc: Callable[[], bool] = lambda: sys.stdin.isatty()) -> int:
    """`memebot cold-address [show | set ADDRESS | clear]`. Setting or clearing needs someone at the PC's keyboard
    typing what the cold wallet's own screen shows: no Telegram command, setting or script reaches it."""
    path = path or PIN_PATH
    pin, problem = read_pin(path)
    if action == "show":
        say(f"Cold sweep address: {pin.address} ({short(pin.address)}), pinned {utc(pin.set_at)} in {path}"
            if pin else problem)
        return 0 if pin else 1
    if not at_the_pc():
        say("Not changed: the cold address is set at the PC's own keyboard only (an interactive terminal).")
        return 1
    if action == "clear":
        if pin is None:
            say("No cold address is pinned.")
            return 0
        typed = ask(f"Unpin {short(pin.address)}? Nothing is swept until you pin another. Type 'clear': ")
        if typed.strip() != "clear":
            say("Not changed.")
            return 1
        path.unlink()
        say("Unpinned. The bot tells you when it notices; nothing is swept until `memebot cold-address set`.")
        return 0
    address = (address or "").strip()
    why = address_problem(address, hot)
    if why:
        say(f"Not changed: {address or '(no address)'} is {why}.")
        return 1
    groups = " ".join(address[i:i + 4] for i in range(0, len(address), 4))
    say(f"New cold sweep address:\n\n    {groups}\n")
    if pin is not None:
        say(f"It replaces {short(pin.address)}.")
    say("Check it against your cold wallet's OWN screen (the hardware wallet's display, or the phone wallet's Receive "
        "page), not against what you pasted: malware swaps copied addresses, and a lookalike sent from someone "
        "else can sit in your history.")
    typed = ask(f"Type its first {SHOW} and last {SHOW} characters as your cold wallet shows them: ")
    if "".join(typed.split()) != address[:SHOW] + address[-SHOW:]:
        say("Not changed: that doesn't match the address. Nothing was saved.")
        return 1
    write_pin(address, path, now)
    say(f"Pinned {short(address)} in {path}. The running bot tells you (Telegram and email) when it sees it and sends "
        f"nothing to it for cold_sweep.hold_hours. Turn the sweep on with `memebot set cold_sweep.enabled=true`.")
    return 0


# ---- the transfer and its check ------------------------------------------------------------------------------------

def _budget(units: int, priority_fee_sol: float) -> list[Instruction]:
    price = int(max(0.0, priority_fee_sol) * 1e15 / units)   # micro-lamports per compute unit
    return [set_compute_unit_limit(units), set_compute_unit_price(price)]


def sol_transfer(owner: str, destination: str, lamports: int, blockhash: str, priority_fee_sol: float) -> MessageV0:
    ix = transfer(TransferParams(from_pubkey=Pubkey.from_string(owner), to_pubkey=Pubkey.from_string(destination),
                                 lamports=lamports))
    return MessageV0.try_compile(Pubkey.from_string(owner), _budget(SOL_UNITS, priority_fee_sol) + [ix], [],
                                 Hash.from_string(blockhash))


def token_transfer(owner: str, destination: str, mint: str, raw: int, decimals: int, blockhash: str,
                   priority_fee_sol: float, program: str = TOKEN_PROGRAM) -> MessageV0:
    """The cold wallet's token account, created if missing (idempotent: the rent is the cold wallet's to keep), and
    one TransferChecked into it (it names the mint and its decimals, which a plain Transfer doesn't)."""
    me, to, mt, tp = (Pubkey.from_string(x) for x in (owner, destination, mint, program))
    src, dst = Pubkey.from_string(ata(owner, mint, program)), Pubkey.from_string(ata(destination, mint, program))
    create = Instruction(Pubkey.from_string(ASSOCIATED_TOKEN_PROGRAM), bytes([1]),
                         [AccountMeta(me, True, True), AccountMeta(dst, False, True), AccountMeta(to, False, False),
                          AccountMeta(mt, False, False), AccountMeta(Pubkey.from_string(SYSTEM_PROGRAM), False, False),
                          AccountMeta(tp, False, False)])
    move = Instruction(tp, bytes([TOK_TRANSFER_CHECKED]) + raw.to_bytes(8, "little") + bytes([decimals]),
                       [AccountMeta(src, False, True), AccountMeta(mt, False, False), AccountMeta(dst, False, True),
                        AccountMeta(me, True, False)])
    return MessageV0.try_compile(me, _budget(TOKEN_UNITS, priority_fee_sol) + [create, move], [],
                                 Hash.from_string(blockhash))


def check_transfer(msg: MessageV0, owner: str, destination: str, amount: int, mint: str | None = None,
                   decimals: int | None = None, program: str = TOKEN_PROGRAM,
                   max_priority_lamports: int = MAX_PRIORITY_LAMPORTS) -> None:
    """Raise UnsafeTransfer unless `msg` is exactly the sweep planned. Read from the compiled message, i.e. what
    would be signed: our wallet its only signer, no lookup table, a compute limit and price (at most one each, paying
    at most `max_priority_lamports`) and then, for SOL (`mint` None), one System transfer of `amount` lamports from
    us to `destination`; for a token, one TransferChecked of `amount` raw units of `mint` (at `decimals`) from our
    associated account to `destination`'s, after at most one idempotent create of that account. Both accounts are
    derived here. Nothing else: no other program, no Approve, no CloseAccount, no second transfer."""
    keys = [str(k) for k in msg.account_keys]
    if list(msg.address_table_lookups):
        raise UnsafeTransfer("the transfer reads accounts from a lookup table")
    signers = keys[:msg.header.num_required_signatures]
    if signers != [owner]:
        raise UnsafeTransfer(f"the transfer needs other signers: {signers}")
    why = address_problem(destination, owner)
    if why:
        raise UnsafeTransfer(f"the destination {short(destination)} is {why}")
    limit = price = None
    body = []
    for n, ix in enumerate(msg.instructions):
        if ix.program_id_index >= len(keys) or any(i >= len(keys) for i in ix.accounts):
            raise UnsafeTransfer("an instruction points past the message's accounts")
        prog, accs, data = keys[ix.program_id_index], [keys[i] for i in ix.accounts], bytes(ix.data)
        if prog != COMPUTE_BUDGET:
            body.append((n, prog, accs, data))
        elif data[:1] == b"\x02" and len(data) == 5 and limit is None:
            limit = int.from_bytes(data[1:5], "little")
        elif data[:1] == b"\x03" and len(data) == 9 and price is None:
            price = int.from_bytes(data[1:9], "little")
        else:
            raise UnsafeTransfer(f"instruction {n}: compute-budget instruction {data[:1].hex()} isn't part of a sweep")
    paid = (limit if limit is not None else 1_400_000) * (price or 0) // 1_000_000
    if paid > max_priority_lamports:
        raise UnsafeTransfer(f"the transfer pays a {paid} lamport priority fee (at most {max_priority_lamports})")
    if mint is None:
        if len(body) != 1:
            raise UnsafeTransfer(f"a SOL sweep is one System transfer, not {len(body)} instructions")
        n, prog, accs, data = body[0]
        if prog != SYSTEM_PROGRAM or len(data) != 12 or int.from_bytes(data[:4], "little") != SYS_TRANSFER:
            raise UnsafeTransfer(f"instruction {n} isn't a System transfer ({prog})")
        if accs != [owner, destination]:
            raise UnsafeTransfer(f"the transfer goes from {short(accs[0] if accs else None)} to "
                                 f"{short(accs[1] if len(accs) > 1 else None)}, not to the pinned {short(destination)}")
        got = int.from_bytes(data[4:12], "little")
        if got != amount:
            raise UnsafeTransfer(f"the transfer moves {got} lamports, the sweep computed {amount}")
        return
    if program not in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM):
        raise UnsafeTransfer(f"{program} isn't a token program")
    src, dst = ata(owner, mint, program), ata(destination, mint, program)
    moves = [b for b in body if b[1] == program]
    creates = [b for b in body if b[1] == ASSOCIATED_TOKEN_PROGRAM]
    if len(moves) != 1 or len(creates) > 1 or len(body) != len(moves) + len(creates):
        raise UnsafeTransfer("a token sweep is one TransferChecked (after the cold wallet's token account, if "
                             f"missing), not {[b[1] for b in body]}")
    n, _, accs, data = moves[0]
    if creates:
        c, _, caccs, cdata = creates[0]
        if c > n or cdata not in (b"", b"\x01") or caccs != [owner, dst, destination, mint, SYSTEM_PROGRAM, program]:
            raise UnsafeTransfer(f"instruction {c} creates a token account other than {short(destination)}'s")
    if len(data) != 10 or data[0] != TOK_TRANSFER_CHECKED:
        raise UnsafeTransfer(f"instruction {n} isn't a TransferChecked")
    if accs != [src, mint, dst, owner]:
        raise UnsafeTransfer(f"the token transfer goes to {short(accs[2] if len(accs) > 2 else None)}, not to the "
                             f"pinned wallet's account {short(dst)} (or not from ours, or of another mint)")
    got = int.from_bytes(data[1:9], "little")
    if got != amount or (decimals is not None and data[9] != decimals):
        raise UnsafeTransfer(f"the token transfer moves {got} at {data[9]} decimals, the sweep computed {amount}"
                             f" at {decimals}")


@dataclass
class Plan:
    asset: str           # "SOL" or "USDC"
    destination: str
    raw: int             # lamports, or the token's raw units
    decimals: int
    mint: str | None = None          # None for SOL
    program: str = TOKEN_PROGRAM
    src_before: int = 0              # our lamports, or our token account's units, before it
    dst_before: int = 0              # the destination's
    src_sol: int = 0                 # a token sweep: our lamports before it (it pays the fee and maybe a rent)

    @property
    def ui(self) -> float:
        return self.raw / 10**self.decimals


@dataclass
class Swept:
    """What one look moved, for the engine's books: the SOL that left for the cold wallet (a withdrawal, not a loss),
    the fees paid, and an earlier sweep the bot stopped during that has turned out to have landed (the wallet's
    balance already holds it: only the risk manager is told)."""

    out_sol: float = 0.0
    fees_sol: float = 0.0
    recovered_sol: float = 0.0


class ColdSweep:
    def __init__(self, cfg, store, pin_path: Path | None = None) -> None:
        self.cfg = cfg
        self.store = store
        self.pin_path = Path(pin_path) if pin_path is not None else PIN_PATH
        self.next_try = 0.0   # after a failure or a refusal: not every minute (a refusal alerts once)
        store.conn.execute(TABLE)
        store.conn.commit()

    # ---- the journal -----------------------------------------------------------------------------------------------
    def moved(self, asset: str, since: float = 0.0) -> float:
        """What went to the cold wallet since `since` (landed, or sent and possibly landed)."""
        row = self.store.conn.execute(
            f"SELECT SUM(amount) FROM cold_sweeps WHERE asset = ? AND ts >= ? AND status IN {COUNTED}",
            (asset, since)).fetchone()
        return float(row[0] or 0.0)

    def swept_sol(self) -> float:
        """Every SOL moved to the cold wallet: the daily summary's result counts it, as it counts the vault's."""
        return self.moved("SOL")

    def line(self, now: float, equity_sol: float | None = None, simulated: bool = False) -> str:
        c = self.cfg
        pin, problem = read_pin(self.pin_path)
        where = short(pin.address) if pin else f"nowhere ({problem})"
        if simulated:
            would = self.sol_amount(equity_sol, now) if equity_sol is not None else 0.0
            return (f"Cold sweep (paper, nothing moves): keeps {c.keep_sol:g} SOL trading; would move "
                    f"{would:.3f} SOL now to {where}")
        return (f"Cold sweep: {self.moved('SOL'):.3f} SOL and ${self.moved('USDC'):,.2f} USDC moved to {where} "
                f"({self.moved('SOL', now - 86_400):.3f} SOL in the last 24 h, cap {c.daily_cap_sol:g}); keeps "
                f"{c.keep_sol:g} SOL trading")

    def sol_amount(self, equity_sol: float, now: float) -> float:
        """What the trading bankroll (cash and open positions at cost) holds above keep_sol, within what the daily cap
        has left; 0 under min_sweep_sol."""
        c = self.cfg
        amount = min(equity_sol - c.keep_sol, c.daily_cap_sol - self.moved("SOL", now - 86_400))
        return round(amount, 9) if amount >= c.min_sweep_sol else 0.0

    async def _tell(self, notifier, kind: str, text: str, now: float) -> None:
        """A problem, told once (until it is fixed): not every minute."""
        told = self.store.kv_get(KV_TOLD) or {}
        if told.get("problem") == text:
            return
        self.store.kv_set(KV_TOLD, {**told, "problem": text})
        self.store.event("cold_sweep_problem", text, ts=now)
        log.warning("cold sweep: %s", text)
        await notifier.send(kind, text)

    async def _held(self, notifier, address: str, now: float) -> bool:
        """Whether the pinned address is still in its hold. A new or changed one is told at once (an alert: Telegram
        and an instant email) and its hold starts now, whatever the file says."""
        seen = self.store.kv_get(KV_SEEN) or {}
        if seen.get("address") != address:
            prev = seen.get("address")
            seen = {"address": address, "since": now, "previous": prev}
            self.store.kv_set(KV_SEEN, seen)
            until = now + self.cfg.hold_hours * 3600
            msg = (f"Cold sweep address {'CHANGED' if prev else 'pinned'}: {short(address)}"
                   + (f" (it was {short(prev)})" if prev else "")
                   + (f". Nothing goes to it before {utc(until)}" if self.cfg.hold_hours > 0 else "")
                   + ". If you didn't just run `memebot cold-address set` at the PC yourself, send /pause (it "
                     "stops the sweep too) and move the wallet's funds: someone can change files on the PC.")
            self.store.event("cold_address", msg, data={"address": address, "previous": prev}, ts=now)
            log.warning(msg)
            await notifier.send("halt", msg)
        return now < float(seen.get("since") or 0.0) + self.cfg.hold_hours * 3600

    # ---- one look -------------------------------------------------------------------------------------------------
    async def step(self, executor, notifier, equity_sol: float, reserve_sol: float, now: float,
                   vault_usd: float = 0.0) -> Swept:
        """The engine's minute look (inside its sweep lock, nothing else in flight). Live: settle any earlier sweep
        still open, then move the SOL above keep_sol and the vault's USDC. Paper: say what it would move."""
        done = Swept()
        if not self.cfg.enabled:
            return done
        pin, problem = read_pin(self.pin_path)
        hot = None if executor.simulated else executor.wallet.pubkey
        if pin is not None and hot is not None and pin.address == hot:
            pin, problem = None, "the pinned cold address is the trading wallet itself"
        if pin is None:
            await self._tell(notifier, "halt", f"Cold sweep is on but sends nothing: {problem}.", now)
            return done
        told = self.store.kv_get(KV_TOLD) or {}
        if told.get("problem"):   # it was fixed: the same problem again later is told again
            self.store.kv_set(KV_TOLD, {**told, "problem": None})
        if await self._held(notifier, pin.address, now):
            return done
        if executor.simulated:
            await self._paper(notifier, pin.address, equity_sol, vault_usd, now)
            return done
        try:
            open_left, done.recovered_sol = await self._settle(executor, now)
            if open_left or now < self.next_try:
                return done
            want = self.sol_amount(equity_sol, now)
            plan = await self._plan_sol(executor, pin.address, want, reserve_sol) if want > 0 else None
            if plan is not None:
                status, fee = await self._execute(executor, notifier, plan, now)
                done.fees_sol += fee
                if status in ("landed", "unknown"):   # an unknown one may have landed: booked as if (kill switch)
                    done.out_sol += plan.ui
                if status != "landed":
                    return done
            # the vault is where USDC comes from: no RPC look every minute while it holds less than a sweep
            usdc = self.cfg.usdc and vault_usd - self.moved("USDC") >= self.cfg.min_sweep_usdc
            plan = await self._plan_usdc(executor, pin.address, now) if usdc else None
            if plan is not None:
                done.fees_sol += (await self._execute(executor, notifier, plan, now))[1]
        except Exception as exc:   # a node that doesn't answer a balance: the next minute looks again
            log.warning("cold sweep: %s", exc)
        return done

    async def _paper(self, notifier, address: str, equity_sol: float, vault_usd: float, now: float) -> None:
        told = self.store.kv_get(KV_TOLD) or {}
        want = self.sol_amount(equity_sol, now)
        usd = vault_usd if self.cfg.usdc and vault_usd >= self.cfg.min_sweep_usdc else 0.0
        if (want <= 0 and usd <= 0) or now - float(told.get("paper_at") or 0.0) < 86_400:
            return
        self.store.kv_set(KV_TOLD, {**told, "paper_at": now})
        text = (f"PAPER cold sweep: live, it would now move {want:.3f} SOL (the bankroll above cold_sweep.keep_sol "
                f"{self.cfg.keep_sol:g} SOL, at most {self.cfg.daily_cap_sol:g} a day)"
                + (f" and the vault's ${usd:,.2f} USDC" if usd else "")
                + f" to {short(address)}. Nothing moves in paper.")
        self.store.event("cold_sweep_paper", text, data={"sol": want, "usdc": usd}, ts=now)
        await notifier.send("status", text)

    async def _settle(self, ex, now: float) -> tuple[bool, float]:
        """Earlier sweeps whose outcome wasn't known (the bot stopped while one settled, or no node said): looked up by
        signature. Returns (whether one is still open, the SOL of those the bot stopped during that landed)."""
        recovered = 0.0
        open_left = False
        for r in self.store.query("SELECT id, ts, asset, amount, signature, status FROM cold_sweeps "
                                  f"WHERE status IN {OPEN} ORDER BY id"):
            try:
                st = await ex.rpc.signature_status(r["signature"], search_history=True) if r["signature"] else None
            except Exception as exc:
                log.debug("cold sweep %s: status look-up failed: %s", r["signature"], exc)
                open_left = True
                continue
            if st and st.get("err"):
                status = "failed"
            elif st and st.get("confirmationStatus") in ("confirmed", "finalized"):
                status = "landed"
            elif not st and now - r["ts"] > SETTLE_AFTER_S:
                status = "dropped"   # its blockhash died long ago: it can't land now
            else:
                open_left = True
                continue
            self._update(r["id"], status, now)
            if status == "landed" and r["status"] == "sent" and r["asset"] == "SOL":
                recovered += float(r["amount"])
            self.store.event("cold_sweep_settled", f"cold sweep {r['signature']}: {r['status']} -> {status}", ts=now)
        return open_left, recovered

    def _update(self, row_id: int, status: str, now: float, fee_sol: float | None = None,
                error: str | None = None) -> None:
        self.store.conn.execute("UPDATE cold_sweeps SET status = ?, settled_at = ?, fee_sol = COALESCE(?, fee_sol), "
                                "error = COALESCE(?, error) WHERE id = ?", (status, now, fee_sol, error, row_id))
        self.store.conn.commit()

    async def _plan_sol(self, ex, destination: str, want: float, reserve_sol: float) -> Plan | None:
        """`want` SOL, within what the wallet holds now beyond the reserve (positions may hold part of the bankroll)."""
        me = ex.wallet.pubkey
        bal, dst = await ex.rpc.get_balance_sol(me), await ex.rpc.get_balance_sol(destination)
        amount = min(want, bal - reserve_sol - FEE_MARGIN_SOL)
        if amount < self.cfg.min_sweep_sol:
            log.debug("cold sweep: %.4f SOL above keep_sol, but the wallet holds %.4f", want, bal)
            return None
        return Plan("SOL", destination, int(amount * LAMPORTS_PER_SOL), 9,
                    src_before=round(bal * LAMPORTS_PER_SOL), dst_before=round(dst * LAMPORTS_PER_SOL))

    async def _plan_usdc(self, ex, destination: str, now: float) -> Plan | None:
        """All of our own USDC account's USDC (the bot never trades it), within the daily cap."""
        c, me = self.cfg, ex.wallet.pubkey
        mint = USDC_MINT
        ours = [a for a in await ex.rpc.get_token_accounts(me)
                if a.mint == mint and a.program in (TOKEN_PROGRAM, TOKEN_2022_PROGRAM)
                and a.address == ata(me, mint, a.program) and a.amount > 0]
        if not ours:
            return None
        acct = ours[0]
        room = int((c.daily_cap_usdc - self.moved("USDC", now - 86_400)) * 10**acct.decimals)
        raw = min(acct.amount, room)
        if raw < c.min_sweep_usdc * 10**acct.decimals:
            return None
        dst = ata(destination, mint, acct.program)
        theirs = [a for a in await ex.rpc.get_token_accounts(destination) if a.address == dst]
        return Plan("USDC", destination, raw, acct.decimals, mint=mint, program=acct.program, src_before=acct.amount,
                    dst_before=theirs[0].amount if theirs else 0)

    def _judge(self, plan: Plan, value: dict) -> str | None:
        """Why the simulation says not to send it, or None: it must succeed and move exactly the amount from us to
        the destination, for no more than its fees (and, for USDC, the cold wallet's new token account's rent)."""
        if value.get("err"):
            return f"simulated transfer fails: {value['err']}"
        accounts = value.get("accounts") or []
        if len(accounts) != (2 if plan.mint is None else 3) or not accounts[0] or not accounts[1]:
            return "the simulation didn't return our wallet and the destination"
        fees = BASE_FEE_LAMPORTS + MAX_PRIORITY_LAMPORTS
        sol_after = int(accounts[0].get("lamports") or 0)
        if plan.mint is None:
            got, lost = int(accounts[1].get("lamports") or 0) - plan.dst_before, plan.src_before - sol_after
            if got != plan.raw or not plan.raw <= lost <= plan.raw + fees:
                return f"simulated transfer moves {lost} lamports out and {got} in; the sweep is {plan.raw}"
            return None
        spent = plan.src_before - (token_amount(accounts[1]) or 0)
        got = (token_amount(accounts[2]) or 0) - plan.dst_before
        if spent != plan.raw or got != plan.raw:
            return f"simulated transfer takes {spent} and delivers {got}; the sweep is {plan.raw}"
        if plan.src_sol - sol_after > fees + RENT_LAMPORTS:
            return f"simulated transfer takes {plan.src_sol - sol_after} lamports of SOL with it"
        return None

    async def _execute(self, ex, notifier, plan: Plan, now: float) -> tuple[str, float]:
        """Build, check, simulate, journal, sign, send and settle one sweep. Returns (its status: landed, failed,
        expired, unknown, refused; the SOL its fee took). Nothing is signed that check_transfer or the simulation
        refused, and nothing is sent that couldn't be journaled first (the daily cap reads the journal)."""
        me, mint_label = ex.wallet.pubkey, plan.mint or SOL_MINT
        att = None
        try:
            att = Attempt(side="transfer", mint=mint_label, clock=ex.clock, simulated=False, strategy="cold_sweep",
                          order_reason=f"cold sweep to {short(plan.destination)}", router="transfer",
                          size_sol=plan.ui if plan.mint is None else None,
                          size_tokens=plan.ui if plan.mint else None, in_raw=plan.raw)
            att.mark("started")
        except Exception as exc:   # a record must not get in the way
            log.debug("cold sweep record: %s", exc)
        fee_sol = min(ex.exe.priority_fee_sol, MAX_PRIORITY_LAMPORTS / LAMPORTS_PER_SOL)
        units = SOL_UNITS if plan.mint is None else TOKEN_UNITS
        row_id = sig = None
        fill = Fill(False, Side.SELL, mint_label, error="not sent")
        status, paid = "refused", 0.0
        try:
            if plan.mint is not None:
                plan.src_sol = round(await ex.rpc.get_balance_sol(me) * LAMPORTS_PER_SOL)
            blockhash = await ex.rpc.get_latest_blockhash()
            msg = (sol_transfer(me, plan.destination, plan.raw, blockhash, fee_sol) if plan.mint is None else
                   token_transfer(me, plan.destination, plan.mint, plan.raw, plan.decimals, blockhash, fee_sol,
                                  plan.program))
            check_transfer(msg, me, plan.destination, plan.raw, plan.mint, plan.decimals if plan.mint else None,
                           plan.program)
            note(att, "built", priority_fee_sol=fee_sol, compute_units=units)
            unsigned = base64.b64encode(bytes(VersionedTransaction.populate(msg, [Signature.default()]))).decode()
            watch = ([me, plan.destination] if plan.mint is None
                     else [me, ata(me, plan.mint, plan.program), ata(plan.destination, plan.mint, plan.program)])
            try:
                res = await ex.rpc.simulate_transaction(unsigned, watch=watch)
                value = (res or {}).get("value") or {}
                problem = self._judge(plan, value)
            except Exception as exc:
                value, problem = {}, f"simulation unavailable: {exc}"
            note(att, "sim", sim_result=problem or "ok", sim_units=value.get("unitsConsumed"))
            if problem and not value:
                raise RuntimeError(problem)   # the node didn't answer: tried again later, no alarm
            if problem:
                raise UnsafeTransfer(problem)
            signed = ex.wallet.sign_message(msg)   # only after its checks: the simulating node never holds it
            sig = str(VersionedTransaction.from_bytes(signed).signatures[0])
            if self.store.query("SELECT 1 FROM cold_sweeps WHERE signature = ?", (sig,)):
                # the same transaction as an earlier sweep (a stale blockhash): the network would drop it as a
                # duplicate and the earlier one's "confirmed" would book a second sweep that never happened
                raise UnsafeTransfer(f"it is the same transaction as the earlier sweep {sig} (a stale blockhash)")
            cur = self.store.conn.execute(
                "INSERT INTO cold_sweeps(ts, asset, amount, raw, destination, signature, status) "
                "VALUES (?,?,?,?,?,?,?)",
                (now, plan.asset, plan.ui, plan.raw, plan.destination, sig, "sent"))
            self.store.conn.commit()
            row_id = cur.lastrowid
            note(att, "sent", signature=sig)
            try:
                await ex.rpc.send_transaction(base64.b64encode(signed).decode())
            except Exception as exc:   # it may have gone out anyway: settled like any send
                log.warning("cold sweep %s: send failed (%s); checking whether it landed", sig, exc)
            try:
                state, err = await ex._confirm(sig, signed, None, att=att)   # the executor's polling and re-sends
            except Exception as exc:
                state, err = "unknown", f"confirmation check failed: {exc}"
            note(att, chain=state)
            status = {"confirmed": "landed", "failed": "failed", "expired": "expired"}.get(state, "unknown")
            if status in ("landed", "failed"):
                paid = await self._fee(ex, sig, att, fee_sol)
            self._update(row_id, status, ex.clock.now(), fee_sol=paid, error=err)
            fill = Fill(status == "landed", Side.SELL, mint_label, sol_amount=plan.ui if plan.mint is None else 0.0,
                        token_amount=plan.ui if plan.mint else 0.0, fees_sol=paid, signature=sig,
                        error=None if status == "landed" else
                        (f"unknown outcome: {err}" if status == "unknown" else err))
        except UnsafeTransfer as exc:
            fill.error = f"refused: {exc}"[:300]
            await self._tell(notifier, "halt", f"Refused to sign the cold sweep of {plan.ui:,.4f} {plan.asset} to "
                                               f"{short(plan.destination)}: {exc}. Nothing was sent. Check the bot "
                                               "before turning it back on.", now)
        except Exception as exc:
            fill.error = f"{type(exc).__name__}: {exc}"[:300]
            log.warning("cold sweep failed: %s", exc)
            status = "error"
            if row_id is not None:   # sent: it may land, so it is booked as if and looked up again at the next look
                status, fill.error = "unknown", f"unknown outcome: {fill.error}"
                try:
                    self._update(row_id, status, now, error=fill.error)
                except Exception as exc2:
                    log.warning("cold sweep %s: not journaled as unknown: %s", sig, exc2)
        except BaseException:   # a stop mid-sweep (CancelledError): its row stays "sent", settled at the next start
            fill.error = "unknown outcome: stopped while it settled" if row_id is not None else "stopped"
            ex._record(att, fill)
            raise
        ex._record(att, fill)   # the order_attempts row (side "transfer")
        self.next_try = now + RETRY_S.get(status, 0.0)
        day = self.moved(plan.asset, now - 86_400)
        cap = self.cfg.daily_cap_sol if plan.mint is None else self.cfg.daily_cap_usdc
        amount = f"{plan.ui:,.4f} SOL" if plan.mint is None else f"${plan.ui:,.2f} USDC"
        if status == "landed":
            text = (f"Moved {amount} to your cold wallet {short(plan.destination)}"
                    + (f" (the bankroll above cold_sweep.keep_sol {self.cfg.keep_sol:g} SOL)" if plan.mint is None
                       else " (the profit vault's)")
                    + f". Signature {sig}. In the last 24 h: {day:,.4f} of a {cap:g} cap.")
            self.store.event("cold_sweep", text, mint=mint_label, ts=now,
                             data={"asset": plan.asset, "amount": plan.ui, "raw": plan.raw, "signature": sig,
                                   "destination": plan.destination})
            await notifier.send("status", text)
        elif status in ("failed", "expired", "unknown"):
            text = (f"Cold sweep of {amount} to {short(plan.destination)} "
                    + {"failed": "failed on-chain (its fee was paid; nothing moved)",
                       "expired": "didn't land before its blockhash expired (nothing moved)",
                       "unknown": "may or may not have landed: it is looked up again before any other sweep"}[status]
                    + f": {fill.error}")
            self.store.event("cold_sweep_failed", text, mint=mint_label, ts=now, data={"signature": sig})
            await notifier.send("status", text)
        return status, paid

    async def _fee(self, ex, sig: str, att: Attempt | None, fee_sol: float) -> float:
        """What it paid, from its record (the base fee and the priority fee), or what it was built to pay."""
        try:
            tx = await ex.rpc.get_transaction(sig)
            note(att, record=tx)
            fee = ((tx or {}).get("meta") or {}).get("fee")
            if fee is not None:
                return int(fee) / LAMPORTS_PER_SOL
        except Exception as exc:
            log.debug("cold sweep %s: no record yet (%s)", sig, exc)
        return fee_sol + BASE_FEE_LAMPORTS / LAMPORTS_PER_SOL
