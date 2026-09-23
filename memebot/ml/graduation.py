"""Launch-time graduation model: will a new pump.fun token reach PumpSwap within 24h?

Trained on the public RED-PUMP-2026 dataset (860k launches, Zenodo, CC-BY-4.0)
or on the bot's own launch history. Only uses facts known at launch, so the
same features can be computed live the moment a token is created:
  dev buy size, socials in the metadata (Telegram was the strongest signal
  in the 2026 survival study: 8.9x graduation lift), name/ticker shape,
  time of day, and the creator's history (prior launches and graduations).

Live use: the curve strategy only starts watching (and paying for trade
streams on) launches whose predicted graduation probability is a multiple of
the base rate (`ml.min_graduation_lift`).

The RED-PUMP schema wasn't available when this was written, so the importer
matches many plausible column names. Unknown names can be mapped with
`--map our_field=their_column`.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

from ..constants import PUMP_TOTAL_SUPPLY_TOKENS

GRAD_FEATURES = [
    "dev_buy_pct", "dev_buy_sol", "has_telegram", "has_twitter", "has_website", "n_socials",
    "name_len", "symbol_len", "desc_len", "symbol_all_caps", "name_has_digit",
    "hour_sin", "hour_cos", "dow_sin", "dow_cos",
    "creator_prior_launches", "creator_prior_grads", "creator_log_gap_s", "mcap_sol", "mayhem", "cashback",
]

ALIASES: dict[str, list[str]] = {
    "mint": ["mint", "mint_address", "token", "token_address", "address", "ca", "token_mint"],
    "ts": ["created_at", "create_time", "created_ts", "creation_ts", "timestamp", "block_time", "blockTime",
           "ts", "launch_ts", "created", "launch_time"],
    "creator": ["creator", "dev", "deployer", "traderPublicKey", "user", "creator_wallet", "dev_wallet"],
    "dev_buy_tokens": ["initial_buy", "initialBuy", "dev_buy_tokens", "initial_buy_tokens", "dev_buy"],
    "dev_buy_sol": ["sol_amount", "solAmount", "initial_buy_sol", "dev_buy_sol"],
    "twitter": ["twitter", "has_twitter", "twitter_url", "x"],
    "telegram": ["telegram", "has_telegram", "telegram_url", "tg"],
    "website": ["website", "has_website", "website_url", "web"],
    "name": ["name", "token_name"],
    "symbol": ["symbol", "ticker"],
    "description": ["description", "desc"],
    "mcap_sol": ["market_cap_sol", "marketCapSol", "initial_mcap_sol", "mcap_sol"],
    "mayhem": ["is_mayhem_mode", "mayhem", "is_mayhem"],
    "cashback": ["is_cashback_coin", "cashback", "is_cashback"],
    "graduated": ["graduated", "is_graduated", "outcome", "label", "terminal_state", "terminal_label",
                  "status", "complete", "graduated_24h", "terminal_outcome"],
}
NESTED_KEYS = ("metadata", "meta", "socials", "links", "token", "launch", "event")


def _open(path: str | Path) -> io.TextIOBase:
    p = str(path)
    return gzip.open(p, "rt", encoding="utf-8") if p.endswith(".gz") else open(p, encoding="utf-8")


def _flatten(d: dict) -> dict:
    out = dict(d)
    for k in NESTED_KEYS:
        v = d.get(k)
        if isinstance(v, dict):
            for kk, vv in v.items():
                out.setdefault(kk, vv)
    return out


def _pick(row: dict, field: str, field_map: dict[str, str]) -> Any:
    if field in field_map:
        return row.get(field_map[field])
    for name in ALIASES[field]:
        if name in row and row[name] not in (None, ""):
            return row[name]
    return None


def parse_ts(v: Any) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace(".", "", 1).isdigit()):
        x = float(v)
        return x / 1000.0 if x > 1e11 else x  # milliseconds -> seconds
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_bool_outcome(v: Any) -> int | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v > 0)
    s = str(v).strip().lower()
    if s in ("1", "true", "yes", "y", "complete", "completed", "migrated") or "grad" in s:
        return 0 if s.startswith(("not", "non", "un")) else 1
    if s in ("0", "false", "no", "n") or any(w in s for w in ("time", "dead", "abandon", "fail", "expired")):
        return 0
    return None


def _truthy(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v > 0)
    s = str(v).strip()
    return float(bool(s) and s.lower() not in ("0", "false", "none", "null", "no"))


def normalize(row: dict, field_map: dict[str, str] | None = None) -> dict:
    fm = field_map or {}
    r = _flatten(row)
    out = {f: _pick(r, f, fm) for f in ALIASES}
    out["ts"] = parse_ts(out["ts"])
    out["graduated"] = parse_bool_outcome(out["graduated"])
    return out


def graduation_features(rec: dict) -> dict[str, float]:
    """Launch-time features. `rec` uses the normalized field names from ALIASES plus the
    creator_* history fields."""
    f: dict[str, float] = {}
    tokens = rec.get("dev_buy_tokens")
    try:
        f["dev_buy_pct"] = 100.0 * float(tokens) / PUMP_TOTAL_SUPPLY_TOKENS if tokens is not None else float("nan")
    except (TypeError, ValueError):
        f["dev_buy_pct"] = float("nan")
    try:
        f["dev_buy_sol"] = float(rec["dev_buy_sol"]) if rec.get("dev_buy_sol") is not None else float("nan")
    except (TypeError, ValueError):
        f["dev_buy_sol"] = float("nan")
    tg, tw, web = _truthy(rec.get("telegram")), _truthy(rec.get("twitter")), _truthy(rec.get("website"))
    f.update(has_telegram=tg, has_twitter=tw, has_website=web, n_socials=tg + tw + web)
    name, sym, desc = str(rec.get("name") or ""), str(rec.get("symbol") or ""), str(rec.get("description") or "")
    f["name_len"], f["symbol_len"], f["desc_len"] = float(len(name)), float(len(sym)), float(min(len(desc), 1000))
    f["symbol_all_caps"] = float(bool(sym) and sym.isupper())
    f["name_has_digit"] = float(any(ch.isdigit() for ch in name))
    ts = rec.get("ts")
    if ts:
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        h = dt.hour + dt.minute / 60
        f["hour_sin"], f["hour_cos"] = math.sin(2 * math.pi * h / 24), math.cos(2 * math.pi * h / 24)
        f["dow_sin"], f["dow_cos"] = math.sin(2 * math.pi * dt.weekday() / 7), math.cos(2 * math.pi * dt.weekday() / 7)
    else:
        for k in ("hour_sin", "hour_cos", "dow_sin", "dow_cos"):
            f[k] = float("nan")
    f["creator_prior_launches"] = float(rec.get("creator_prior_launches") or 0)
    f["creator_prior_grads"] = float(rec.get("creator_prior_grads") or 0)
    gap = rec.get("creator_gap_s")
    f["creator_log_gap_s"] = math.log10(gap + 1) if gap is not None else float("nan")
    try:
        f["mcap_sol"] = float(rec["mcap_sol"]) if rec.get("mcap_sol") is not None else float("nan")
    except (TypeError, ValueError):
        f["mcap_sol"] = float("nan")
    f["mayhem"], f["cashback"] = _truthy(rec.get("mayhem")), _truthy(rec.get("cashback"))
    return f


def iter_jsonl(path: str | Path) -> Iterator[dict]:
    with _open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def load_outcomes_csv(path: str | Path, field_map: dict[str, str] | None = None) -> dict[str, int]:
    out: dict[str, int] = {}
    with _open(path) as fh:
        for row in csv.DictReader(fh):
            n = normalize(row, field_map)
            if n["mint"] and n["graduated"] is not None:
                out[n["mint"]] = n["graduated"]
    return out


def detect_fields(rows: Iterable[dict], limit: int = 50) -> list[str]:
    keys: set[str] = set()
    for i, r in enumerate(rows):
        keys.update(_flatten(r).keys())
        if i >= limit:
            break
    return sorted(keys)


def build_dataset(records: Iterable[dict], outcomes: dict[str, int] | None = None, grad_known_after_s: float = 86_400.0):
    """Sort launches by time and compute leakage-free creator history features.

    A prior launch only counts as a known graduation once `grad_known_after_s`
    has passed since it launched (we'd only have learned the outcome then).
    Returns X, y, ts, feature names.
    """
    recs = []
    for r in records:
        if r.get("ts") is None or not r.get("mint"):
            continue
        y = outcomes.get(r["mint"]) if outcomes is not None else r.get("graduated")
        if y is None:
            continue
        r["graduated"] = int(y)
        recs.append(r)
    recs.sort(key=lambda r: r["ts"])
    launches: dict[str, list[tuple[float, int]]] = defaultdict(list)
    X, Y, T = [], [], []
    for r in recs:
        creator = r.get("creator") or ""
        hist = launches[creator] if creator else []
        r["creator_prior_launches"] = len(hist)
        r["creator_prior_grads"] = sum(g for t, g in hist if t + grad_known_after_s <= r["ts"])
        r["creator_gap_s"] = (r["ts"] - hist[-1][0]) if hist else None
        feats = graduation_features(r)
        X.append([feats[n] for n in GRAD_FEATURES])
        Y.append(r["graduated"])
        T.append(r["ts"])
        if creator:
            hist.append((r["ts"], r["graduated"]))
    return X, Y, T, list(GRAD_FEATURES)


def load_redpump(launches_path: str | Path, outcomes_path: str | Path | None = None,
                 field_map: dict[str, str] | None = None, limit: int | None = None):
    outcomes = load_outcomes_csv(outcomes_path, field_map) if outcomes_path else None
    recs = []
    for i, raw in enumerate(iter_jsonl(launches_path)):
        if limit and i >= limit:
            break
        recs.append(normalize(raw, field_map))
    return recs, outcomes
