"""Keep the computer from falling asleep while the bot runs (laptop mode).

A sleeping computer can't sell, and the BOOST sale is timed to the second (300 s after graduation). This asks
the operating system to stay awake for as long as this program runs, and only that long:

  Windows  SetThreadExecutionState (no administrator rights needed; it ends with the program)
  macOS    caffeinate -i, tied to this program's process id
  Linux    nothing: servers don't sleep (a desktop can run the bot under `systemd-inhibit`)

Idle sleep only. Closing a laptop's lid, the power button or the Start menu's Sleep still put it to sleep; the
bot notices when it wakes up (engine.check_wake_once).
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys

log = logging.getLogger(__name__)

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def keep_awake() -> str | None:
    """Ask the system not to idle-sleep while this process runs. Returns what was done, or None."""
    try:
        if sys.platform == "win32":
            import ctypes

            if ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
                return "Windows won't go to sleep by itself while the bot runs (closing the lid still sleeps it)"
            return None
        if sys.platform == "darwin":
            subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return "macOS won't go to sleep by itself while the bot runs (closing the lid still sleeps it)"
    except Exception as exc:   # never let this stop the bot
        log.debug("keep awake: %s", exc)
    return None
