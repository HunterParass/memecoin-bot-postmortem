"""pump.fun's developer channel, read for new posts (Nov 8; research/BOOST_FUTURE_NOV08.md).

pump.fun announces its program changes in the public Telegram channel "Pump Developer Updates"
(t.me/pump_tech_updates): 20 posts from Nov 2025 to Oct 2026, most of them 1-7 days before the change (Mayhem mode,
virtual reserves, USDC quotes, the v2 trade instructions). A rule aimed at BOOST farmers or a smaller BOOST would
most likely be posted there first, days before the buyback monitor could see it on the chain. The channel's web
preview (t.me/s/...) is public HTML and needs no key; it isn't behind pump.fun's Cloudflare wall.

Every few hours the bot fetches the preview, keeps the newest post number in the journal, and sends one message for
each batch of new posts: the number, the date and the first lines. A post that mentions the buyback (KEYWORDS) is an
"error" message (the owner reads it today); any other new post is a "status" one. Nothing here trades.
"""

from __future__ import annotations

import html
import logging
import re
import time

from ..utils.http import HttpApi

log = logging.getLogger(__name__)

CHANNEL = "pump_tech_updates"
URL = f"https://t.me/s/{CHANNEL}"
KV_KEY = "pump_channel"
KEYWORDS = ("boost", "buyback", "buy_and_burn", "buy and burn", "migrat", "graduat", "vault", "farm")
SNIPPET = 400   # characters of a post shown in the message
_POST = re.compile(r'data-post="' + CHANNEL + r'/(\d+)"')
_DATE = re.compile(r'<time datetime="([^"]+)"')
_TEXT = re.compile(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', re.S)
_TAG = re.compile(r"<[^>]+>")


class PumpChannelApi(HttpApi):
    name = "pump_channel"

    def __init__(self, **kw) -> None:
        super().__init__("https://t.me", 0.05, timeout_s=20.0, max_retries=1, **kw)

    async def page(self) -> str:
        raw = await self.get(f"/s/{CHANNEL}", raw=True)
        return (raw or b"").decode("utf-8", "replace")


def parse_posts(page: str) -> list[dict]:
    """The posts on the channel's preview page, oldest first: number, ISO date, text (tags stripped)."""
    out = []
    marks = list(_POST.finditer(page))
    for i, m in enumerate(marks):
        block = page[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(page)]
        d, t = _DATE.search(block), _TEXT.search(block)
        text = html.unescape(_TAG.sub(" ", t.group(1).replace("<br/>", "\n"))) if t else ""
        text = re.sub(r"\s+", " ", text).strip()   # one line: the message quotes it
        out.append({"n": int(m.group(1)), "date": d.group(1) if d else "", "text": text})
    return sorted(out, key=lambda p: p["n"])


def touches_boost(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in KEYWORDS)


def post_line(p: dict) -> str:
    body = p["text"] if len(p["text"]) <= SNIPPET else p["text"][:SNIPPET].rsplit(" ", 1)[0] + "…"
    return f"#{p['n']} ({p['date'][:10]}): {body}"


class PumpChannelWatch:
    def __init__(self, store, api: PumpChannelApi | None = None) -> None:
        self.store, self.api = store, api or PumpChannelApi()

    async def once(self, now: float, notifier) -> int:
        """Fetch the page, say what's new, remember the newest post. Returns how many new posts there were."""
        try:
            posts = parse_posts(await self.api.page())
        except Exception as exc:
            log.debug("pump channel read failed: %s", exc)
            return 0
        if not posts:
            return 0
        st = self.store.kv_get(KV_KEY) or {}
        newest = posts[-1]
        last = st.get("last")
        new = [p for p in posts if last is not None and p["n"] > last]
        self.store.kv_set(KV_KEY, {"last": newest["n"], "date": newest["date"], "checked_at": now,
                                   "text": newest["text"][:SNIPPET]})
        if new:
            hot = any(touches_boost(p["text"]) for p in new)
            msg = (f"pump.fun posted in its developer channel ({URL}): " + " | ".join(post_line(p) for p in new)
                   + (". It mentions the buyback or migrations: pump.fun announces program changes here days ahead, "
                      "so read it today and check the BOOST buyback line in `memebot doctor` over the next days."
                      if hot else "."))
            log.warning(msg)
            self.store.event("pump_channel", msg, ts=now)
            await notifier.send("error" if hot else "status", msg)
        return len(new)


def doctor_lines(store, now: float) -> list[tuple[bool | None, str]]:
    st = store.kv_get(KV_KEY) or {}
    if not st:
        return [(None, "pump.fun developer channel: not read yet (every few hours from t.me/s/pump_tech_updates)")]
    ago = (now - st.get("checked_at", 0)) / 3600
    stale = ago > 24
    when = time.strftime("%b %d", time.gmtime(st.get("checked_at", 0)))
    return [(None if stale else True,
             f"pump.fun developer channel: newest post #{st.get('last')} of {str(st.get('date'))[:10]}, read {when}"
             + (f" ({ago:.0f} h ago: is t.me reachable?)" if stale else ""))]
