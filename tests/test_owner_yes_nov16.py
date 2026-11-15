"""Nov 16, the owner's yes to research/DECISION_PLAYBOOK_NOV15.md and research/PAPER_GAP_NOV15.md: the certification's
and the below-the-plan warning's verdicts alone (memebot/today.py, `memebot verdicts`, Engine.verdicts_once: words,
never a score or a result) and the status line that leads with the wallet plus the vault."""

import json
import subprocess
from types import SimpleNamespace

from memebot import today
from memebot.cli import main
from memebot.notify.base import Notifier
from memebot.portfolio.store import Store

from .test_engine import make_engine

CERT = ("  real-money certification (outside review, Oct 15): score 3.21, GO needs 240; ... "
        "[test 3 since Nov 02, ...] -> ")


def test_the_verdicts_are_read_off_the_reports_lines_and_nothing_else():
    assert today.cert_word([CERT + "not yet"]) == "not yet"
    assert today.cert_word([CERT + "GO by this test (the current gate still decides)"]) == "GO"
    assert today.cert_word([CERT + "STOPPED: the test's history can't be trusted"]) == "STOPPED"
    assert today.cert_word(["  real-money certification (outside review, Oct 15): starts at the bot's next restart"]) \
        == "not started"
    warn = "  below the plan (report only, against +3% a buy at the audited costs): 2.10 after 8 days from 2026-11-08"
    assert today.warning_word([warn]) == "not fired"
    assert today.warning_word([warn, "  BELOW THE PLAN since 2026-12-03: the edge is probably under"]) == \
        "FIRED since 2026-12-03"
    assert today.warning_word([]) == "not started"
    assert today.warning_word(["  below the plan (report only): not shown, its bar was set at the book's default"]) \
        == "not shown (other costs)"
    line = today.verdict_line({"cert": "not yet", "test": 3, "warning": "not fired"})
    assert line == "verdict: certification not yet (test 3), warning not fired"
    assert not any(ch.isdigit() for ch in line.replace("test 3", ""))       # words only


def test_one_message_the_day_a_verdict_turns():
    nothing = {"cert": "not yet", "test": 3, "warning": "not fired"}
    assert today.verdict_message(None, nothing) is None
    assert today.verdict_message(nothing, dict(nothing)) is None
    go = today.verdict_message(nothing, {**nothing, "cert": "GO"})
    assert go.startswith("Certification says GO (test 3)") and "No real money yet" in go
    assert "withdrawn" in today.verdict_message({**nothing, "cert": "GO"}, nothing)
    assert "STOPPED" in today.verdict_message(nothing, {**nothing, "cert": "STOPPED"})
    fired = today.verdict_message(nothing, {**nothing, "warning": "FIRED since 2026-12-03"})
    assert fired.startswith("The below-the-plan warning fired")
    assert today.verdict_message({**nothing, "warning": "FIRED since 2026-12-03"},
                                 {**nothing, "warning": "FIRED since 2026-12-03"}) is None


def test_today_shows_the_verdict_line_first_on_the_second_health_line():
    lines = today.health_lines([], 30.0, "verdict: certification not yet (test 3), warning not fired")
    assert lines[1].strip().startswith("verdict: certification not yet")
    assert today.health_lines([], 30.0)[1].strip() == "(no BOOST data)"


def test_memebot_verdicts_on_a_fresh_journal(tmp_path, capsys):
    db = tmp_path / "j.db"
    Store(str(db)).conn.close()
    cfgf = tmp_path / "config.yaml"
    cfgf.write_text(f"storage:\n  db_path: {db}\n")
    assert main(["--config", str(cfgf), "verdicts"]) == 0
    v = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert v["cert"] == "not started" and v["warning"] == "not started" and set(v) == {"cert", "test", "warning", "at"}


class Notes(Notifier):
    def __init__(self):
        super().__init__()
        self.sent = []

    async def send(self, kind, text):
        self.sent.append((kind, text))


