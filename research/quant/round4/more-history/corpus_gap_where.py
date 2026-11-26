"""Where in a coin's life are the Corpus's missing trades? (round 4, more history, Nov 26)

For a few coins: every chain transaction that touched the bonding curve but isn't in the Corpus is decoded (public
RPC, no key), and its block time is set against the coin's first and last Corpus trade and the coin's first chain
transaction (its creation). Uses corpus_vs_chain.py's helpers.

  python -I corpus_gap_where.py DIR MINT [MINT ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I leaves the script's folder out

import duckdb  # noqa: E402

import corpus_vs_chain as cvc  # noqa: E402


def main() -> None:
    d, mints = sys.argv[1], sys.argv[2:]
    c = duckdb.connect()
    c.execute("SET threads TO 1")
    c.execute(f"CREATE VIEW t AS SELECT * FROM read_parquet('{d}/trades-00016.parquet')")
    c.execute(f"CREATE VIEW k AS SELECT * FROM read_parquet('{d}/tokens.parquet')")
    for mint in mints:
        bc, det = c.execute("SELECT bonding_curve_key, epoch(detected_at) FROM k WHERE mint = ?", [mint]).fetchall()[0]
        t0, t1 = c.execute("SELECT min(epoch(event_time)), max(epoch(event_time)) FROM t WHERE mint = ?",
                           [mint]).fetchall()[0]
        mine = {s for (s,) in c.execute("SELECT DISTINCT tx_signature FROM t WHERE mint = ?", [mint]).fetchall()}
        ch = [s for s in cvc.chain_sigs(bc, int(det) - 3600, int(t1) + 1) if s.get("err") is None]
        first_chain = min(s["blockTime"] for s in ch)
        miss = [s for s in ch if s["signature"] not in mine]
        rows = []
        for s in miss:
            ev = cvc.trade_events(s["signature"], mint)
            rows.append({"t_rel_create": s["blockTime"] - first_chain, "before_first_corpus": s["blockTime"] < t0 - 2,
                         "after_last_corpus": s["blockTime"] > t1, "trades": len(ev or [])})
        with_tr = [r for r in rows if r["trades"]]
        print(json.dumps({
            "mint": mint, "corpus_first_rel_create_s": round(t0 - first_chain, 2),
            "detected_rel_create_s": round(det - first_chain, 2), "chain_only": len(miss),
            "chain_only_with_trade": len(with_tr),
            "with_trade_before_first_corpus_trade": sum(r["before_first_corpus"] for r in with_tr),
            "with_trade_after_last": sum(r["after_last_corpus"] for r in with_tr),
            "with_trade_inside": sum(not r["before_first_corpus"] and not r["after_last_corpus"] for r in with_tr),
            "t_rel_create_of_missing_trades": sorted(r["t_rel_create"] for r in with_tr)[:40],
        }), flush=True)


if __name__ == "__main__":
    main()
