"""The decision-anchored scorer with a reference account: the forward edge test's read (research/EDGE_TEST.md: GPT's
twelve steps and the eight-part table; the design and the freeze list in research/SCORER_OCT26.md). Built Oct 26,
round 4. NOT FROZEN: FREEZE, CONTRACT_HASH, TEST_J, COSTS, LATENCY_S and FAIL_RATE below stay None until the owner sets
them in one commit, after the cost audit (Ideas #341) has been read; until then it refuses to run on a journal.

WHAT IT COMPUTES (memebot/strategy/scorer.py holds the code; this file holds the contract and the read):
- the population: every "decide" record of the opportunity ledger whose rule check passed, from the clock's start (the
  first UTC midnight after FREEZE), anchored at its own validated_at: the coins the bot's own rule could buy, whatever
  the gate, the slots or paper then did (missed and failed buys included: the primary number is the net value per
  assigned opportunity, eleventh review);
- one continuous reference account over them in time order: a constant stake, SLOTS slots, BALANCE_SOL, the
  certification's 8-stake day budget, positions and cash across midnight, admissions only at recorded decisions;
- each admitted coin bought at validated_at plus a latency drawn from LATENCY_S (seeded by the opportunity), priced on
  its own trades then (the journal's decision paths), failing at FAIL_RATE or when the curve completed or the price
  moved past the bot's slippage limit (fees charged), sold by the engine's own exit decision (portfolio/exits.py) on
  the prices as the bot would have known them, the sale landing 2 s later, failing and retrying as the engine does;
- every calendar day, a day without buys at 0, settled 6 h after it ends; the certification's mixture of bets on
  the days (certify.score), GO under test TEST_J's share of the 5% and certify's conditions, plus this scorer's own
  no-GO rules (unresolved rule checks over 1%, missing evidence that held a slot while a coin was turned away,
  coverage past its limit);
- beside it, never deciding: the eight-part table with each component's check, and paper against the account on
  the same opportunities (the paired mismatch table and GPT's alarms).

THE RECORD: scorer_ledger.json next to the journal holds every final day as first computed (a day never changes; a
rerun that computes a written day differently is STOPPED, no GO); at the test's end the verdict goes to
scorer_verdict.json (research/registry.py, read once). Reads a copy of the journal; writes nothing into it.

BLINDING: nothing is computed before the clock's start, which is after FREEZE; a clock before Oct 17 00:00 UTC (the
pre-registered tests' windows) is refused. The dry run (--dry-run-csv) takes F (research/shadow_oct16.csv, read
exploratory data) and refuses any row on or after Oct 17; it uses the replay's results in place of the execution model
(F has no decision paths), prints DRY RUN and keeps nothing.

WHAT THE OWNER RUNS:
  python research/scorer.py --propose             # before the freeze: the recommended contract and its hash
  python research/scorer.py --dry-run-csv research/shadow_oct16.csv    # the plumbing on F, never a verdict
  python research/scorer.py                       # after the freeze, any time (Ville's inequality allows it)
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry  # noqa: E402

from memebot.models import Stage  # noqa: E402
from memebot.risk.costs import CostModel  # noqa: E402
from memebot.strategy import certify  # noqa: E402
from memebot.strategy.boost import FILL_MODEL, SideCosts, decision_class  # noqa: E402
from memebot.strategy.scorer import (  # noqa: E402
    DAY_S,
    MISSED,
    Contract,
    Coverage,
    Decision,
    Opportunity,
    Trade,
    day_of,
    eight_part_table,
    paired,
    read_journal,
    run_account,
)

# ---- THE CONTRACT: set in one commit when frozen (research/SCORER_OCT26.md lists each choice and its recommendation)
FREEZE: float | None = None          # the freeze commit's UTC time (unix seconds); the clock starts the next midnight
CONTRACT_HASH: str | None = None     # Contract.hash() of the values below: `--propose` prints it; a mismatch refuses
TEST_J: int | None = None            # the test number (alpha's share): the next free one in certify_tests.json
COSTS: dict | None = None            # points of the stake, the larger of the book's and the audit's per component
LATENCY_S: tuple | None = None       # decision -> landing seconds (measured on live attempts, or the placeholder)
FAIL_RATE: float | None = None       # attempts that don't land (fees paid)
STAKE_SOL, BALANCE_SOL, SLOTS = 0.05, 1.0, 2   # in the contract too: change only in the freeze commit
# until a landing time is measured (the first live stage): the research's 7 s after the look (boost.ENTRY_REACT_S)
# and paper's 4% failures, conservative against the audit's
PLACEHOLDER_LATENCY_S, PLACEHOLDER_FAIL_RATE = (7.0,), 0.04

BLIND_CUT = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
TEST, LEDGER_FILE, VERDICT_FILE = "scorer", "scorer_ledger.json", "scorer_verdict.json"
COST_KEYS = ("buy_pct", "sell_amm_pct", "sell_curve_pct", "fixed_pct", "extra_sell_pct", "buy_fee_pct",
             "sell_fee_pct")


class NotFrozen(RuntimeError):
    """The contract isn't frozen (a value is None, or one changed after the freeze): nothing is read."""


