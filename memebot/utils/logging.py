"""Logging setup: readable console output plus a rotating file log."""

from __future__ import annotations

import logging
import logging.handlers
import re
from pathlib import Path

from rich.logging import RichHandler

# Anything that looks like a long base58 secret or an api-key query param gets masked.
_SECRET_PATTERNS = [
    re.compile(r"((?:api[-_]?key|token)=)[^&\s'\"]+", re.IGNORECASE),
    re.compile(r"(api\.telegram\.org/bot)[^/\s'\"]+"),            # the bot token is in the URL path
    re.compile(r"(hc-ping\.com/)[\w-]+"),                           # HEARTBEAT_URL
    re.compile(r"sk-ant-[\w-]+"),                                    # ANTHROPIC_API_KEY
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{80,90}\b"),                 # base58 64-byte secret keys
    re.compile(r"\[\s*(?:\d{1,3}\s*,\s*){63}\d{1,3}\s*\]"),           # a JSON keypair file's contents
]


def redact(text: str, literals: list[str] | tuple[str, ...] = ()) -> str:
    for s in literals:
        text = text.replace(s, "***")
    for pat in _SECRET_PATTERNS:
        text = pat.sub(lambda m: (m.group(1) if m.groups() else "") + "***", text)
    return text


class RedactFilter(logging.Filter):
    def __init__(self, literals: list[str] | tuple[str, ...] = ()) -> None:
        super().__init__()
        self.literals = list(literals)   # the actual secret values from .env: caught whatever their format

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        redacted = redact(msg, self.literals)
        if redacted != msg:
            record.msg = redacted
            record.args = ()
        if record.exc_info and not record.exc_text:   # tracebacks never went through the filter (file log)
            record.exc_text = redact(logging.Formatter().formatException(record.exc_info), self.literals)
        return True


def setup_logging(log_dir: str = "logs", level: str = "INFO", secrets: list[str] | tuple[str, ...] = ()) -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        root.removeHandler(h)
    console = RichHandler(rich_tracebacks=True, show_path=False, markup=False)
    console.setLevel(level)
    fileh = logging.handlers.RotatingFileHandler(
        Path(log_dir) / "memebot.log", maxBytes=10_000_000, backupCount=5, encoding="utf-8"   # coin names hold emoji
    )
    fileh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    fileh.setLevel("DEBUG")
    redactor = RedactFilter(secrets)
    for h in (console, fileh):
        h.addFilter(redactor)
        root.addHandler(h)
    logging.getLogger("httpx").setLevel("WARNING")
    logging.getLogger("websockets").setLevel("WARNING")
