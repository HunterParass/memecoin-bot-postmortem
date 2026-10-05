"""Take personal details out of text before it leaves the computer (`memebot share`, Ideas #225)."""

from __future__ import annotations

import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_SECRET = re.compile(r"([?&](?:api[-_]?key|token|key)=)[^&\s]+", re.IGNORECASE)
TELEGRAM_TOKEN = re.compile(r"\b\d{6,}:[A-Za-z0-9_-]{30,}\b")
BASE58 = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,88}\b")   # wallet / coin addresses, signatures, base58 keys
LONG_HEX = re.compile(r"\b[0-9a-fA-F]{40,}\b")             # API keys and secrets in hex
ENV_LINE = re.compile(r"^(\s*[A-Z][A-Z0-9_]*(?:KEY|TOKEN|PASSWORD|SECRET|URL)\s*=\s*)\S.*$", re.MULTILINE)


def scrub(text: str) -> str:
    """Emails, secrets in URLs, Telegram tokens, base58 addresses and keys, long hex strings and KEY=value lines
    become placeholders. Coin symbols, numbers and the bot's own words stay."""
    text = ENV_LINE.sub(r"\1<hidden>", text)
    text = EMAIL.sub("<email>", text)
    text = URL_SECRET.sub(r"\1<hidden>", text)
    text = TELEGRAM_TOKEN.sub("<telegram token>", text)
    text = BASE58.sub("<address>", text)
    return LONG_HEX.sub("<hex>", text)