def utc(ts: float | None) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if ts is not None else "-"


# ---------------------------------------------------------------------------------------------- the contract

def book_costs(cfg, stake: float) -> dict:
    """The book's costs at the stake (boost.SideCosts.from_model) plus a failed attempt's fee on each side, in points
    of the stake."""
    cm = CostModel(cfg.execution)
    b = cfg.strategies.boost
    side = SideCosts.from_model(cm, stake, 150.0, b.priority_fee_sol)
    return {"buy_pct": side.buy_pct, "sell_amm_pct": side.sell_amm_pct, "sell_curve_pct": side.sell_curve_pct,
            "fixed_pct": side.fixed_pct, "extra_sell_pct": side.extra_sell_pct,
            "buy_fee_pct": cm.fixed_cost_sol(Stage.CURVE, b.priority_fee_sol) / stake * 100,
            "sell_fee_pct": cm.fixed_cost_sol(Stage.MIGRATED) / stake * 100}


def with_audit(book: dict, primary: dict) -> dict:
    """The scorer's primary costs: the cost audit's PRIMARY per component (already the larger of the book's and the
    audit's mean, Ideas #341) summed into the book's components; a component the audit didn't read keeps the book's."""
    p = {k: float(v) for k, v in (primary or {}).items() if v is not None}
    buy = [p.get(f"buy {k}") for k in ("fee", "router", "drift", "impact")]
    pool = [p.get(f"sale {k} (pool)") for k in ("fee", "impact", "drift")] + [p.get("sale router")]
    curve = [p.get(f"sale {k} (curve)") for k in ("fee", "impact", "drift")] + [p.get("sale router")]
    out = dict(book)
    if all(x is not None for x in buy):
        out["buy_pct"] = max(book["buy_pct"], sum(buy) + p.get("buy rent", 0.0) + p.get("buy failed", 0.0))
    if all(x is not None for x in pool):
        out["sell_amm_pct"] = max(book["sell_amm_pct"], sum(pool))
    if all(x is not None for x in curve):
        out["sell_curve_pct"] = max(book["sell_curve_pct"], sum(curve))
    fixed = [p.get("buy network"), p.get("sale network"), p.get("sale rent")]
    if all(x is not None for x in fixed):
        out["fixed_pct"] = max(book["fixed_pct"], sum(fixed) + p.get("sale failed", 0.0))
    return {k: round(float(v), 4) for k, v in out.items()}


