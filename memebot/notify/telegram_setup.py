"""`memebot telegram-setup`: connect the bot to your Telegram in one go (Ideas #224).

By hand it means creating a bot with @BotFather, finding your chat id and editing two files. This checks the
token (getMe), asks you to send the new bot a message, reads your chat id from getUpdates, writes both into .env,
turns Telegram on in config.yaml and sends a test message. The token never appears on screen or in a log.
"""

from __future__ import annotations

import asyncio
import os
import re
import secrets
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
    if os.name != "nt":   # owner-only, as the wallet file is (the Oct 26 security review, finding 12)
        os.chmod(p, 0o600)


def pairing_code() -> str:
    """The one-time code `memebot telegram-setup` asks the owner to send (t.me/<bot>?start=<code>)."""
    return secrets.token_hex(4)


def chat_from_updates(updates: list[dict], code: str | None = None,
                      since: float | None = None) -> tuple[str, str] | None:
    """(chat id, who) from the newest private message to the bot, or None. With `code`, only a "/start <code>" sent
    from that chat itself, not forwarded, at or after `since` (unix time): the newest message alone could be a
    stranger's, sent up to 24 h before setup began (the Oct 26 security review, finding 4)."""
    for u in reversed(updates):
        msg = u.get("message") or ({} if code else u.get("edited_message")) or {}
        chat = msg.get("chat") or {}
        if chat.get("id") is None or chat.get("type", "private") != "private":
            continue
        if code is not None:
            sender = (msg.get("from") or {}).get("id")
            if (sender != chat["id"] or (msg.get("text") or "").strip() != f"/start {code}"
                    or any(msg.get(k) for k in ("forward_origin", "forward_date", "via_bot", "sender_chat"))):
                continue
        if since is not None and float(msg.get("date") or 0) < since - 60:   # a minute for the clocks' skew
            continue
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
                        clock: Callable[[], float] = time.monotonic, poll_s: float = 3.0, code: str | None = None,
                        since: float | None = None) -> tuple[str, str] | None:
    """Poll getUpdates until the owner's message arrives (or the time runs out): with `code`, its "/start <code>";
    only messages sent from `since` (unix time; default: now), never an older one waiting in the queue."""
    end, offset = clock() + timeout_s, None
    since = time.time() if since is None else since
    while clock() < end:
        params = {"timeout": 0} if offset is None else {"timeout": 0, "offset": offset}
        updates = await call(client, token, "getUpdates", **params) or []
        found = chat_from_updates(updates, code, since)
        if found:
            if updates:   # mark them read, so the bot's own command loop doesn't replay the setup message
                await call(client, token, "getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)
            return found
        if updates:
            offset = updates[-1]["update_id"] + 1
        await asyncio.sleep(poll_s)
    return None
