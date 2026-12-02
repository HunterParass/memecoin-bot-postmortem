"""Export a cleaned, shareable copy of the bot's journal (the SQLite database) for publishing.

Run it on the PC where the bot runs, from the bot's folder, with the bot's own Python (standard library only):

    .venv\\Scripts\\python tools\\publish\\export_db.py                      (Windows)
    .venv/bin/python tools/publish/export_db.py                          (Linux/macOS)

Options: --db PATH (default data/memebot.db), --out FOLDER (default public_export), --until YYYY-MM-DD (default
2026-10-17: only rows before that day), --all (every row; see below), --no-zip.

What it does, without changing the bot's own journal:
1. Copies the journal with SQLite's online backup (safe while the bot runs, but stopping the bot first is tidier).
2. Drops the private tables: kv (settings and state), events (log lines), the vault and cold-sweep records, the
   books checks, and the order-attempt log (its error text can carry RPC addresses).
3. Cleans every remaining text value: RPC keys (api-key=...), Telegram bot tokens, e-mail addresses and Windows user
   folders are replaced.
4. Keeps only rows dated before --until (default 2026-10-17), unless --all. The rows from Oct 17, 2026 on are the
   data the project's locked tests read (certification test 3, the flow test): publishing them before those tests
   read (Jan 30, 2027 at the earliest) puts their answer in public. --all is for after that.
5. Writes MANIFEST.json (every table, its rows and date range) and DATA_README.md (what each table is, the licence),
   then zips the folder.
Nothing is uploaded: uploading is your step (README.md in this folder).
"""
import argparse
import json
import re
import sqlite3
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