async def test_the_bot_keeps_the_words_and_says_so_once(tmp_path, monkeypatch):
    eng, _, _ = make_engine()
    eng.shadow = object()
    eng.cfg.storage.db_path = str(tmp_path / "j.db")
    eng.notifier = Notes()
    answers = iter([{"cert": "not yet", "test": 3, "warning": "not fired", "at": 1.0},
                    {"cert": "GO", "test": 3, "warning": "not fired", "at": 2.0},
                    {"cert": "GO", "test": 3, "warning": "not fired", "at": 3.0}])
    seen = []

    def fake_run(argv, **kw):
        seen.append(argv)
        return SimpleNamespace(returncode=0, stdout=(json.dumps(next(answers)) + "\n").encode())

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert await eng.verdicts_once() == 1 and eng.notifier.sent == []
    assert eng.store.kv_get(today.VERDICTS_KV)["cert"] == "not yet"
    assert await eng.verdicts_once() == 1
    [(kind, text)] = eng.notifier.sent
    assert kind == "status" and text.startswith("Certification says GO")
    assert await eng.verdicts_once() == 1 and len(eng.notifier.sent) == 1          # said once
    assert seen[0][1:3] == ["-m", "memebot"] and "verdicts" in seen[0]             # its own process
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: SimpleNamespace(returncode=1, stdout=b""))
    assert await eng.verdicts_once() == 0 and eng.store.kv_get(today.VERDICTS_KV)["cert"] == "GO"
    eng.cfg.notify.verdicts = False
    assert await eng.verdicts_once() == 0


def test_the_status_line_leads_with_wallet_plus_vault():
    eng, _, _ = make_engine()
    eng.sol_price = 100.0
    eq = eng.portfolio.equity_sol(eng.sol_price)
    assert eng.summary_line().startswith(f"total {eq:.3f} SOL | open")
    eng.vault.state.stable_usd, eng.vault.state.sweeps, eng.vault.state.swept_sol = 150.0, 3, 1.4
    line = eng.summary_line()
    assert line.startswith(f"total {eq + 1.5:.3f} SOL (wallet {eq:.3f} + vault 1.500) | open")   # at today's price
    assert "vault $150.00 USDC (3 sweeps" in line


def test_the_crowd_watch_sees_the_curves_finisher_nov16():
    """research/PUMP_CHANGES_NOV15.md item 1: since Oct 8 the buy that completes a curve lands in the migration's own
    second and can buy on into the pool. v1 cut it from the late buyers and took its bag before its buy."""
    import asyncio
    import base64
    import struct

    from solders.pubkey import Pubkey

    from memebot.constants import TOKEN_PROGRAM
    from memebot.data.pool_price import bonding_curve_address
    from memebot.data.solana_rpc import derive_ata
    from memebot.strategy import crowd_watch as cw
    from memebot.strategy.boost import GRAD_PRICE_SOL

    from .test_crowd_watch_nov07 import SLOT0, T0, Rpc, Tape, coin

    mint, a, b, trades, acc = coin()
    f = str(Pubkey.new_unique())
    acc[f] = derive_ata(f, mint, TOKEN_PROGRAM)
    trades = trades + [[T0, f, True, 3.0, 2e6, 0.99 * GRAD_PRICE_SOL]]     # the completing buy, the migration's second

    class Chain(Rpc):
        async def call(self, method, params):
            if method == "getAccountInfo" and params[0] == bonding_curve_address(mint):
                data = bytearray(166)
                struct.pack_into("<Q", data, cw.POST_COMPLETE_BASE_OUT_AT, 5_000 * 10**6)   # 5,000 tokens into the pool
                return {"value": {"data": [base64.b64encode(bytes(data)).decode(), "base64"]}}
            return await super().call(method, params)

        async def get_signatures(self, address, limit=100):
            if address == acc[f]:
                return [{"signature": "f1", "slot": SLOT0, "blockTime": T0, "err": None},
                        {"signature": "f2", "slot": SLOT0 + 100, "blockTime": T0 + 50, "err": None}]
            return await super().get_signatures(address, limit)

        async def get_transaction(self, sig):
            if sig in ("f1", "f2"):
                pre, post = {"f1": (0, 7_000_000), "f2": (7_000_000, 0)}[sig]
                tb = lambda amt: [{"owner": f, "mint": mint, "uiTokenAmount": {"amount": str(amt)}}]  # noqa: E731
                return {"meta": {"preTokenBalances": tb(pre), "postTokenBalances": tb(post)}}
            return await super().get_transaction(sig)

    w = cw.CrowdWatch(None, Chain(mint, a, b, acc), Tape(trades))
    assert asyncio.run(w.post_complete_tokens(mint)) == 5_000
    d = asyncio.run(w.read_coin(mint, T0))
    assert d["v"] == 2 and d["late_n"] == 3 and d["followed"] == 3
    assert d["out_294"] == (600_000 + 7_000_000) / (2_000_000 + 7_000_000)   # its bag after its buy, all sold at 50 s
    assert d["dumpers"] == 2
