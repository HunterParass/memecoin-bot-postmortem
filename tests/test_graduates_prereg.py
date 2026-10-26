"""research/graduates_test.py (research/GRADUATES_PREREG.md, Oct 26): the registered tests on the journal's graduates
table, their plumbing and every verdict on a made-up journal (and a made-up chain) before the real one is read."""

import importlib.util
import json
from pathlib import Path

import httpx
import respx

from memebot.config import Config
from memebot.portfolio.store import Store
from memebot.strategy.boost import ShadowBook

from .test_report_audit_oct11 import shadow

spec = importlib.util.spec_from_file_location("graduates_test",
                                              Path(__file__).resolve().parent.parent / "research" / "graduates_test.py")
gt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gt)
gt.DRAWS = 400

DAY = 86400.0
T0 = gt.START + 3600          # the first buy, an hour into the window


def give_up(i, at, ret=-92.0):
    """A rule buy the shadow book sold on the curve at the 2 h time stop (bought at 0.86x the graduation price)."""
    t = shadow(i, at, ret, grad=False, exit_after=7200.0)
    t.entry_ts = at
    return t


def follow(store, mint, g, x5m=1.0, done=True, failed=False, **more):
    store.graduate_put(mint, g, {"pool": "P" + mint})
    if failed:                                                      # six reads that found nothing: given up
        store.graduate_update(mint, {"pool": "P" + mint, "tries": 6}, done=True)
    elif done:
        a = {"x5m": x5m, "x30m": 0.1, "x1h": 0.08, "x6h": 0.07, "x24h": 0.06, "max_x": max(1.2, x5m),
             "max_at_min": 3.0, "min_x": 0.05, "last_min": 900.0, "minutes": 120,
             "c15": [0.1] * 96, **more}
        store.graduate_update(mint, {"pool": "P" + mint, "tries": 1, "after24": a}, done=True)


def chain(x24=0.07, unread=(), complete=()):
    """A made-up chain: every curve at `x24` the graduation price 24 h after its buy, except the listed mints."""
    calls = []

    def curve_at(mint, ts):
        calls.append((mint, ts))
        if mint in unread:
            return None, None
        if mint in complete:
            return "complete", None
        return "x", x24
    curve_at.calls = calls
    return curve_at


