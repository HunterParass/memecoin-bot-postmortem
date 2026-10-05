"""`memebot telegram-setup`: connect the bot to your Telegram in one go (Ideas #224).

By hand it means creating a bot with @BotFather, finding your chat id and editing two files. This checks the
token (getMe), asks you to send the new bot a message, reads your chat id from getUpdates, writes both into .env,
turns Telegram on in config.yaml and sends a test message. The token never appears on screen or in a log.
"""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Callable

import httpx

API = "https://api.telegram.org/bot{token}/{method}"
TOKEN_RE = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{20,}$")


def valid_token(token: str) -> bool:
    return bool(TOKEN_RE.match(token.strip()))


def set_env_keys(path: str | Path, values: dict[str, str]) -> None:
    """Set KEY=value lines in a .env file: replace the keys that are there, append the others, keep the rest."""
    p = Path(path)
    lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines() if p.exists() else []
    todo = dict(values)
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.lstrip().startswith("#") and key in todo:
            lines[i] = f"{key}={todo.pop(key)}"
    lines += [f"{k}={v}" for k, v in todo.items()]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


def chat_from_updates(updates: list[dict]) -> tuple[str, str] | None:
    """(chat id, who) from the newest private message to the bot, or None."""
    for u in reversed(updates):
        msg = u.get("message") or u.get("edited_message") or {}
        chat = msg.get("chat") or {}
        if chat.get("id") is not None and chat.get("type", "private") == "private":
            who = chat.get("username") or chat.get("first_name") or "you"
            return str(chat["id"]), str(who)
    return None


async def call(client: httpx.AsyncClient, token: str, method: str, **params) -> dict:
    """One Bot API call. Errors never carry the URL (it holds the token)."""
    try:
        r = await client.post(API.format(token=token, method=method), json=params or None)
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Telegram unreachable ({type(exc).__name__})") from None
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Telegram answered HTTP {r.status_code}") from None
    if not data.get("ok"):
        raise RuntimeError(data.get("description") or f"Telegram answered HTTP {r.status_code}")
    return data.get("result")


async def wait_for_chat(client: httpx.AsyncClient, token: str, timeout_s: float = 180.0,
                        clock: Callable[[], float] = time.monotonic, poll_s: float = 3.0) -> tuple[str, str] | None:
    """Poll getUpdates until someone messages the bot (or the time runs out)."""
    end, offset = clock() + timeout_s, None
    while clock() < end:
        params = {"timeout": 0} if offset is None else {"timeout": 0, "offset": offset}
        updates = await call(client, token, "getUpdates", **params) or []
        found = chat_from_updates(updates)
        if found:
            if updates:   # mark them read, so the bot's own command loop doesn't replay the setup message
                await call(client, token, "getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)
            return found
        if updates:
            offset = updates[-1]["update_id"] + 1
        await asyncio.sleep(poll_s)
    return None