def measured_execution(store) -> tuple[list[float], float | None, int]:
    """(decision -> confirmation seconds of the live buy attempts that landed, their failure share, how many were
    sent), from the journal's order_attempts (live rows only). Empty until the first live stage."""
    try:
        rows = store.query("SELECT * FROM order_attempts WHERE simulated = 0 AND side = 'buy' ORDER BY ts, id")
    except sqlite3.OperationalError:
        return [], None, 0
    from memebot.execution.attempts import EXPIRED, FAILED, FILLED, _span

    sent = [r for r in rows if r["outcome"] in (FILLED, FAILED, EXPIRED)]
    spans = [d for r in sent if r["outcome"] in (FILLED, FAILED)
             and (d := _span(r, "decided", "confirmed")) is not None]
    fails = sum(1 for r in sent if r["outcome"] != FILLED)
    return sorted(round(x, 1) for x in spans), (fails / len(sent) if sent else None), len(sent)


def build(cfg, freeze: float, test_j: int, costs: dict, latency_s, fail_rate: float) -> Contract:
    return Contract(freeze=float(freeze), test_j=int(test_j), costs={k: float(costs[k]) for k in COST_KEYS},
                    latency_s=tuple(float(x) for x in latency_s), fail_rate=float(fail_rate),
                    exits=cfg.exits_for("boost").model_dump(), policy=certify.policy_fingerprint(cfg, FILL_MODEL),
                    stake_sol=STAKE_SOL, balance_sol=BALANCE_SOL, slots=SLOTS)


def frozen(cfg) -> Contract:
    """The frozen contract, or NotFrozen: a constant still None, or a value that isn't what CONTRACT_HASH was computed
    on (a change after the freeze is another test, never this one)."""
    missing = [n for n, v in (("FREEZE", FREEZE), ("CONTRACT_HASH", CONTRACT_HASH), ("TEST_J", TEST_J),
                              ("COSTS", COSTS), ("LATENCY_S", LATENCY_S), ("FAIL_RATE", FAIL_RATE)) if v is None]
    if missing:
        raise NotFrozen(f"{', '.join(missing)} not set in research/scorer.py: the contract isn't frozen, so nothing "
                        f"is read (`--propose` prints the recommended values; set them all in one commit)")
    c = build(cfg, FREEZE, TEST_J, COSTS, LATENCY_S, FAIL_RATE)
    if c.hash() != CONTRACT_HASH:
        raise NotFrozen(f"the contract's hash is {c.hash()}, CONTRACT_HASH says {CONTRACT_HASH}: a value (a constant "
                        f"here, an exit setting, a cost setting, a scoring version) changed after the freeze; this "
                        f"isn't the frozen test. Nothing is read")
    if c.clock_start < BLIND_CUT:
        raise NotFrozen("the clock would start before Oct 17 00:00 UTC, inside the pre-registered tests' windows")
    return c


