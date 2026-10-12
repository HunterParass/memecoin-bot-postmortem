"""Secrets never reach a log file, a share file or a Rich-rendered object (security audit, Oct 12)."""

import io
import logging
import os
import stat

from rich.console import Console

from memebot.config import Secrets
from memebot.execution.wallet import Wallet
from memebot.utils.logging import RedactFilter
from memebot.utils.scrub import scrub

FAKE = Secrets(anthropic_api_key="sk-ant-api03-FAKEFAKEFAKEFAKE", helius_api_key="11111111-2222-3333-4444-555555555555",
               telegram_bot_token="123456789:AAFAKEFAKEFAKEFAKEFAKEFAKEFAKEFAKEF", email_app_password="abcdefghijklmnop",
               heartbeat_url="https://hc-ping.com/99999999-8888-7777-6666-555555555555")


def test_rich_rendering_shows_names_not_values():
    buf = io.StringIO()
    Console(file=buf, width=300).print(FAKE)
    assert "anthropic_api_key" in buf.getvalue()
    assert all(v not in buf.getvalue() for v in FAKE.secret_values())


def test_log_file_traceback_and_message_are_redacted(tmp_path):
    h = logging.FileHandler(tmp_path / "x.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(message)s"))
    h.addFilter(RedactFilter(FAKE.secret_values()))
    log = logging.getLogger("memebot.leaktest")
    log.addHandler(h)
    log.propagate = False
    try:
        raise RuntimeError(f"https://mainnet.helius-rpc.com/?api-key={FAKE.helius_api_key} "
                           f"https://api.telegram.org/bot{FAKE.telegram_bot_token}/sendMessage")
    except RuntimeError:
        log.exception("failed with %s", FAKE.email_app_password)
    h.close()
    text = (tmp_path / "x.log").read_text(encoding="utf-8")
    assert "failed with ***" in text and "RuntimeError" in text
    assert all(v not in text for v in FAKE.secret_values())


def test_share_scrub_takes_out_every_secret_format():
    text = (f"helius {FAKE.helius_api_key} pw {FAKE.email_app_password} {FAKE.anthropic_api_key} "
            f"{FAKE.heartbeat_url} {list(range(64))}")
    out = scrub(text, FAKE.secret_values())
    assert all(v not in out for v in FAKE.secret_values())
    assert "<keypair>" in out


def test_new_wallet_file_is_owner_only_and_never_overwritten(tmp_path):
    p = tmp_path / "w.keypair.json"
    Wallet.generate(p)
    if os.name != "nt":
        assert stat.S_IMODE(p.stat().st_mode) == 0o600
    try:
        Wallet.generate(p)
        raise AssertionError("overwrote a wallet")
    except Exception as exc:
        assert "already exists" in str(exc)
