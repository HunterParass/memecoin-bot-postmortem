"""Logging setup: readable console output plus a rotating file log."""

from __future__ import annotations

import logging
import logging.handlers
import re
from pathlib import Path

from rich.logging import RichHandler

# Anything that looks like a long base58 secret or an api-key query param gets masked.
_SECRET_PATTERNS = [
    re.compile(r"(api-key=)[A-Za-z0-9-]+"),
    re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{80,90}\b"),  # base58 64-byte secret keys
]


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        redacted = msg
        for pat in _SECRET_PATTERNS:
            redacted = pat.sub(lambda m: (m.group(1) if m.groups() else "") + "***", redacted)
        if redacted != msg:
            record.msg = redacted
            record.args = ()
        return True


def setup_logging(log_dir: str = "logs", level: str = "INFO") -> None:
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
    redact = RedactFilter()
    for h in (console, fileh):
        h.addFilter(redact)
        root.addHandler(h)
    logging.getLogger("httpx").setLevel("WARNING")
    logging.getLogger("websockets").setLevel("WARNING")
