"""A second factor Telegram doesn't hold (the Oct 26 security review, finding 5).

Someone inside the owner's Telegram account (a SIM swap, a stolen session) sees every confirmation word the bot asks
for (`yes`, `live`, the hash), so those stop slips, not attackers. With `memebot totp-setup` done, /update, /sellall,
/switch and /restart also need the 6-digit code of the owner's authenticator app (TOTP, RFC 6238: HMAC-SHA1, 30 s
steps), which lives on the phone, not in Telegram. Standard library only.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import struct
from urllib.parse import quote

ENV = "MEMEBOT_TOTP_SECRET"
STEP_S = 30
DIGITS = 6
WINDOW = 1                 # one step either side: a phone or PC clock up to ~30 s off still works
MAX_FAILS = 5              # wrong codes within FAIL_WINDOW_S that lock the commands for LOCK_S
FAIL_WINDOW_S = 600.0
LOCK_S = 600.0
CODE_RE = re.compile(r"^\d{6}$")


def new_secret() -> str:
    """160 random bits in base32 (RFC 4226 asks for at least 128), as authenticator apps take them."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _key(secret: str) -> bytes:
    s = secret.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def hotp(key: bytes, counter: int) -> str:
    """RFC 4226: the code for one counter value (TOTP's counter is the 30 s step)."""
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    return str((struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % 10 ** DIGITS).zfill(DIGITS)


def code_at(secret: str, t: float) -> str:
    """The code an authenticator app shows at unix time `t`."""
    return hotp(_key(secret), int(t // STEP_S))


def step_of(secret: str, code: str, now: float, after: int = -1) -> int | None:
    """The latest step within WINDOW of `now`, later than `after`, whose code is `code`; or None. Every step is
    compared in constant time, so the answer's timing says nothing about how close a guess was."""
    code = (code or "").strip()
    if not CODE_RE.match(code):
        return None
    key, base, found = _key(secret), int(now // STEP_S), None
    for step in range(base - WINDOW, base + WINDOW + 1):
        if hmac.compare_digest(hotp(key, step), code) and step > after:
            found = step
    return found


def uri(secret: str, account: str = "memebot") -> str:
    """The otpauth:// link an authenticator app reads (from a QR code, or typed in)."""
    return (f"otpauth://totp/memebot:{quote(account, safe='')}?secret={secret}&issuer=memebot&algorithm=SHA1"
            f"&digits={DIGITS}&period={STEP_S}")


def print_qr(link: str) -> bool:
    """The link as a QR code in the terminal, when the optional `qrcode` library is installed (pip install qrcode;
    not a dependency of the bot). Returns whether it was shown."""
    try:
        import qrcode
    except ImportError:
        return False
    try:
        qr = qrcode.QRCode(border=1)
        qr.add_data(link)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
        return True
    except Exception:   # e.g. a console that can't print the block characters: the link and key still show
        return False


class Guard:
    """The codes one bot accepts. A code works once: only a step later than the last one used passes (RFC 6238
    5.2), so a code read off the owner's Telegram chat can't be sent again. MAX_FAILS wrong codes in FAIL_WINDOW_S
    lock it for LOCK_S, the right code included: 6 digits can't be guessed in 5 tries. `state()` is kept in the
    journal, so a restart forgets neither."""

    def __init__(self, secret: str, state: dict | None = None) -> None:
        self.secret = secret
        s = state if isinstance(state, dict) else {}
        self.last_step = int(s.get("last_step", -1))
        self.fails = [float(t) for t in s.get("fails", [])]
        self.locked_until = float(s.get("locked_until", 0.0))

    def state(self) -> dict:
        return {"last_step": self.last_step, "fails": self.fails, "locked_until": self.locked_until}

    def check(self, code: str | None, now: float) -> str:
        """'ok'; 'missing' (no code given: not counted); 'wrong' (counted); 'lockout' (this wrong code locked it);
        'locked' (still locked)."""
        if now < self.locked_until:
            return "locked"
        if not code:
            return "missing"
        step = step_of(self.secret, code, now, after=self.last_step)
        if step is not None:
            self.last_step, self.fails = step, []
            return "ok"
        self.fails = [t for t in self.fails if now - t < FAIL_WINDOW_S] + [now]
        if len(self.fails) >= MAX_FAILS:
            self.locked_until, self.fails = now + LOCK_S, []
            return "lockout"
        return "wrong"