def propose(cfg, store, record_dir: Path | None) -> list[str]:
    """The recommended contract before the freeze: the book's costs at the stake raised by the audit's verdict where
    it exists, the measured latency and failure rate where live attempts exist (else the placeholders), the next test
    number, and the hash the owner copies into CONTRACT_HASH."""
    out = []
    book = book_costs(cfg, STAKE_SOL)
    primary = None
    if record_dir is not None:
        try:
            first = registry.first(record_dir / "cost_audit_verdict.json", "cost_audit")
            primary = (first or {}).get("primary")
        except registry.RegistryError as exc:
            out.append(f"  the cost audit's record can't be read: {exc}")
    costs = with_audit(book, primary) if primary else {k: round(v, 4) for k, v in book.items()}
    real = SideCosts.realistic(CostModel(cfg.execution), STAKE_SOL, 150.0)
    out.append("  COSTS (points of the stake): " + json.dumps(costs)
               + (" <- the audit's PRIMARY where it read a component" if primary else
                  " <- the book's only: the cost audit (Ideas #341) hasn't been read; freeze after it"))
    out.append(f"    beside it, never the primary: the audited line of research/COSTS.md (SideCosts.realistic) buy "
               f"{real.buy_pct:.2f}, pool sale {real.sell_amm_pct:.2f}, curve sale {real.sell_curve_pct:.2f}, fixed "
               f"{real.fixed_pct:.2f}; the book buy {book['buy_pct']:.2f}, pool sale {book['sell_amm_pct']:.2f}, "
               f"curve sale {book['sell_curve_pct']:.2f}, fixed {book['fixed_pct']:.2f}")
    spans, fail, n = measured_execution(store) if store is not None else ([], None, 0)
    if len(spans) >= 20:
        lat = tuple(spans)
        out.append(f"  LATENCY_S: {len(lat)} measured live landings (median {lat[len(lat) // 2]:.1f} s, p90 "
                   f"{lat[int(0.9 * len(lat))]:.1f} s) <- the frozen distribution is these values")
    else:
        lat = PLACEHOLDER_LATENCY_S
        out.append(f"  LATENCY_S: {lat} <- the placeholder ({len(spans)} live landings recorded; a GO stays "
                   f"conditional on it until the live stage measures one)")
    rate = fail if n >= 100 and fail is not None else PLACEHOLDER_FAIL_RATE
    out.append(f"  FAIL_RATE: {rate:.4f} <- " + (f"measured on {n} live attempts" if n >= 100 else
                                                 f"the placeholder (paper's; {n} live attempts, 100 needed)"))
    j = 1
    if store is not None:
        try:
            past = certify.lifetime(store)
            run = store.kv_get(certify.KV_KEY) or {}
            j = max([int(x.get("j", 0)) for x in past] + [int(run.get("j", 0))]) + 2
        except Exception:
            pass
    out.append(f"  TEST_J: {j} <- the next number after the bot's running test and its one pending renewal (the "
               f"5% is shared with the certification: certify.alpha)")
    now = time.time()
    c = build(cfg, now, j, costs, lat, rate)
    out.append(f"  FREEZE: the freeze commit's UTC time (now: {now:.0f}, {utc(now)}); the clock starts at the next "
               f"midnight ({utc(c.clock_start)} for a freeze now)")
    out.append(f"  CONTRACT_HASH: {c.hash()} for these values with FREEZE={now:.0f}, TEST_J={j} (it changes with "
               f"FREEZE: run --propose again right before the commit, or compute it with the final values)")
    out.append(f"  the settings it binds: policy {c.policy}, exits {len(c.exits)} values, versions {c.versions}")
    return out


# ---------------------------------------------------------------------------------------------- the report

def day_lines(res, now: float, written: set[str]) -> list[str]:
    c = res.contract
    out = ["  day         opps  adm  fill  grad  missed(slot/cash/budget)  failed  unres    S_d    per opp   cum   "
           "up h  state"]
    cum = 0.0
    for d in res.days:
        co = d.cohort
        cum += co.s
        failed = sum(1 for t in res.trades if t.day == co.day and not t.filled and t.net is not None)
        state = ("written" if co.day in written else "final" if d.final else "waiting")
        out.append(f"  {co.day}  {d.opportunities:4d}  {co.n:3d}  {d.filled:4d}  {d.graduated:4d}  "
                   f"{d.missed['slots full']:3d}/{d.missed['balance']:3d}/{d.missed['budget']:3d}              "
                   f"{failed:4d}   {co.unresolved:3d}  {co.s:+7.2f}  {d.per_opportunity * 100:+7.2f}%  "
                   f"{cum:+7.2f}  {'  -' if d.up_s is None else f'{d.up_s / 3600:4.1f}'}  {state}")
    out.append(f"  stakes of {c.stake_sol:g} SOL; per opp: the day's net over its passing opportunities, missed and "
               f"failed buys included")
    return out


