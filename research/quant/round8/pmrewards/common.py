"""Shared helpers: a gentle keyless HTTP client, the blinding filter and title redaction."""

import codecs
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "research-script"
CLOB = "https://clob.polymarket.com"
GAMMA = "https://gamma-api.polymarket.com"
DATA = "https://data-api.polymarket.com"

_last = [0.0]


def _wait(gap):
    dt = time.time() - _last[0]
    if dt < gap:
        time.sleep(gap - dt)
    _last[0] = time.time()


def http(url, params=None, body=None, gap=1.0, tries=6):
    """GET (or POST json when body is given), about one request a second, honouring Retry-After."""
    if params:
        url = url + "?" + urllib.parse.urlencode(params, doseq=True)
    data = None
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for k in range(tries):
        _wait(gap)
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get("Retry-After")
                time.sleep(min(120, float(ra) if ra and ra.replace(".", "").isdigit() else 5 * (k + 1)))
                continue
            if e.code in (400, 404):
                return None
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(5 * (k + 1))
    raise RuntimeError("gave up: " + url)


# Blinding: memecoin / pump.fun markets and crypto other than the four majors are dropped before any title is used.
_MEME = re.compile(r"pump|meme", re.I)
_CRYPTO = re.compile(
    r"\b(crypto|cryptocurrency|coin|coins|token|tokens|airdrop|fdv|altcoin|defi|nft|stablecoin|doge|dogecoin|"
    r"shib|pepe|bonk|wif|hype|hyperliquid|bnb|binance|cardano|ada|avax|tron|trx|sui|ton|litecoin|ltc|chainlink|"
    r"link|polkadot|dot|monad|megaeth|base|zora|bitcoin|btc|ethereum|eth|ether|solana|sol|xrp|ripple|"
    r"microstrategy|saylor|satoshi|wlfi|world liberty|delist|delisted|delisting|okx|coinbase|kraken|bybit|"
    r"tether|usdt|usdc|exchange listing)\b", re.I)
_MAJOR = re.compile(r"\b(bitcoin|btc|ethereum|eth|ether|solana|sol|xrp|ripple)\b", re.I)
_CRYPTO_WORDS_ONLY_MAJOR = re.compile(r"\b(bitcoin|btc|ethereum|eth|ether|solana|sol|xrp|ripple|crypto|"
                                      r"cryptocurrency|microstrategy|saylor|satoshi|stablecoin|etf|etfs)\b", re.I)


def blinded_out(text, tags=()):
    """True when the market must be dropped (memecoin / pump.fun, or crypto other than BTC, ETH, SOL, XRP)."""
    t = text or ""
    if _MEME.search(t) or any(_MEME.search(x or "") for x in tags):
        return True
    crypto_tag = any((x or "").lower() in ("crypto", "cryptocurrency", "memecoins", "altcoins") for x in tags)
    hits = {m.group(0).lower() for m in _CRYPTO.finditer(t)}
    if not hits and not crypto_tag:
        return False
    if not _MAJOR.search(t):
        return True
    # names a major: drop when it also names any non-major crypto word (e.g. "BTC or DOGE")
    for m in _CRYPTO.finditer(t):
        if not _CRYPTO_WORDS_ONLY_MAJOR.fullmatch(m.group(0)):
            return True
    return False


# Model names and identifiers, stored encoded so they never appear in any file in plain text.
_ENC = ['pungtcg', 'tcg', 'pynhqr', 'trzvav', 'trzzn', 'tebx', 'yynzn', 'zvfgeny', 'zvkgeny', 'qrrcfrrx', 'djra',
        'bchf', 'fbaarg', 'unvxh', 'snoyr', 'oneq', 'pbcvybg', 'reavr', 'xvzv', 'tyz', 'fben', 'qnyy-r', 'zvqwbhearl',
        'pbqrk', 'b1', 'b3', 'b4', 'b3-zvav', 'b4-zvav', 'cuv-4', 'arzbgeba', 'pbzznaq-e', 'crecyrkvgl fbane',
        'qbhonb', 'uhalhna', 'zvavznk']
_WORDS = sorted({codecs.decode(x, "rot13") for x in _ENC}, key=len, reverse=True)
_RED = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(w) for w in _WORDS) + r")([-\s]?[0-9][0-9a-z.\-]*)?(?![a-z])",
                  re.I)


def redact(s):
    """Replace model names (and a version suffix) with [model]."""
    if not s:
        return s
    return _RED.sub("[model]", s)


def load(path):
    with open(path) as f:
        return json.load(f)


def save(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f)
