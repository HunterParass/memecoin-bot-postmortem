"""research/chain_gaps_check.py (Nov 6): the on-chain finder's blind spots, mechanism only. The ages come from each
curve's oldest signature on a fake node; nothing about a result may be printed (the blinding rules)."""

import importlib.util
from dataclasses import asdict
from pathlib import Path

from memebot.portfolio.store import Store

from .test_report_audit_oct11 import shadow

RESEARCH = Path(__file__).resolve().parent.parent / "research"
spec = importlib.util.spec_from_file_location("chain_gaps_check", RESEARCH / "chain_gaps_check.py")
cg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cg)
DAY = 1793404800.0   # 2026-10-31 00:00 UTC


class FakeNode:
    """getSignaturesForAddress for three curves: one created 30 min before its trigger (one page), one 20 h before
    (the first full page already reaches past 12 h), one whose pages never end."""

    def __init__(self, curves):
        self.young, self.old, self.busy = curves
        self.calls = 0

    async def call(self, method, params):
        self.calls += 1
        curve = params[0]
        if curve == self.young:
            return [{"signature": "y", "blockTime": DAY + 3600 - 1800}]
        if curve == self.old:
            return [{"signature": f"o{i}", "blockTime": DAY + 3600 - 20 * 3600} for i in range(1000)]
        return [{"signature": f"b{self.calls}-{i}", "blockTime": DAY + 3500} for i in range(1000)]


def journal(tmp_path):
    store = Store(str(tmp_path / "j.db"))
    rows = []
    for i in range(3):
        t = shadow(i, DAY + 3600, 234.5 if i else -56.7, reason="sold into BOOST")
        t.features.update(scan_source="chain", age_min=None, below_peak_pct=0.0,
                          chain={"first_frac": 0.30 if i == 0 else 0.55},
                          buy_decided_frac=0.86, buy_fill_frac=0.87 + i / 100, buy_price_src="chain")
        rows.append(asdict(t))
    store.shadow_upsert(rows)
    store.conn.close()
    return [r["mint"] for r in rows]


def test_entries_blind_highs_and_ages_without_a_result(tmp_path, capsys):
    from memebot.data.pool_price import bonding_curve_address

    mints = journal(tmp_path)
    rows = cg.journal(str(tmp_path / "j.db"), DAY)
    assert cg.blind_highs(rows) == {"triggers": 3, "with_first": 3, "blind": 2 / 3, "blind_at_zero": 1.0}
    assert cg.entries(rows)["fill_median"] == 0.88
    # the shadow helper's mints aren't real addresses: map each to a real curve for the fake node
    real = ["So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "Es9vMFrzaCERmJfrF4H2FYD4KLNyZ7ZbZ7a9xJ3xU2Pq"]
    for r, m in zip(rows, real):
        r["mint"] = m
    node = FakeNode([bonding_curve_address(m) for m in real])
    got = cg.asyncio.run(cg.ages(rows, 3, 4, node))
    assert got["young"] == 1 and got["old"] == 1 and got["unknown"] == 1 and got["of_unknown"] == 3
    assert node.calls == 1 + 1 + 4      # one page, one page past 12 h, the page cap
    assert cg.main(["--db", str(tmp_path / "j.db"), "--since", "2026-10-31"]) == 0
    out = capsys.readouterr().out
    assert "1. ENTRIES" in out and "2. HIGHS" in out and mints
    for leak in ("234", "56.7", "sold into", "graduated"):
        assert leak not in out


def test_a_refused_request_is_asked_again(monkeypatch):
    """Nov 6: with the bot on the same key most lookups were refused: each one waits and asks again."""
    monkeypatch.setattr(cg, "RETRY_WAITS", (0.0, 0.0, 0.0))

    class Flaky:
        calls = 0

        async def call(self, method, params):
            self.calls += 1
            if self.calls < 3:
                raise RuntimeError("HTTP 429")
            return [{"signature": "y", "blockTime": DAY}]

    node = Flaky()
    assert cg.asyncio.run(cg.created(node, "x", DAY + 600, 2)) == ("young", 600 / 3600)
    assert node.calls == 3
