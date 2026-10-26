"""`memebot telegram-setup` (Ideas #224)."""

import argparse
import shutil
from pathlib import Path

import httpx
import respx

from memebot.notify.telegram_setup import chat_from_updates, set_env_keys, valid_token

TOKEN = "123456789:AAH" + "x" * 32
ROOT = Path(__file__).resolve().parents[1]


def test_env_keys_are_replaced_or_added_and_everything_else_kept(tmp_path):
    env = tmp_path / ".env"
    env.write_text("﻿# my keys\nEMAIL_ADDRESS=me@example.com\nTELEGRAM_CHAT_ID=old\n", encoding="utf-8")
    set_env_keys(env, {"TELEGRAM_CHAT_ID": "42", "TELEGRAM_BOT_TOKEN": TOKEN})
    lines = env.read_text(encoding="utf-8").splitlines()
    assert lines == ["# my keys", "EMAIL_ADDRESS=me@example.com", "TELEGRAM_CHAT_ID=42", f"TELEGRAM_BOT_TOKEN={TOKEN}"]


def test_the_newest_private_message_gives_the_chat_id():
    ups = [{"update_id": 1, "message": {"chat": {"id": -100, "type": "group"}}},
           {"update_id": 2, "message": {"chat": {"id": 777, "type": "private", "username": "hunter"}}}]
    assert chat_from_updates(ups) == ("777", "hunter")
    assert chat_from_updates([]) is None
    assert valid_token(TOKEN) and not valid_token("hello")


@respx.mock
def test_setup_checks_the_token_finds_the_chat_and_writes_both_files(tmp_path, capsys, monkeypatch):
    import time

    from memebot.cli import cmd_telegram_setup
    from memebot.notify import telegram_setup

    monkeypatch.setattr(telegram_setup, "pairing_code", lambda: "c0de")   # the owner presses Start on t.me/..?start=

    cfg = tmp_path / "config.yaml"
    shutil.copy(ROOT / "config.example.yaml", cfg)
    env = tmp_path / ".env"
    env.write_text("EMAIL_ADDRESS=me@example.com\n", encoding="utf-8")
    base = f"https://api.telegram.org/bot{TOKEN}"
    respx.post(f"{base}/getMe").mock(return_value=httpx.Response(200, json={"ok": True, "result": {"username": "mb_bot"}}))
    updates = respx.post(f"{base}/getUpdates").mock(return_value=httpx.Response(200, json={"ok": True, "result": [
        {"update_id": 9, "message": {"chat": {"id": 555, "type": "private", "first_name": "H"}, "from": {"id": 555},
                                     "date": int(time.time()), "text": "/start c0de"}}]}))
    sent = respx.post(f"{base}/sendMessage").mock(return_value=httpx.Response(200, json={"ok": True, "result": {}}))
    args = argparse.Namespace(config=str(cfg), token=TOKEN, chat_id=None, allow_update=True, env=str(env), wait=5.0)
    assert cmd_telegram_setup(args) == 0
    text = env.read_text(encoding="utf-8")
    assert "EMAIL_ADDRESS=me@example.com" in text and "TELEGRAM_CHAT_ID=555" in text and f"TELEGRAM_BOT_TOKEN={TOKEN}" in text
    yaml_text = cfg.read_text(encoding="utf-8")
    assert "telegram_enabled: true" in yaml_text and "telegram_allow_update: true" in yaml_text
    assert sent.called and updates.call_count == 2               # read the message, then marked it read
    out = capsys.readouterr().out
    assert TOKEN not in out and "Connected to H" in out


@respx.mock
def test_a_refused_token_changes_nothing(tmp_path, capsys):
    from memebot.cli import cmd_telegram_setup

    cfg = tmp_path / "config.yaml"
    shutil.copy(ROOT / "config.example.yaml", cfg)
    before = cfg.read_text(encoding="utf-8")
    respx.post(f"https://api.telegram.org/bot{TOKEN}/getMe").mock(
        return_value=httpx.Response(401, json={"ok": False, "description": "Unauthorized"}))
    args = argparse.Namespace(config=str(cfg), token=TOKEN, chat_id=None, allow_update=False,
                              env=str(tmp_path / ".env"), wait=1.0)
    assert cmd_telegram_setup(args) == 1
    assert cfg.read_text(encoding="utf-8") == before and not (tmp_path / ".env").exists()
    assert "Unauthorized" in capsys.readouterr().out
