"""Control the bot from your phone via Telegram.

Security: only messages from the chat id in TELEGRAM_CHAT_ID are obeyed.
Anything else is ignored and logged. Destructive commands need an explicit
confirmation word (`/sellall yes`).

Commands:
  /status              equity, open positions, halts, vault
  /positions           open positions with live gain
  /report              performance summary
  /pause, /resume      stop or allow NEW entries (open positions keep being managed)
  /sell <symbol|mint>  sell one position now
  /sellall yes         sell everything now
  /killswitch          engage the kill switch (reset later with `memebot reset-kill-switch`)
  /vault               profit vault balance
  /review              run the Claude trade review now
  /update [yes]        list new versions of the bot; with "yes", install them and restart
                       (needs notify.telegram_allow_update and `memebot supervise`)
  /restart yes         restart the bot (needs `memebot supervise`)
  /help
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import httpx

from ..backtest.report import build_report, trades_from_positions
from ..risk.manager import MANUAL_KILL_PREFIX

if TYPE_CHECKING:  # pragma: no cover
    from ..engine import Engine

log = logging.getLogger(__name__)

HELP = (
    "memebot commands:\n"
    "/status - equity & state\n/positions - open positions\n/report - performance\n"
    "/scorecard - the BOOST numbers that matter, next to the history\n"
    "/pause - stop new entries\n/resume - allow new entries\n/sell <symbol|mint> - sell one\n"
    "/sellall yes - sell everything\n/killswitch - stop all trading\n/vault - profit vault\n"
    "/review - run the Claude review now\n/update - new versions of the bot (/update yes installs them)\n"
    "/restart yes - restart the bot"
)


class TelegramCommander:
    def __init__(self, token: str, chat_id: str, engine: "Engine", client: httpx.AsyncClient | None = None,
                 poll_timeout: int = 25) -> None:
        self.base = f"https://api.telegram.org/bot{token}"
        self.chat_id = str(chat_id)
        self.engine = engine
        self._client = client or httpx.AsyncClient(timeout=poll_timeout + 10)
        self._owns = client is None
        self.poll_timeout = poll_timeout
        self.offset = 0
        self._stop = asyncio.Event()

    async def close(self) -> None:
        self._stop.set()
        if self._owns:
            await self._client.aclose()

    async def reply(self, text: str) -> None:
        try:
            await self._client.post(f"{self.base}/sendMessage",
                                    json={"chat_id": self.chat_id, "text": text[:4000], "disable_web_page_preview": True})
        except Exception as exc:
            log.debug("telegram reply failed: %s", exc)

    async def poll_once(self) -> int:
        """Fetch and handle pending updates. Returns the number handled."""
        r = await self._client.get(f"{self.base}/getUpdates",
                                   params={"offset": self.offset, "timeout": self.poll_timeout,
                                           "allowed_updates": '["message"]'})
        data = r.json() if r.status_code == 200 else {}
        handled = 0
        for upd in data.get("result") or []:
            self.offset = max(self.offset, int(upd.get("update_id", 0)) + 1)
            msg = upd.get("message") or {}
            chat = str((msg.get("chat") or {}).get("id", ""))
            text = (msg.get("text") or "").strip()
            if not text.startswith("/"):
                continue
            if chat != self.chat_id:
                log.warning("ignored Telegram command from unauthorized chat %s", chat)
                continue
            await self.reply(await self.handle(text))
            handled += 1
        return handled

    async def run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                await self.poll_once()
                backoff = 1.0
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.debug("telegram poll error: %s", exc)
                await asyncio.sleep(backoff)
                backoff = min(60.0, backoff * 2)

    async def handle(self, text: str) -> str:
        parts = text.split()
        cmd = parts[0].split("@")[0].lower()
        args = parts[1:]
        e = self.engine
        if cmd in ("/help", "/start"):
            return HELP
        if cmd == "/status":
            lines = [e.summary_line()]
            ok, why = e.risk.can_trade(e.clock.now())
            if not ok:
                lines.append(f"New entries blocked: {why}")
            elif pause := e.risk.pause(e.clock.now()):
                lines.append(f"Real money would be stopped ({pause}); paper keeps trading")
            for name in e.paused_strategies:
                lines.append(f"Strategy paused: {name}")
            return "\n".join(lines)
        if cmd == "/positions":
            pos = e.portfolio.open_positions()
            if not pos:
                return "No open positions."
            now = e.clock.now()
            return "\n".join(
                f"{p.symbol} [{p.strategy}] {p.gain_pct(p.last_price_usd or p.entry_price_usd):+.1f}% "
                f"| {p.entry_sol:.3f} SOL in | {(now - p.opened_at) / 60:.0f}m" for p in pos
            )
        if cmd == "/report":
            from ..portfolio.store import why_unwatched

            rep = build_report(trades_from_positions([p for p in e.portfolio.closed
                                                      if not why_unwatched(p.asleep_s, p.exit_reason)]))
            return "\n".join(rep.lines()[:3]) if rep.trades else "No closed trades yet."
        if cmd == "/scorecard":
            if e.shadow is None:
                return "BOOST is off: no scorecard."
            return "\n".join(e.shadow.scorecard(e.clock.now()))
        if cmd == "/pause":
            e.set_manual_pause(True)
            return "Paused: no new entries. Open positions are still managed. /resume to continue."
        if cmd == "/resume":
            e.set_manual_pause(False)
            return "Resumed: new entries allowed."
        if cmd == "/sell":
            if not args:
                return "Usage: /sell <symbol or mint>"
            return await e.sell_position(args[0], "manual sell (Telegram)")
        if cmd == "/sellall":
            if not args or args[0].lower() != "yes":
                return "This sells EVERY open position now. Send '/sellall yes' to confirm."
            return await e.sell_all("manual sell-all (Telegram)")
        if cmd == "/killswitch":
            e.risk.state.kill_switch = True
            e.risk.state.kill_reason = f"{MANUAL_KILL_PREFIX} via Telegram"
            e.persist_state()
            return "Kill switch ON. No new trades until you run `memebot reset-kill-switch`."
        if cmd == "/vault":
            return e.vault.line()
        if cmd == "/review":
            if e.review_hook is None:
                return "Claude review isn't configured (set ANTHROPIC_API_KEY and review.enabled)."
            e._spawn(e.review_hook())
            return "Review started; the report will arrive here when it's done."
        if cmd == "/restart":
            if not e.heartbeat_file:
                return "I'm not running under `memebot supervise`, so nothing would start me again. Not restarting."
            if not args or args[0].lower() != "yes":
                return "This restarts the bot (open positions are kept and picked up again). Send '/restart yes'."
            e.request_restart("asked for on Telegram")
            return "Restarting. The 'started' message follows in a minute or so."
        if cmd == "/update":
            return await self._update(args)
        return f"Unknown command {cmd}. /help lists commands."

    async def _update(self, args: list[str]) -> str:
        from ..utils import version

        e = self.engine
        try:
            pending = await asyncio.to_thread(version.pending_commits)
        except Exception as exc:
            return f"Couldn't check for updates: {exc}"
        if not pending:
            return "The bot is up to date."
        listing = f"{len(pending)} new version(s) of the bot:\n" + "\n".join(pending)
        if not args or args[0].lower() != "yes":
            return listing + "\n\nSend '/update yes' to install them and restart."
        if not e.cfg.notify.telegram_allow_update:
            return (listing + "\n\nUpdating from Telegram is off. Set notify.telegram_allow_update: true in "
                    "config.yaml (on the PC, once), or update by hand: `git pull`, then `memebot restart`.")
        if not e.heartbeat_file:
            return "I'm not running under `memebot supervise`, so nothing would start me again. Not updating."
        res = await asyncio.to_thread(version.pull_update)
        if not res.ok:
            return f"Not updated: {res.message}."
        if res.old == res.new:
            return "Nothing new was downloaded; the bot is up to date."
        if res.deps_changed:
            err = await asyncio.to_thread(version.install_deps)
            if err:
                return (f"Downloaded {res.message}, but installing its new libraries failed ({err}). Still "
                        f"running the old code; run `pip install -e .` on the PC, then `memebot restart`.")
        e.request_restart(f"updated from Telegram ({res.message})")
        return f"Downloaded {res.message}. Restarting on the new version; the 'started' message follows."