def journal(path, n, late_every=0, x5m=1.0, days_up=None, unresolved=0, before_start=0, late_after_s=4 * 3600.0,
            ret=-92.0, extra=None, failed=0, table_from=None):
    """`n` give-ups over the window, 12 a day; every `late_every`-th graduates `late_after_s` after its buy (x5m);
    the scanner up the whole time unless `days_up` (a set of day numbers) says otherwise."""
    store = Store(str(path))
    book = ShadowBook(Config().strategies.boost, store)
    follow(store, "FIRST", gt.START - 3600 if table_from is None else table_from)   # the table's first row
    for k in range(before_start):                                   # before the window: never read
        t = give_up(10**5 + k, gt.START - DAY + k * 60, ret)
        book.trades.append(t)
        follow(store, t.mint, t.ts + 3600, x5m=5.0)
    for i in range(n):
        at = T0 + (i // 12) * DAY + (i % 12) * 7200
        t = give_up(i, at, ret)
        book.trades.append(t)
        if late_every and i % late_every == 0:
            follow(store, t.mint, at + late_after_s, x5m=x5m, done=i >= unresolved * late_every,
                   failed=unresolved * late_every <= i < (unresolved + failed) * late_every)
    if extra:
        extra(book, store)
    book._persist(book.trades)
    end = T0 + (n // 12 + 4) * DAY
    follow(store, "NEWEST", end)                                    # the journal's newest graduation
    for d in range(-2, n // 12 + 6):
        if days_up is None or d in days_up:
            a = gt.START + d * DAY
            store.event("opp", "up", None, data={"v": 2, "stage": "up", "from": a, "to": a + DAY, "ok_s": DAY},
                        ts=a + DAY)
    store.conn.commit()
    store.conn.close()


def run(tmp_path, *a, curve=None, **kw):
    db = tmp_path / "j.db"
    if db.exists():
        db.unlink()
    journal(db, *a, **kw)
    d = gt.load(str(db), str(tmp_path / "none.yaml"))
    verdict, lines = gt.run_test(d, curve or chain())
    return verdict, lines[:lines.index(next(x for x in lines if x.startswith("  reported only")))]


def test_h1_parks_when_the_late_graduates_pay_for_the_kept_non_graduates(tmp_path):
    curve = chain()
    verdict, lines = run(tmp_path, gt.H1_N, late_every=8, x5m=1.0, curve=curve)
    assert verdict.startswith("PARK"), lines
    text = "\n".join(lines)
    late, kept = -(-gt.H1_N // 8), gt.H1_N - -(-gt.H1_N // 8)
    assert f"{gt.H1_N} give-ups (0 left out" in text
    assert f"late graduates within 24 h: {late} ({late / gt.H1_N:.1%})" in text
    assert f"curve at 24 h read on {kept}" in text
    # only the kept non-graduates are read, each at 24 h after its buy
    assert len(curve.calls) == kept and all((ts - T0) % 7200 == 0 for _, ts in curve.calls)
    assert min(ts for _, ts in curve.calls) == T0 + 7200 + DAY       # M0 graduated later: not read


def test_h1_sells_when_nothing_graduates_later_and_is_inconclusive_in_between(tmp_path):
    verdict, lines = run(tmp_path, gt.H1_N, curve=chain(x24=0.05))
    assert verdict.startswith("SELL"), lines                        # the kept coins only lose
    # one late graduate in 80 at 1x: a small gain in a few days' coins, the interval through 0
    verdict, lines = run(tmp_path, gt.H1_N, late_every=80, x5m=1.0)
    assert verdict.startswith("INCONCLUSIVE"), lines


def test_h1_waits_for_its_n_the_follow_ups_and_the_curve_reads(tmp_path):
    verdict, lines = run(tmp_path, gt.H1_N - 1, late_every=8)
    text = "\n".join(lines)
    assert verdict == "INSUFFICIENT" and f"{gt.H1_N - 1} give-ups so far" in text and f"{gt.H1_N} needed" in text
    assert "graduated" not in text   # counts only until N (amended Oct 26): the late share is H1's driver
    n = gt.H1_N + 20
    late = -(-n // 8)
    # 3 late graduates still waiting for their follow-up and 3 given up: over 10% of them
    verdict, lines = run(tmp_path, n, late_every=8, unresolved=3, failed=3)
    assert verdict == "INSUFFICIENT" and f"6 of the {late} late graduates have no follow-up" in lines[-1], lines
    assert f"{late} graduated within 24 h (3 without a follow-up, 3 waiting for it)" in lines[0]
    # 5 given up (under 10%): read, those at the floor
    verdict, lines = run(tmp_path, n, late_every=8, failed=5)
    assert verdict.startswith("PARK"), lines
    # the chain unread for 24 kept coins and 12 sold out without a row in the table: over 10% of the kept ones
    curve = chain(unread={f"M{i}" for i in range(1, 49, 2)}, complete={f"M{i}" for i in range(49, 73, 2)})
    verdict, lines = run(tmp_path, gt.H1_N, late_every=8, curve=curve)
    kept = gt.H1_N - -(-gt.H1_N // 8)
    assert verdict == "INSUFFICIENT" and f"36 of the {kept} kept non-graduates have no curve price" in lines[-1], lines
    assert "sold out without a graduation in the table on 12, unread on 24" in lines[0]


def test_h1_counts_only_watched_give_ups_in_the_window_and_graduations_within_24_h(tmp_path):
    # the scanner was off on day 3: its give-ups (and the ones whose 24 h reach into it) are left out
    up = set(range(-2, 40)) - {3}
    _, lines = run(tmp_path, gt.H1_N + 36, days_up=up, before_start=5)
    # the buys whose 24 h are under 90% watched: day 2's after 02:24 UTC (11 of 12), day 3's before 21:36 (11)
    assert f"{gt.H1_N + 14} give-ups (22 left out" in lines[0], lines
    # a graduation 25 h after the buy isn't a late graduate of it
    _, lines = run(tmp_path, gt.H1_N, late_every=8, late_after_s=25 * 3600.0)
    assert "late graduates within 24 h: 0" in "\n".join(lines), lines


def test_h1_counts_no_give_up_from_before_the_table_kept_graduations(tmp_path):
    """The owner installs the update that keeps graduations some day after START: a give-up from before the table's
    first row can't have its late graduation in it, so it isn't counted (it would read as a non-graduate)."""
    _, lines = run(tmp_path, gt.H1_N + 60, table_from=T0 + 5 * DAY - 60)
    assert f"{gt.H1_N} give-ups (0 left out" in lines[0], lines


def test_h1_values_graduates_while_held_and_the_floor(tmp_path):
    def extra(book, store):
        t = shadow(9999, T0 + 100, 30.0, grad=True, exit_after=400.0)   # a normal graduate: not a give-up
        t.entry_ts = T0 + 100
        book.trades.append(t)
        follow(store, t.mint, t.graduated_at, x5m=3.0)
    db = tmp_path / "j.db"
    journal(db, 24, late_every=12, x5m=1.0, extra=extra)
    d = gt.load(str(db), None)
    rows, pending, uncovered = gt.give_ups(d["trades"], d["grads"], d["spans"], d["newest"], d["real"], d["c0"],
                                           chain(x24=0.2, unread={"M1"}))
    assert len(rows) == 24 and pending == uncovered == 0 and "M9999" not in {r["mint"] for r in rows}
    real = d["real"]
    buy, amm, cur = 1 - real.buy_pct / 100, 1 - real.sell_amm_pct / 100, 1 - real.sell_curve_pct / 100
    late = [r for r in rows if r["late"]]
    assert len(late) == 2 and abs(late[0]["keep"] - (1.0 / 0.86 * buy * amm - real.fixed_pct / 100)) < 1e-9
    kept = next(r for r in rows if r["how"] == "curve at 24 h")
    assert abs(kept["keep"] - (0.2 / 0.86 * buy * cur - real.fixed_pct / 100)) < 1e-9
    unread = next(r for r in rows if r["how"] == "curve unread")    # valued at the floor
    assert abs(unread["keep"] - (gt.FLOOR_X / 0.86 * buy * cur - real.fixed_pct / 100)) < 1e-9
    assert kept["d_floor"] == kept["floor"] - kept["sell"] and late[0]["d_floor"] == late[0]["d"]


def test_the_test_is_read_once(tmp_path, capsys, monkeypatch):
    seen = []
    monkeypatch.setattr(gt, "READER", lambda url: seen.append(url) or chain())
    db = tmp_path / "j.db"
    journal(db, gt.H1_N, late_every=8, x5m=1.0)
    assert gt.main(["--db", str(db), "--rpc", "https://rpc.example/?api-key=SECRET"]) == 0
    out = capsys.readouterr().out
    assert "  VERDICT: PARK" in out and "written to" in out
    assert "SECRET" not in out and seen == ["https://rpc.example/?api-key=SECRET"]   # the address is never printed
    rec = json.loads((tmp_path / gt.VERDICT_FILE).read_text())
    assert list(rec) == ["graduates_h1"] and rec["graduates_h1"]["verdict"].startswith("PARK")
    assert gt.main(["--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("THE VERDICT (first decisive run") and "after the verdict: not a decision" in out
    assert "written to" not in out


def test_an_insufficient_run_writes_nothing(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gt, "READER", lambda url: chain())
    db = tmp_path / "j.db"
    journal(db, 20, late_every=8)
    assert gt.main(["--db", str(db)]) == 0
    assert "INSUFFICIENT" in capsys.readouterr().out
    assert not (tmp_path / gt.VERDICT_FILE).exists()


def test_the_owners_questions_are_reported_on_the_windows_graduations(tmp_path):
    def extra(book, store):
        t = shadow(9999, T0 + 100, 30.0, grad=True, exit_after=400.0)   # one of the rule's graduates: up all day
        t.entry_ts = T0 + 100
        book.trades.append(t)
        follow(store, t.mint, t.graduated_at, x5m=1.5, x1h=1.2, x6h=1.1, x24h=1.05, last_min=1430.0)
        follow(store, "DUMP", T0 + 200, x5m=0.001, last_min=20.0)         # a graduation dumped at once
        follow(store, "HELD", T0 + 300, x5m=0.9, last_min=400.0)          # another that held the buyback
    db = tmp_path / "j.db"
    journal(db, 24, late_every=12, extra=extra)
    d = gt.load(str(db), None)
    verdict, lines = gt.run_test(d, chain())
    assert verdict.startswith("INSUFFICIENT") and lines[-1] == "  reported only: printed with the verdict"
    text = "\n".join(gt.described(d["trades"], d["grads"], d["newest"]))
    assert "the rule's graduates: 1; at 1x+ at 1 h / 6 h / 24 h 100.0% / 100.0% / 100.0%" in text, text
    assert "dumped by 5 min (x5m under 0.05: Mayhem coins and one-buy dumps): 1; " in text
    # every graduation of the window: the rule's, the dump, the held one and the two late graduates
    assert "every graduation: 5; " in text and "no trade after 6 h 20.0%, after 23 h 80.0%" in text


@respx.mock
def test_the_curve_reader_prices_the_last_transaction_before_the_moment():
    """On a made-up RPC node: the newest successful curve transaction before `ts` decides; the token account's balance
    gives the price (its start, 1,000M, is the floor); under 207M left, the curve had sold out."""
    from memebot.data.pool_price import bonding_curve_address

    mint = "So11111111111111111111111111111111111111112"
    curve = bonding_curve_address(mint)
    sigs = [{"signature": "late", "blockTime": 2000, "err": None},       # after the moment: not used
            {"signature": "failed", "blockTime": 1500, "err": {"x": 1}},  # failed: not used
            {"signature": "kept", "blockTime": 1400, "err": None},
            {"signature": "old", "blockTime": 900, "err": None}]
    left = {"kept": 1_000_000_000.0, "late": 500_000_000.0, "old": 900_000_000.0}

    def answer(request):
        body = json.loads(request.content)
        if body["method"] == "getSignaturesForAddress":
            return httpx.Response(200, json={"result": sigs})
        sig = body["params"][0]
        bal = [{"owner": curve, "mint": mint, "uiTokenAmount": {"uiAmount": left[sig]}}]
        return httpx.Response(200, json={"result": {"meta": {"postTokenBalances": bal}}})
    respx.post("https://rpc.example/").mock(side_effect=answer)
    read = gt.curve_reader("https://rpc.example/", gap_s=0.0)
    kind, x = read(mint, 1600)
    assert kind == "x" and abs(x - gt.FLOOR_X) < 1e-9                    # at the floor
    left["kept"] = 100_000_000.0
    assert read(mint, 1600) == ("complete", None)
    kind, x = read(mint, 1000)                                            # the "old" one: 900M left
    assert kind == "x" and x > gt.FLOOR_X
