"""A message box on the computer's own screen, for things only someone at the computer can fix.

The case it's for: a laptop wakes up, the VPN didn't reconnect, and the network's web filter blocks the
sites the bot needs. Telegram and email may be blocked too, but whoever just opened the lid sees this.
Windows only (a no-op elsewhere); it runs in its own thread so the bot never waits for the OK button.
"""

from __future__ import annotations

import logging
import sys
import threading

log = logging.getLogger(__name__)

MB_ICONWARNING, MB_SETFOREGROUND, MB_TOPMOST = 0x30, 0x10000, 0x40000


def popup(title: str, text: str) -> bool:
    """Show a message box without blocking. True if one was shown."""
    if sys.platform != "win32":
        return False

    def show() -> None:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, text, title, MB_ICONWARNING | MB_SETFOREGROUND | MB_TOPMOST)
        except Exception as exc:   # no desktop (a service), or no user32: the log and the alerts still say it
            log.debug("popup: %s", exc)

    threading.Thread(target=show, name="popup", daemon=True).start()
    return True