def score_lines(res, now: float, stopped: str | None) -> list[str]:
    c = res.contract
    go, d = res.go(now)
    need = 1 / certify.alpha(c.test_j)
    out = [f"  score {d['score']:.2f}, GO needs {need:.0f} (test {c.test_j}, alpha {certify.alpha(c.test_j):.5f}); "
           f"{d['active']} of {certify.MIN_DAYS} active days, {d['buys']} of {certify.MIN_FILLS} buys; the last "
           f"{certify.RECENT_DAYS} days {d['recent']:+.2f} stakes on {d['recent_active']} active days "
           f"({certify.RECENT_MIN_ACTIVE} needed), {d['recent_mean'] * 100:+.2f}% a buy against the test's "
           f"{d['test_mean'] * 100:+.2f}%" + ("" if d["recent_complete"] else " (not all settled)")
           + f"; bound violations {d['violations']}"]
    for p in d["problems"]:
        out.append(f"  no GO: {p}")
    if stopped:
        out.append(f"  STOPPED: {stopped}")
    verdict = ("STOPPED" if stopped else "GO by this scorer, conditional on its frozen execution model (no measured "
               "landing time yet); the owner decides" if go else "not yet")
    out.append(f"  VERDICT: {verdict}")
    return out


def table_lines(res) -> list[str]:
    out = ["  the eight-part table (the seventh review, finding 13):"]
    for name, design, check, result in eight_part_table(res):
        out.append(f"    {name:<21} {design}")
        out.append(f"    {'':<21} check: {check} -> {result}")
    k, alarms = paired(res)
    out.append("  paper against the reference account, by opportunity (never deciding): "
               + "; ".join(f"{name} {v}" for name, v in k.items()))
    out += [f"  {a}" for a in alarms]
    return out


# ---------------------------------------------------------------------------------------------- the record

def read_ledger(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(d, dict) or not isinstance(d.get("days"), list):
            raise ValueError("not a ledger")
        return d
    except (OSError, ValueError) as exc:
        raise registry.RegistryError(f"{path} is damaged ({exc}): repair it by hand before anything is read") from exc


def keep_ledger(path: Path, contract: Contract, res) -> tuple[set[str], str | None]:
    """Write the final days the ledger doesn't hold yet, never rewriting one. Returns (the days written before this
    run, what's wrong): a written day the run computes differently, or a ledger of another contract."""
    led = read_ledger(path)
    if led and led.get("contract") != contract.hash():
        return set(), (f"{path.name} belongs to contract {led.get('contract')}, this is {contract.hash()}: another "
                       f"test's ledger sits next to the journal")
    have = {x["day"]: x for x in led.get("days", [])}
    for d in res.days:
        co = d.cohort
        if co.day in have:
            w = have[co.day]
            if (w["n"], w["unresolved"], w["violations"]) != (co.n, co.unresolved, co.violations) \
                    or abs(w["s"] - co.s) > 1e-6:
                return set(have), (f"day {co.day} as written ({w}) isn't what this run computes ({co}): the evidence "
                                   f"changed after the day was written")
    new = [d for d in res.days if d.final and d.cohort.day not in have]
    if new:
        days = led.get("days", []) + [{**asdict(d.cohort), "opportunities": d.opportunities, "missed": d.missed,
                                       "filled": d.filled, "up_s": d.up_s} for d in new]
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"contract": contract.hash(), "j": contract.test_j, "start": contract.clock_start,
                                   "days": days}, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    return set(have), None


# ---------------------------------------------------------------------------------------------- running it

def copy_journal(db: str):
    """A consistent read-only copy of the journal (the bot may be writing it)."""
    from memebot.portfolio.store import Store

    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.close()
    return Store(str(tmp)), tmp


