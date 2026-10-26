"""Keep the bot running unattended: restart it if it crashes or freezes.

`memebot supervise` starts `memebot run` as a child process and watches it:
  - crash (non-zero exit)   -> restart after a backoff (10 s, 20 s, ... up to 5 min)
  - frozen (no heartbeat for 10 min) -> kill and restart
  - stopped on purpose (exit 0, Ctrl+C) -> stop
  - refused to start (exit 2: live-trading latch or bad config; exit 3: already running)
    -> stop; restarting would not help
  - asked to restart (exit 4: `memebot restart`, or Telegram /update after pulling a new version)
    -> start it again straight away, on the code now on disk

The child notes why it was restarted in its "started" notification. Losing the
internet does NOT restart the bot: it pauses new trades by itself and carries on
when the connection is back.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger("memebot.supervisor")

EXIT_OK = 0
EXIT_REFUSED = 2
EXIT_ALREADY_RUNNING = 3
EXIT_RESTART = 4
NO_RESTART = {EXIT_OK, EXIT_REFUSED, EXIT_ALREADY_RUNNING}
RESTART_REQUEST = "restart-request"   # in the log folder: the bot stops cleanly and exits with EXIT_RESTART

HEARTBEAT_ENV = "MEMEBOT_HEARTBEAT_FILE"
RESTART_ENV = "MEMEBOT_RESTART_REASON"


class Supervisor:
    def __init__(
        self,
        run_args: list[str],
        log_dir: str = "logs",
        stall_timeout_s: float = 600.0,
        startup_grace_s: float = 300.0,
        min_backoff_s: float = 10.0,
        max_backoff_s: float = 300.0,
        healthy_after_s: float = 900.0,
        poll_s: float = 15.0,
    ) -> None:
        self.run_args = run_args
        self.log_dir = Path(log_dir)
        self.heartbeat = self.log_dir / "heartbeat"
        self.stall_timeout_s = stall_timeout_s
        self.startup_grace_s = startup_grace_s
        self.min_backoff_s = min_backoff_s
        self.max_backoff_s = max_backoff_s
        self.healthy_after_s = healthy_after_s
        self.poll_s = poll_s
        self._stop = False
        self.proc: subprocess.Popen | None = None
        self.restarts = 0
        self.started = 0.0               # when the running child was started (or the PC last woke)
        self._last_poll: float | None = None

    # ------------------------------------------------------------ helpers
    def _setup_logging(self) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(self.log_dir / "supervisor.log", maxBytes=2_000_000,
                                                  backupCount=3, encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(fh)
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("[supervisor] %(asctime)s %(message)s", "%H:%M:%S"))
        log.addHandler(sh)
        log.setLevel(logging.INFO)
        log.propagate = False

    def _heartbeat_age(self, now: float) -> float | None:
        try:
            return now - self.heartbeat.stat().st_mtime
        except OSError:
            return None

    def _terminate(self) -> None:
        p = self.proc
        if p is None or p.poll() is not None:
            return
        if sys.platform != "win32":
            p.send_signal(signal.SIGINT)  # lets the bot save its state and close cleanly
        else:
            p.terminate()
        try:
            p.wait(timeout=45)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=15)

    def _on_signal(self, signum, frame) -> None:  # pragma: no cover - signal plumbing
        self._stop = True

    def spawn(self, reason: str | None) -> subprocess.Popen:
        env = dict(os.environ)
        env[HEARTBEAT_ENV] = str(self.heartbeat)
        if reason:
            env[RESTART_ENV] = reason
        else:
            env.pop(RESTART_ENV, None)
        cmd = [sys.executable, "-m", "memebot", *self.run_args]
        log.info("starting: %s", " ".join(cmd[2:]))
        return subprocess.Popen(cmd, env=env)

    # --------------------------------------------------------------- loop
    def watch_once(self) -> tuple[int | None, str | None]:
        """Wait up to one poll interval. Returns (exit code, None) when the child exited,
        (None, reason) when it had to be killed, and (None, None) while all is well."""
        assert self.proc is not None
        try:
            return self.proc.wait(timeout=self.poll_s), None
        except subprocess.TimeoutExpired:
            pass
        now = time.time()
        if self._last_poll is not None and now - self._last_poll > 120:
            # The PC was asleep: don't mistake the gap for a frozen bot. Before the stall check: run() made it
            # after, and the stall check restarted a healthy bot at most wakes (the Oct 26 chaos test)
            log.info("the PC was asleep for %.0f min; the bot gets a fresh start", (now - self._last_poll) / 60)
            self.started = now
        self._last_poll = now
        age = self._heartbeat_age(now)
        if age is not None and now - age < self.started:
            age = None   # a heartbeat from before this child (or the wake): the file isn't deleted at a start
        if now - self.started > self.startup_grace_s and (age is None or age > self.stall_timeout_s):
            log.warning("bot looks frozen (no heartbeat for %s); restarting it",
                        "ever" if age is None else f"{age / 60:.0f} min")
            self._terminate()
            return None, "it stopped responding"
        return None, None

    def run(self) -> int:
        self._setup_logging()
        for sig in (signal.SIGTERM, getattr(signal, "SIGBREAK", None)):
            if sig is not None:
                try:
                    signal.signal(sig, self._on_signal)
                except (ValueError, OSError):
                    pass
        backoff = self.min_backoff_s
        reason: str | None = None
        while not self._stop:
            # the heartbeat file is left alone (watch_once ignores one older than this start): a second `memebot
            # supervise` deleting it made the first one kill its own healthy bot (the Oct 26 chaos test)
            started = self.started = self._last_poll = time.time()
            self.proc = self.spawn(reason)
            code: int | None = None
            try:
                while not self._stop:
                    code, killed = self.watch_once()
                    if code is not None or killed:
                        reason = killed
                        break
            except KeyboardInterrupt:
                self._stop = True
            if self._stop:
                log.info("stopping the bot")
                self._terminate()
                return EXIT_OK
            ran = time.time() - started
            if code == EXIT_RESTART:
                reason = "a restart was asked for"
                log.info("bot asked to be restarted; starting it again")
                continue
            if code is not None:
                if code in NO_RESTART:
                    log.info("bot exited with code %s; not restarting", code)
                    return code
                reason = f"it crashed with exit code {code} after {ran / 60:.0f} min"
            if ran > self.healthy_after_s:
                backoff = self.min_backoff_s
            self.restarts += 1
            log.warning("%s; restart #%d in %.0f s", reason, self.restarts, backoff)
            deadline = time.time() + backoff
            try:
                while time.time() < deadline and not self._stop:
                    time.sleep(min(1.0, deadline - time.time()))
            except KeyboardInterrupt:
                return EXIT_OK
            backoff = min(self.max_backoff_s, backoff * 2)
        return EXIT_OK