DROP = ["kv", "events", "vault_sweeps", "cold_sweeps", "books_checks", "books_adjustments", "order_attempts"]
RULES = [
    (re.compile(r"(?i)(api[-_]?key=)[^&\s\"'<>]+"), r"\1REDACTED"),
    (re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b"), "TELEGRAM_TOKEN_REDACTED"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "EMAIL_REDACTED"),
    (re.compile(r"(?i)([A-Z]:(?:\\\\|\\)Users(?:\\\\|\\))[^\\\s\"'<>|:*?]+"), r"\1you"),
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"), "KEY_REDACTED"),
]
LIKE = ["%api%key%", "%@%.%", "%Users%", "%sk-ant-%", "%:AA%"]
DESCRIBE = {
    "shadow_trades": "every BOOST trigger (traded or not): its features at the trigger and how the shadow trade ended",
    "trigger_tapes": "the bonding-curve trades before each BOOST trigger",
    "price_paths": "each closed shadow trade's price, about once a second, from the trigger to the exit",
    "shadow_candles": "each settled shadow trade's 1-minute candles and graduation time",
    "decision_paths": "each coin the rule passed: its trades' prices around the decision, graduation and time stop",
    "decision_raw": "the raw trades around each decision's exit moments (slot, place in slot, transaction)",
    "late_buyers": "wallets that bought each BOOST coin in the minutes before its buy point (public on-chain data)",
    "graduates": "every pump.fun graduation the bot saw, with a 24-hour summary of its price path",
    "buyback_probes": "pump.fun's buyback as read from the chain for a sample of graduations (no prices)",
    "paper_tests": "rows of the registered paper tests: each judged coin, its paper fill and sale",
    "sd300_record": "paper test SD300's per-look wallet summaries",
    "recorder_rows": "report-only recorders (looks, fills, watches) kept for later studies",
    "observations": "tokens the bot evaluated, what they looked like and what happened next",
    "creators": "token creators' launch history (public on-chain data)",
    "launches": "launches seen",
    "funders": "wallets that funded creators (public on-chain data)",
    "wallet_funders": "first funders of wallets (public on-chain data)",
    "migration_curves": "bonding-curve snapshots around migration",
    "price_ticks": "held coins' prices, about once a second (kept 7 days by the bot)",
    "trades": "the paper account's fills (paper money only)",
    "positions": "the paper account's positions (paper money only)",
    "equity": "the paper account's equity over time (paper money only)",
    "evaluations": "the bot's evaluations of candidates",
}


def scrub(v):
    if not isinstance(v, str):
        return v
    for rx, rep in RULES:
        v = rx.sub(rep, v)
    return v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="data/memebot.db")
    ap.add_argument("--out", default="public_export")
    ap.add_argument("--until", default="2026-10-17", help="keep rows dated before this UTC day")
    ap.add_argument("--all", action="store_true", help="keep every row (only after the locked tests have read)")
    ap.add_argument("--no-zip", action="store_true")
    a = ap.parse_args()
    src = Path(a.db)
    if not src.exists():
        sys.exit(f"no journal at {src}: run this from the bot's folder or give --db")
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty: give a new --out folder")
    out.mkdir(parents=True, exist_ok=True)
    dst = out / "pumpfun_boost_journal.sqlite"
    cutoff = None if a.all else datetime.strptime(a.until, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()

    print(f"copying {src} ({src.stat().st_size / 1e9:.2f} GB) ...", flush=True)
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    d = sqlite3.connect(dst)
    s.backup(d, pages=20000)
    s.close()
    d.create_function("scrub", 1, scrub)
    tables = [r[0] for r in d.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    for t in tables:
        if t in DROP:
            d.execute(f'DROP TABLE "{t}"')
    d.commit()
    manifest = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "rows_before": None if cutoff is None else a.until, "dropped_tables": [t for t in tables if t in DROP],
                "tables": {}}
    for t in [t for t in tables if t not in DROP]:
        cols = [(r[1], (r[2] or "").upper()) for r in d.execute(f'PRAGMA table_info("{t}")')]
        names = [c for c, _ in cols]
        if cutoff is not None and "ts" in names:
            d.execute(f'DELETE FROM "{t}" WHERE ts >= ?', (cutoff,))
        for c, typ in cols:
            if typ in ("", "TEXT") or "CHAR" in typ or "CLOB" in typ:
                cond = " OR ".join(f'"{c}" LIKE ?' for _ in LIKE)
                d.execute(f'UPDATE "{t}" SET "{c}" = scrub("{c}") WHERE {cond}', LIKE)
        d.commit()
        n = d.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        rng = None
        if "ts" in names and n:
            lo, hi = d.execute(f'SELECT MIN(ts), MAX(ts) FROM "{t}"').fetchone()
            try:
                rng = [datetime.fromtimestamp(float(lo), timezone.utc).date().isoformat(),
                       datetime.fromtimestamp(float(hi), timezone.utc).date().isoformat()]
            except (TypeError, ValueError, OSError):
                rng = None
        manifest["tables"][t] = {"rows": n, "utc_days": rng, "what": DESCRIBE.get(t, "")}
        print(f"  {t}: {n:,} rows", flush=True)
    print("compacting ...", flush=True)
    d.execute("VACUUM")
    d.close()
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
    lines = [
        "# pump.fun BOOST research journal (paper trading)",
        "",
        "A cleaned copy of a paper-trading memecoin bot's journal (SQLite). It recorded pump.fun coins near graduation",
        "under the \"BOOST\" rule, every trigger traded or not, with prices, curve trades and outcomes.",
        "No real money was traded. The project's conclusion: the rule lost money on paper (see FINAL_VERDICT.md in the",
        "code repository).",
        "",
        f"Rows: {'every row' if cutoff is None else 'dated before ' + a.until + ' UTC'}. Private tables were removed and",
        "text values were cleaned of keys, e-mail addresses and user folders. Wallet addresses in the tables are public",
        "on-chain data of other traders.",
        "",
        "Most tables store one JSON document a row in a `data` column; `ts` is a Unix time (UTC).",
        "",
        "| Table | Rows | UTC days | What it holds |",
        "|---|---|---|---|",
    ]
    for t, m in manifest["tables"].items():
        days = " to ".join(m["utc_days"]) if m["utc_days"] else ""
        lines.append(f"| {t} | {m['rows']:,} | {days} | {m['what']} |")
    lines += ["", "Licence: CC BY 4.0 (credit the repository). On-chain facts are public; no third-party API responses",
              "are redistributed beyond the values the bot derived from them.", ""]
    (out / "DATA_README.md").write_text("\n".join(lines))
    if not a.no_zip:
        z = Path(str(out) + ".zip")
        print(f"zipping to {z} ...", flush=True)
        with zipfile.ZipFile(z, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as zf:
            for f in sorted(out.iterdir()):
                zf.write(f, arcname=f"{out.name}/{f.name}")
        print(f"done: {z} ({z.stat().st_size / 1e9:.2f} GB)")
    else:
        print(f"done: {out}")
    return 0


if __name__ == "__main__":
    t0 = time.time()
    rc = main()
    print(f"({time.time() - t0:.0f} s)")
    sys.exit(rc)