def run(cfg, store, contract: Contract, now: float, record_dir: Path | None) -> tuple[int, list[str]]:
    """One read of the journal under the frozen contract: the days, the score, the tables, the record."""
    out = [f"THE DECISION-ANCHORED SCORER (research/EDGE_TEST.md), contract {contract.hash()}, frozen {utc(FREEZE)}, "
           f"clock from {utc(contract.clock_start)} to {utc(contract.end)}, test {contract.test_j}",
           f"  stake {contract.stake_sol:g} SOL, {contract.slots} slots, balance {contract.balance_sol:g}; costs "
           f"{json.dumps(contract.costs)}; latency {len(contract.latency_s)} value(s), fail rate "
           f"{contract.fail_rate:.2%}; settings {contract.policy}"]
    if now < contract.clock_start + DAY_S + contract.settle_s:
        out.append(f"  NOT YET: the first day settles at {utc(contract.clock_start + DAY_S + contract.settle_s)}; "
                   f"nothing is computed before it")
        return 1, out
    opps, decisions, up = read_journal(store, contract, now)
    res = run_account(opps, contract, now, up, decisions)
    out.append(f"  {len(opps)} opportunities ({sum(1 for o in opps if o.eligibility == 'pass')} the rule passed, "
               f"{sum(1 for o in opps if o.eligibility == 'refused')} refused, {res.unresolved_eligibility} "
               f"unresolved) over {decisions} decisions; {len(res.trades)} admitted, "
               f"{sum(1 for t in res.trades if t.filled)} filled, {sum(1 for t in res.trades if t.unresolved)} "
               f"unresolved; scanner coverage {'known' if up.known else 'UNKNOWN (no up records: every day short)'}")
    written, stopped = set(), None
    if record_dir is not None:
        written, stopped = keep_ledger(record_dir / LEDGER_FILE, contract, res)
    out += day_lines(res, now, written)
    out += score_lines(res, now, stopped)
    out += table_lines(res)
    if record_dir is not None and now >= contract.end + contract.settle_s + contract.evidence_wait_s and not stopped:
        record = record_dir / VERDICT_FILE
        if not registry.first(record, TEST):
            go, d = res.go(now)
            registry.save(record, TEST, {"verdict": "GO" if go else "NO GO", "contract": contract.hash(),
                                         "j": contract.test_j, "run_utc": utc(now), **{k: v for k, v in d.items()}})
            out.append(f"  the test has ended and settled: its verdict is kept in {record.name} (read once)")
    return 0, out


def dry_run_csv(path: str, cfg, now: float | None = None) -> tuple[int, list[str]]:
    """The plumbing on F (research/shadow_oct16.csv, exploratory data read Oct 16): the rows the bot's own rule could
    buy (bought_by_rule, a decision of the bought or account class), anchored at the replay's buy time (F has no
    decision clocks), their results the replay's under the bot's exits re-costed from the book at shadow_size_sol to
    the dry contract's costs (F has no decision paths, so the execution model isn't exercised: the account, the
    settlement, the score and the tables are). Any row on or after Oct 17 is refused (BLINDING). Never a verdict."""
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    times = [datetime.strptime(r["time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
             for r in rows]
    if any(t >= BLIND_CUT for t in times):
        return 1, [f"REFUSED: {path} holds rows on or after Oct 17 00:00 UTC (the registered windows); the dry run "
                   f"takes only data read before the tests' clocks started"]
    first = min(times) if times else BLIND_CUT - DAY_S
    book = book_costs(cfg, STAKE_SOL)
    c = build(cfg, first - first % DAY_S - 1, 1, book, PLACEHOLDER_LATENCY_S, PLACEHOLDER_FAIL_RATE)
    shadow_cost = SideCosts.from_model(CostModel(cfg.execution), cfg.strategies.boost.shadow_size_sol, 150.0,
                                       cfg.strategies.boost.priority_fee_sol)
    mine = SideCosts(c.costs["buy_pct"], c.costs["sell_amm_pct"], c.costs["sell_curve_pct"], c.costs["fixed_pct"],
                     c.costs["extra_sell_pct"])
    opps, results = [], {}
    for r in rows:
        if r.get("bought_by_rule") != "True" or decision_class(r.get("decision")) not in ("bought", "account"):
            continue
        if not r.get("buy_time_utc"):
            continue
        at = datetime.strptime(r["buy_time_utc"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
        ret = r.get("policy_ret_pct") or r.get("tick_ret_pct") or r.get("ret_pct")
        grad = r.get("graduated") == "True"
        g = at + float(r["minutes_to_graduation"]) * 60 if grad and r.get("minutes_to_graduation") else None
        d = Decision(at=at, rule="pass", decision=r["decision"], bought=r["decision"].startswith("bought"))
        o = Opportunity(r["mint"], r["symbol"], at, [d], graduated_at=g, replay_bought=True, replay_entry_ts=at)
        opps.append(o)
        if ret:
            net = mine.renet(shadow_cost, float(ret), grad) / 100
            exit_at = (g + 300.0 if g is not None else at + 7200.0) + c.sale_latency_s
            results[o.id] = (exit_at, net, r.get("reason") or "")

    def outcome(o, at):
        t = Trade(o.id, day_of(at), at, at + c.latency_s[0])
        if o.id in results:
            t.exit_at, t.net, t.reason = results[o.id]
            t.filled, t.entry_px, t.exit_px = True, 1.0, 1.0 + t.net
        else:
            t.unresolved = "no replay result in the export"
        return t

    # the days end with the export's own data, not today: nothing after it is read
    now = max(times) + DAY_S + c.settle_s + 1 if times else (now if now is not None else time.time())
    res = run_account(opps, c, now, Coverage([]), len(opps), outcome=outcome)
    out = [f"DRY RUN on {path} (F, read Oct 16): not frozen, never a verdict, nothing kept; results are the replay's "
           f"re-costed, not the execution model's; the anchor is the replay's buy time",
           f"  {len(opps)} rule buys the bot's own look could make, {len(res.trades)} admitted by {c.slots} slots "
           f"and the budget, {sum(d.missed[k] for d in res.days for k in MISSED)} missed"]
    out += day_lines(res, now, set())
    out += score_lines(res, now, "DRY RUN: never a verdict")
    out += table_lines(res)
    return 0, out


def main(argv: list[str] | None = None, *, now: float | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's); it must exist")
    ap.add_argument("--propose", action="store_true", help="before the freeze: the recommended contract and its hash")
    ap.add_argument("--dry-run-csv", metavar="CSV", help="the plumbing on F (shadow_oct16.csv): never a verdict")
    a = ap.parse_args(argv)
    from memebot.config import load_config

    now = time.time() if now is None else now
    try:
        cfg = load_config(str(registry.config_file(a.config, ROOT / "config.yaml")))
    except registry.RegistryError as exc:
        print(f"NOT RUN: {exc}. The scorer needs the config even with --db: the exits and the book's costs come "
              f"from it")
        return 1
    if a.dry_run_csv:
        code, lines = dry_run_csv(a.dry_run_csv, cfg, now)
        print("\n".join(lines))
        return code
    db = a.db or cfg.storage.db_path
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record_dir = Path(db).resolve().parent
    store, tmp = copy_journal(db)
    try:
        if a.propose:
            print("THE CONTRACT TO FREEZE (research/SCORER_OCT26.md: every choice and why; set them in one commit):")
            print("\n".join(propose(cfg, store, record_dir)))
            return 0
        try:
            contract = frozen(cfg)
        except NotFrozen as exc:
            print(f"NOT RUN: {exc}")
            return 1
        try:
            with registry.lock(record_dir / VERDICT_FILE):
                code, lines = run(cfg, store, contract, now, record_dir)
        except registry.RegistryError as exc:
            print(f"NOT RUN: {exc}")
            return 1
        print("\n".join(lines))
        return code
    finally:
        store.conn.close()
        shutil.rmtree(tmp.parent, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
