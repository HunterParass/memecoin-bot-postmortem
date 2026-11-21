"""The decision-anchored scorer with a reference account (research/EDGE_TEST.md: GPT's twelve steps and the eight-part
table; research/SCORER_OCT26.md: the design, the freeze list and what remains). Built Oct 26, round 4.

What it computes, per opportunity: every "decide" record of the opportunity ledger whose rule check passed (the coin
was buyable by the bot's own rule, whatever the gate, the slots or paper then did) is an opportunity, anchored at its
own decision time (`validated_at`: the fresh on-chain read done), never at the replay's entry. One continuous reference
account runs through them in time order: a constant stake, the bot's slot count, the certification's 8-stake daily
loss budget, positions and cash carried across midnight. A coin it admits is bought at the modelled landing (a frozen
latency distribution drawn with a seed keyed by the opportunity, so a later event never moves an earlier draw), priced
on the coin's own trades then (the journal's decision paths), fails with a frozen rate (its fees charged) or when the
curve completed or the price moved past the bot's slippage limit, and is sold by the engine's own exit decision
(portfolio/exits.decide_exit, fed the prices as the bot would have known them: a trade at second T from T+1, the
graduation from the stream's delay, the buyback agent from its causal pattern), each sale landing after the frozen sale
latency, failing and retrying as the engine does. Missed buys (no slot, no cash, the budget) and failed buys count:
the primary number is the net value per assigned opportunity (eleventh review), and the score is the certification's
mixture of bets on whole days (certify.score), with GO only on its conditions plus this scorer's own no-GO rules
(unresolved eligibility past its limit, missing evidence that could have changed a later slot, coverage past its limit).

Reads the journal only; changes no trade; never a decision before its clock starts (read_journal filters at the
clock, and run_account refuses one). The contract (Contract) is every frozen value; its hash is the test's identity.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from ..constants import PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS
from ..models import MarketSnapshot, Position, Stage
from ..portfolio.exits import HYBRID_LATE_S, decide_exit
from . import certify
from .boost import DECISION_PATH_VERSION, HYBRID_1S_VERSION, decision_class

SCORER_VERSION = 1
OPP_LAYOUT = 2            # the ledger layout this reads (engine.OPP_VERSION; a test keeps them equal)
DAY_S = 86400.0
UP_OK_SHARE = 0.5         # an "up" record counts as the scanner being up when this share of it saw coins (ok_s)
MISSED = ("slots full", "balance", "budget")
COMPONENTS = ("Opportunity identity", "Causal clock", "Admission", "Execution", "Exit machine", "Missing evidence",
              "Settlement", "Diagnostics")


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def day_start(name: str) -> float:
    return certify.day_start(name)


@dataclass
class Contract:
    """Every value the scorer's result depends on, frozen in one commit before the clock starts (the eighth review:
    concrete values, not subjects). `hash()` is the test's identity: a changed value is another test."""

    freeze: float                 # the freeze commit's UTC time; the clock starts at the next UTC midnight after it
    test_j: int                   # the test number alpha is spent under (certify.alpha)
    costs: dict                   # points of the stake: buy_pct, sell_amm_pct, sell_curve_pct, fixed_pct,
    #                               extra_sell_pct (as boost.SideCosts), buy_fee_pct and sell_fee_pct (a failed
    #                               attempt's fee); the larger of the book's and the cost audit's per component (#341)
    latency_s: tuple              # decision -> landing seconds the entry's latency is drawn from (measured, or frozen)
    fail_rate: float              # an attempt that doesn't land (fees paid), buys and sales alike
    exits: dict                   # the bot's BOOST exit settings (ExitConfig.model_dump()): decide_exit runs on them
    policy: str                   # certify.policy_fingerprint of the settings the test runs under
    stake_sol: float = 0.05
    balance_sol: float = 1.0
    slots: int = 2
    stake_cap: float = certify.STAKE_CAP
    buy_slippage_bps: int = 800   # the bot's buy_slippage_bps: a fill past it fails on-chain (fees paid)
    sale_latency_s: float = 2.0   # a sale lands this long after the read that decided it (boost.TICK_DELAY_S)
    sale_retry_s: float = 10.0    # a failed sale is tried again after this (the engine's exit loop)
    max_sale_tries: int = 30
    graduation_known_s: float = 2.0   # the migration stream's delay: the bot learns of g this long after it
    read_every_s: float = 2.0     # the bot's pool/curve read cadence: a price is seen at the next read after it
    seed: int = 26
    settle_s: float = certify.SETTLE_S          # a day's positions are settled this long after it ends
    evidence_wait_s: float = certify.SCORING_WAIT_S   # ...and waited for (their decision paths) at most this long
    test_days: int = certify.TEST_DAYS
    min_up_s: float = 12 * 3600.0   # a day with the scanner up less than this is short
    max_short_days: int = 18        # more short days than this in the test: no GO (not a shorter test)
    max_unresolved_share: float = 0.01   # decisions whose rule check couldn't run, over all decisions: no GO past it
    versions: dict = field(default_factory=lambda: {"scorer": SCORER_VERSION, "paths": DECISION_PATH_VERSION,
                                                    "seconds": HYBRID_1S_VERSION, "opp": OPP_LAYOUT})

    @property
    def clock_start(self) -> float:
        return (math.floor(self.freeze / DAY_S) + 1) * DAY_S

    @property
    def end(self) -> float:
        return self.clock_start + self.test_days * DAY_S

    @property
    def reserve(self) -> float:
        """One buy's worst case in stakes (certify.reserve on these costs)."""
        return 1 + (self.costs["fixed_pct"] + self.costs["extra_sell_pct"]) / 100

    def hash(self) -> str:
        d = asdict(self)
        d["latency_s"] = [float(x) for x in self.latency_s]
        return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:16]

    def test(self) -> dict:
        return {"j": self.test_j, "start": self.clock_start, "policy": self.hash()}

    def exit_config(self):
        from ..config import ExitConfig

        return ExitConfig(**self.exits)


@dataclass
class Decision:
    """One "decide" record of the ledger: a moment the bot judged the coin, with its clocks."""

    at: float                      # validated_at: the rule's checks done (the anchor)
    rule: str | None               # "pass", "refused", or None (a check couldn't run)
    decision: str
    bought: bool
    again: bool = False
    gate: bool = True
    scan_at: float | None = None
    submitted_at: float | None = None
    outcome_at: float | None = None
    position_id: str | None = None
    fill_frac: float | None = None   # paper's fill, x the graduation price

    @property
    def passed(self) -> bool:
        return self.rule == "pass"

    @property
    def refused(self) -> bool:
        """The rule's own no, or the look's (the coin fell back, graduated, never held the level): not an opportunity.
        Anything else without a recorded "pass" ("unchecked": the mint or the climb couldn't be read) is unresolved."""
        return self.rule == "refused" or decision_class(self.decision) in ("rule", "look")


@dataclass
class Opportunity:
    mint: str
    symbol: str
    watched_at: float
    decisions: list
    path: dict | None = None           # the coin's decision path (journal table decision_paths)
    graduated_at: float | None = None
    replay_bought: bool | None = None  # the shadow replay's own buy (None: no shadow trade)
    replay_entry_ts: float | None = None
    replay_ret: float | None = None
    paper: dict | None = None          # paper's position (exit reason, net in stakes), when it bought

    @property
    def anchor(self) -> float:
        return next((d.at for d in self.decisions if d.passed), self.decisions[0].at)

    @property
    def id(self) -> str:
        return f"{self.mint}@{self.anchor:.1f}"

    @property
    def eligibility(self) -> str:
        """"pass" (the rule passed at some decision), "refused" (every decision the rule's own no), else
        "unresolved" (a check that couldn't run: step 4 keeps it unresolved)."""
        if any(d.passed for d in self.decisions):
            return "pass"
        return "refused" if all(d.refused for d in self.decisions) else "unresolved"

    @property
    def paper_bought(self) -> bool:
        return any(d.bought for d in self.decisions)


@dataclass
class Trade:
    """What the reference account did with one admitted opportunity."""

    opp: str
    day: str
    decided_at: float
    entry_at: float                  # the buy's landing
    entry_px: float | None = None    # x the graduation price
    decided_px: float | None = None
    filled: bool = False
    exit_at: float | None = None
    exit_px: float | None = None
    reason: str = ""
    fees_pct: float = 0.0            # failed attempts' fees, points of the stake
    net: float | None = None         # the result in stakes (fees included); None while unresolved
    unresolved: str | None = None    # why no result: missing evidence (charged the reserve)
    waiting: bool = False            # the evidence isn't there yet (no decision path), not known missing
    sale_tries: int = 0


@dataclass
class Day:
    cohort: certify.Cohort
    opportunities: int
    missed: dict
    filled: int
    graduated: int
    refused: int
    unresolved_eligibility: int
    up_s: float | None
    final: bool

    @property
    def per_opportunity(self) -> float:
        return self.cohort.s / self.opportunities if self.opportunities else 0.0


class Coverage:
    """When the scanner was up, from the ledger's "up" records: [from, to] intervals that saw coins, and each day's
    seconds up. Without any record the scanner's state is unknown: no gap is applied and every day reads as short."""

    def __init__(self, records: list[dict]):
        self.spans = []
        self.by_day: dict[str, float] = {}
        for r in records:
            try:
                a, z, ok = float(r["from"]), float(r["to"]), float(r.get("ok_s") or 0.0)
            except (TypeError, ValueError, KeyError):
                continue
            self.by_day[day_of(a)] = self.by_day.get(day_of(a), 0.0) + ok
            if z > a and ok >= UP_OK_SHARE * (z - a):
                self.spans.append((a, z))
        self.spans.sort()
        self.known = bool(records)

    def up_at(self, x: float) -> bool:
        if not self.known:
            return True
        return any(a <= x <= z for a, z in self.spans)

    def next_up(self, x: float) -> float | None:
        """The first moment at or after `x` the scanner was up, or None if it never came back in the records."""
        if not self.known:
            return x
        for a, z in self.spans:
            if z >= x:
                return max(a, x)
        return None


class PricePath:
    """A coin's decision path as the scorer reads it: each second's last post-trade price (x the graduation price) in
    the covered windows, with the price standing at each window's start. `known_at(x)`: what the bot could know at x
    (a trade at second T from T+1, as boost.path_known_price); `standing_at(x)`: the price a swap landing at x meets
    (the last trade at or before its second). Both None outside the covered windows: no evidence, never a guess."""

    def __init__(self, path: dict | None):
        self.ok = bool(path) and isinstance(path.get("windows"), dict) and path.get("decided_at") is not None
        self.points: list[tuple[float, float]] = []
        self.windows: list[tuple[float, float]] = []
        self.agent_buys: list[float] = []
        if not self.ok:
            return
        base = math.ceil(float(path["decided_at"]))
        pts: dict[float, float] = {}
        for name, w in path["windows"].items():
            if not w.get("covered"):
                continue
            a, z = float(w["from"]), float(w["to"])
            if w.get("open"):
                pts.setdefault(a - 1.0, float(w["open"][1]))
            for k, v in w.get("path") or []:
                pts[base + float(k)] = float(v)
            if w.get("open") or w.get("path"):
                self.windows.append((a, z))
            if name == "graduation":
                self.agent_buys = [float(t) for t in w.get("agent_buys_causal") or []]
        self.points = sorted(pts.items())
        self.windows.sort()
        self._times = [t for t, _ in self.points]

    def covers(self, x: float) -> bool:
        return any(a <= x <= z for a, z in self.windows)

    def _start(self, x: float) -> float | None:
        """The start of the earliest covered window holding `x` (None: no evidence at x)."""
        starts = [a for a, z in self.windows if a <= x <= z]
        return min(starts) if starts else None

    def _last(self, limit: float, floor: float) -> float | None:
        """The last price at or before `limit`, from the window's own evidence: its opening price (at its start less
        a second) or a trade after it, never a price from an earlier window across a gap (v4's windows are apart)."""
        import bisect

        i = bisect.bisect_right(self._times, limit) - 1
        return self.points[i][1] if i >= 0 and self._times[i] >= floor else None

    def known_at(self, x: float) -> float | None:
        a = self._start(x)
        return None if a is None else self._last(x - 1.0, a - 1.0)

    def standing_at(self, x: float) -> float | None:
        a = self._start(x)
        return None if a is None else self._last(x, a - 1.0)

    def moments(self, since: float, until: float) -> list[float]:
        """When a price became known in (since, until]: the reads a bot polling the chain would get something new at."""
        return [t + 1.0 for t in self._times if since < t + 1.0 <= until]


def _draw(contract: Contract, opp_id: str, what: str) -> random.Random:
    """A random stream keyed by the opportunity, so adding or moving another event never changes its draws (step 3:
    the perturbation fixture)."""
    return random.Random(f"{contract.seed}|{opp_id}|{what}")


def execute(opp: Opportunity, at: float, contract: Contract, exits, up: Coverage | None = None) -> Trade:
    """The reference account's trade on an opportunity admitted at `at` (a decision's validated_at): the entry at the
    modelled landing on the coin's own prices, the engine's exit decision on what was known then, the sale's landing,
    failures and retries, fees; or an unresolved trade (missing evidence) charged the reserve by the caller."""
    t = Trade(opp.id, day_of(at), at, at)
    path = PricePath(opp.path)
    if opp.path is None:
        t.unresolved, t.waiting = "no decision path yet", True
        return t
    if not path.ok or not path.points:
        t.unresolved = "the decision path holds no usable price"
        return t
    rng = _draw(contract, opp.id, "buy")
    land = at + float(rng.choice(list(contract.latency_s)))
    t.entry_at = land
    t.decided_px = path.standing_at(at)
    g = opp.graduated_at
    # a buy landing after the graduation fails whatever the price then: no landing price is needed for it
    fill = path.standing_at(land) if g is None or g > land else None
    if t.decided_px is None or (fill is None and (g is None or g > land)):
        t.unresolved = "no price evidence at the decision or the buy's landing"
        return t
    if g is not None and g <= land:
        t.reason, t.fees_pct = "failed: the curve completed before the fill", contract.costs["buy_fee_pct"]
    elif fill / t.decided_px - 1 > contract.buy_slippage_bps / 1e4:
        t.reason, t.fees_pct = "failed: the price moved past the slippage limit", contract.costs["buy_fee_pct"]
    elif rng.random() < contract.fail_rate:
        t.reason, t.fees_pct = "failed: didn't land", contract.costs["buy_fee_pct"]
    if t.reason:
        t.exit_at, t.net = land, -t.fees_pct / 100
        return t
    t.filled, t.entry_px = True, fill
    _sell(t, opp, path, g, contract, exits, up or Coverage([]))
    return t


def _sell(t: Trade, opp: Opportunity, path: PricePath, g: float | None, contract: Contract, exits,
          up: Coverage) -> None:
    """Drive the engine's own exit decision (decide_exit) over the prices as the bot would have read them, from the
    entry's landing: every moment a price became known (at the read cadence), the graduation when the stream would
    have told it, the buyback agent's buys once their causal pattern showed, and the clock-driven moments (the hybrid's
    call and its late window, the agent's window, the fixed sales, the time stop, the max hold). A sale lands
    sale_latency_s after the read that decided it, at the price standing then; a failed one pays its fee and is
    tried again sale_retry_s later; the scanner's gaps hold the position (no read while it was down)."""
    c = contract
    pos = Position(opp.mint, opp.symbol, "boost", Stage.CURVE, entry_price_usd=t.entry_px, entry_sol=c.stake_sol,
                   tokens=c.stake_sol * (1 - c.costs["buy_pct"] / 100) / (t.entry_px * _grad_px()),
                   opened_at=t.entry_at, high_price_usd=t.entry_px)
    g_known = None if g is None else g + c.graduation_known_s
    fixed = {t.entry_at + exits.time_stop_minutes * 60.0, t.entry_at + exits.max_hold_hours * 3600.0}
    if g is not None:
        fixed.add(g_known)
        fixed |= {g + exits.boost_hybrid_at_s + k for k in _steps(0.0, HYBRID_LATE_S + 1, c.read_every_s)}
        fixed |= {g + exits.boost_agent_from_s + k
                  for k in _steps(0.0, exits.boost_agent_deadline_s - exits.boost_agent_from_s + 1, c.read_every_s)}
        fixed |= {g + exits.boost_sell_after_s, g + exits.exit_after_graduation_s}
    until = max(fixed | {z for _, z in path.windows})
    moments = sorted(set(path.moments(t.entry_at, until)) | {x for x in fixed if x > t.entry_at})
    agent_seen, not_before, last_read = [x for x in path.agent_buys], t.entry_at, -1e18
    for x in moments:
        if x - last_read < c.read_every_s and x not in fixed:
            continue
        if not up.up_at(x):   # the bot was down: no read, the position is held (the coverage rule)
            continue
        last_read = x
        if g_known is not None and x >= g_known and pos.migrated_at is None:
            pos.migrated_at, pos.stage = g, Stage.MIGRATED
        price = path.known_at(x)
        if price is None:
            # the bot was up at a moment its exit acts on (the hybrid's call, a retry due, a fixed sale) and there is
            # no evidence: unresolved, never priced at a later read (the evidence's windows are apart)
            if x >= not_before and _acts_at(pos, t, opp, exits, x):
                t.unresolved = "no price evidence at a moment the exit acts on"
                return
            continue
        pos.high_price_usd = max(pos.high_price_usd, price)
        pos.last_price_usd = price
        while agent_seen and agent_seen[0] + 1.0 <= x:   # its buy's second over: the read sees the supply drop
            pos.agent_buy_at = x
            agent_seen.pop(0)
        if x < not_before:
            continue
        snap = MarketSnapshot(opp.mint, x, price_usd=price, price_sol=price * _grad_px(), sol_price_usd=1.0,
                              dex_id="pumpswap" if pos.migrated_at is not None else "pumpfun")
        dec = decide_exit(pos, price, exits, x, snap=snap)
        if dec is None:
            continue
        land = x + c.sale_latency_s
        t.sale_tries += 1
        if t.sale_tries > c.max_sale_tries:
            t.unresolved = f"{c.max_sale_tries} sale attempts failed"
            return
        if _draw(c, opp.id, f"sell{t.sale_tries}").random() < c.fail_rate:
            t.fees_pct += c.costs["sell_fee_pct"]
            not_before = x + c.sale_retry_s
            continue
        px = path.standing_at(land)
        if px is None or not up.up_at(land):
            t.unresolved = "no price evidence at the sale's landing"
            return
        amm = pos.migrated_at is not None
        sell = c.costs["sell_amm_pct"] if amm else c.costs["sell_curve_pct"]
        t.exit_at, t.exit_px, t.reason = land, px, dec.reason
        t.net = (px / t.entry_px * (1 - c.costs["buy_pct"] / 100) * (1 - sell / 100) - c.costs["fixed_pct"] / 100 - 1
                 - t.fees_pct / 100)
        return
    t.unresolved = "no exit inside the evidence" + (" (the scanner was down)" if not up.up_at(until) else "")


def _acts_at(pos: Position, t: Trade, opp: Opportunity, exits, x: float) -> bool:
    """Whether the engine's exit would act at `x` whatever the price: a decision, or the hybrid's call (hold or sell;
    its "late" mark needs no price), tried on a copy at the last price known. BOOST's exits are clock-driven, so a
    price-free answer is the answer."""
    cp = copy.deepcopy(pos)
    px = pos.last_price_usd or t.entry_px
    snap = MarketSnapshot(opp.mint, x, price_usd=px, price_sol=px * _grad_px(), sol_price_usd=1.0,
                          dex_id="pumpswap" if cp.migrated_at is not None else "pumpfun")
    dec = decide_exit(cp, px, exits, x, snap=snap)
    return dec is not None or (cp.hybrid_call != pos.hybrid_call and cp.hybrid_call in ("hold", "sell"))


def _grad_px() -> float:
    return PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS


def _steps(a: float, z: float, step: float) -> list[float]:
    out, x = [], a
    while x <= z:
        out.append(x)
        x += step
    return out


@dataclass
class Result:
    contract: Contract
    opportunities: list
    trades: list
    days: list
    unresolved_eligibility: int
    decisions: int
    blocking: list          # unresolved trades during whose hold an opportunity was turned away
    problems: list          # what stops GO on this scorer's own rules

    def cohorts(self) -> list:
        return [d.cohort for d in self.days]

    def go(self, now: float) -> tuple[bool, dict]:
        """certify's GO on the day cohorts (its score, days, buys, the last 28 days, the bound) and this scorer's own
        no-GO rules; with what each was."""
        ok, d = certify.go_check(self.cohorts(), self.contract.test(), now)
        d["problems"] = list(self.problems)
        return ok and not self.problems, d


def read_journal(store, contract: Contract, now: float) -> tuple[list[Opportunity], int, Coverage]:
    """The opportunities of the test from the journal (step 2: the ledger, not the replay), with their decision
    paths, the replay's and paper's own answers beside them; the ledger's decisions in all (for the unresolved
    share); the scanner's coverage. A decision before the clock's start is never read: the query asks from the start
    and a "decide" record validated earlier is dropped, so a watch that began before the clock counts from its first
    decision after it (a slot wait's later look), priced on its path if that covers the moment. Nothing after the
    test's end is read either."""
    start, end = contract.clock_start, min(contract.end, now)
    rows = store.query("SELECT ts, mint, message, data FROM events WHERE kind = 'opp' AND ts >= ? AND ts < ? "
                       "ORDER BY id", (start, end + DAY_S))
    watches: dict[str, list] = {}
    ups: list[dict] = []
    decisions = 0
    for r in rows:
        try:
            d = json.loads(r["data"]) if r["data"] else {}
        except ValueError:
            continue
        stage = r["message"]
        if stage == "up":
            if start <= float(r["ts"]) < end:
                ups.append(d)
            continue
        if r["mint"] is None:
            continue
        w = watches.setdefault(r["mint"], [])
        if stage in ("watch", "restore"):
            w.append({"at": float(r["ts"]), "decisions": []})
        elif stage == "decide":
            if not w:
                w.append({"at": float(r["ts"]), "decisions": []})
            at = float(d.get("validated_at") or d.get("decided_at") or r["ts"])
            if not start <= at < end:   # before the clock (never read, whatever the record says) or after the test
                continue
            decisions += 1
            w[-1]["decisions"].append(Decision(
                at=at, rule=d.get("rule"), decision=str(d.get("decision") or ""), bought=bool(d.get("bought")),
                again=bool(d.get("again")), gate=bool(d.get("gate", True)), scan_at=d.get("scan_at"),
                submitted_at=d.get("submitted_at"), outcome_at=d.get("outcome_at"),
                position_id=d.get("position_id"), fill_frac=d.get("fill_frac")))
    out = []
    for mint, ws in watches.items():
        decs = [x for w in ws for x in w["decisions"]]
        if not decs:
            continue
        opp = Opportunity(mint, mint[:6], ws[0]["at"], sorted(decs, key=lambda x: x.at))
        if not start <= opp.anchor < end:
            continue
        _attach(store, opp, contract)
        out.append(opp)
    out.sort(key=lambda o: (o.anchor, o.mint))
    return out, decisions, Coverage(ups)


def _attach(store, opp: Opportunity, contract: Contract) -> None:
    """The coin's decision path, its shadow trade (the replay's answer) and paper's position, from the journal."""
    row = store.query("SELECT data FROM decision_paths WHERE mint = ?", (opp.mint,))
    if row:
        try:
            p = json.loads(row[0]["data"])
            opp.path = p if p.get("v") == contract.versions["paths"] else None
            if opp.path is not None and opp.path.get("graduated_at") is not None:
                opp.graduated_at = float(opp.path["graduated_at"])
        except (ValueError, TypeError, AttributeError):
            opp.path = None
    row = store.query("SELECT data FROM shadow_trades WHERE mint = ?", (opp.mint,))
    if row:
        try:
            s = json.loads(row[0]["data"])
            opp.symbol = s.get("symbol") or opp.symbol
            # the replay's own answer: bought (an entry), never bought (no_entry), or not resolved yet (None)
            opp.replay_bought = (False if s.get("no_entry")
                                 else True if s.get("entry_ts") is not None or s.get("ret_pct") is not None else None)
            opp.replay_entry_ts, opp.replay_ret = s.get("entry_ts"), s.get("ret_pct")
            if opp.graduated_at is None and s.get("graduated_at") is not None:
                opp.graduated_at = float(s["graduated_at"])
        except (ValueError, TypeError, AttributeError):
            pass
    pid = next((d.position_id for d in opp.decisions if d.bought and d.position_id), None)
    if pid:
        row = store.query("SELECT exit_reason, entry_sol, pnl_sol, closed_at FROM positions WHERE id = ?", (pid,))
        if row and row[0]["entry_sol"]:
            r = row[0]
            opp.paper = {"reason": r["exit_reason"] or "", "closed_at": r["closed_at"],
                         "net": (r["pnl_sol"] or 0.0) / r["entry_sol"]}


def run_account(opps: list[Opportunity], contract: Contract, now: float, up: Coverage | None = None,
                decisions: int | None = None, outcome=None) -> Result:
    """One continuous reference account over the opportunities, in the order of their decisions (step 6). An
    admission is possible only at a recorded decision moment (the bot's own fresh read; a slot wait's later decision
    is one): the account never invents a look. At each: the rule must have passed; a free slot (positions hold theirs
    until their sale lands, an unresolved one to its settlement deadline); cash for the stake; the day's loss budget
    (certify's: the day's settled result less every open position of the day and the new one at the reserve stays
    above -stake_cap). `outcome(opp, at)` replaces `execute` (the dry run on data without decision paths)."""
    c = contract
    up = up or Coverage([])
    exits = c.exit_config()
    outcome = outcome or (lambda o, at: execute(o, at, c, exits, up))
    moments = sorted(((d.at, i, k) for i, o in enumerate(opps) for k, d in enumerate(o.decisions) if d.passed),
                     key=lambda m: (m[0], m[1], m[2]))
    if moments and moments[0][0] < c.clock_start:
        raise ValueError("a decision before the clock's start reached the account: nothing is read before it")
    book = Ledger(c)
    done: dict[str, Trade] = {}
    missed: dict[str, tuple[str, float]] = {}   # opportunity -> (why it was turned away, when)
    for at, i, k in moments:
        opp = opps[i]
        if opp.id in done:
            continue
        book.settle_to(at)
        why = book.refuses(at)
        if why:
            missed[opp.id] = (why, at)
            continue
        t = outcome(opp, at)
        book.admit(t, at)
        done[opp.id] = t
        missed.pop(opp.id, None)
    book.settle_to(now)
    trades = book.trades
    # an unresolved position held its slot to its deadline: if an opportunity was turned away meanwhile, resolving it
    # could change that admission (the eighth review's rule), so GO waits
    blocking = [t for t in trades if t.unresolved and any(
        t.decided_at <= when <= book.deadline(t) for why, when in missed.values() if why in MISSED)]
    days = _days(opps, trades, {k: v[0] for k, v in missed.items()}, c, now, up)
    unresolved = sum(1 for o in opps if o.eligibility == "unresolved")
    problems = []
    n_dec = decisions if decisions is not None else sum(len(o.decisions) for o in opps)
    if n_dec and unresolved / n_dec > c.max_unresolved_share:
        problems.append(f"{unresolved} of {n_dec} decisions have an unresolved rule check (over "
                        f"{c.max_unresolved_share:.0%})")
    if blocking:
        problems.append(f"{len(blocking)} admitted position(s) without evidence held a slot while an opportunity was "
                        f"turned away: no GO until resolved")
    short = [d for d in days if d.up_s is None or d.up_s < c.min_up_s]
    if len(short) > c.max_short_days:
        problems.append(f"{len(short)} days with the scanner up under {c.min_up_s / 3600:g} h (over "
                        f"{c.max_short_days}): coverage past its limit")
    return Result(c, opps, trades, days, unresolved, n_dec, blocking, problems)


class Ledger:
    """The reference account's running books, event by event: cash leaves at an admission (the order is out), comes
    back when the sale lands (or the reserve is charged at an unresolved position's deadline), and each day's
    settled result is kept as it comes. Two bookkeepings are compared after every event (the eight-part table's
    admission check: cash and tokens reconcile): the running cash against the sum of every flow. A disagreement is a
    bug, not a result: it raises."""

    def __init__(self, c: Contract):
        self.c = c
        self.cash = c.balance_sol
        self.trades: list[Trade] = []
        self.pending: list[Trade] = []   # admitted, their exit not yet applied to the cash
        self.realized = 0.0              # stakes, every closed position's net and every fee

    def deadline(self, t: Trade) -> float:
        return day_start(t.day) + DAY_S + self.c.settle_s

    def exit_of(self, t: Trade) -> float:
        return t.exit_at if t.net is not None and t.exit_at is not None else self.deadline(t)

    def settle_to(self, at: float) -> None:
        """Apply every exit landed by `at`, in time order (an unresolved position at its deadline, at the reserve)."""
        self.pending.sort(key=self.exit_of)
        while self.pending and self.exit_of(self.pending[0]) <= at:
            t = self.pending.pop(0)
            net = t.net if t.net is not None else -self.c.reserve
            self.cash += self.c.stake_sol * (1 + net)
            self.realized += net
            self._check(at)

    def refuses(self, at: float) -> str | None:
        """Why the account turns a passing coin away at `at`, or None: every slot held, no cash for the stake, or the
        day's budget (its settled result less every open position of the day and the new one at the reserve under
        -stake_cap, as certify.cohorts)."""
        c, day = self.c, day_of(at)
        if len(self.pending) >= c.slots:
            return "slots full"
        if self.cash < c.stake_sol:
            return "balance"
        settled = sum(t.net if t.net is not None else -c.reserve for t in self.trades
                      if t.day == day and t not in self.pending)
        still = sum(1 for t in self.pending if t.day == day)
        if settled - (still + 1) * c.reserve < -c.stake_cap:
            return "budget"
        return None

    def admit(self, t: Trade, at: float) -> None:
        self.cash -= self.c.stake_sol
        self.trades.append(t)
        self.pending.append(t)
        self._check(at)

    def _check(self, at: float) -> None:
        held = self.c.stake_sol * len(self.pending)
        if abs(self.cash + held - (self.c.balance_sol + self.c.stake_sol * self.realized)) > 1e-9:
            raise AssertionError(f"the reference account's cash and tokens don't reconcile at {at:.1f}")


def _days(opps, trades, missed, c: Contract, now: float, up: Coverage) -> list[Day]:
    """Every calendar day of the test that ended settle_s ago, in order, a day without buys at 0 (coverage: no day is
    dropped). A trade is the day of the decision that admitted it; an opportunity never admitted, its first pass's. A
    trade without a result at the day's settlement deadline counts the reserve as a loss; a day waits for missing
    decision paths at most evidence_wait_s (final after that, at the worst case)."""
    out = []
    d0 = c.clock_start
    by_day: dict[str, list[Trade]] = {}
    for t in trades:
        by_day.setdefault(t.day, []).append(t)
    opp_day: dict[str, list[Opportunity]] = {}
    for o in opps:
        key = day_of(next((t.decided_at for t in trades if t.opp == o.id), o.anchor))
        opp_day.setdefault(key, []).append(o)
    while d0 < c.end and now >= d0 + DAY_S + c.settle_s:
        day = day_of(d0)
        end = d0 + DAY_S
        d0 += DAY_S
        ts = sorted(by_day.get(day, []), key=lambda t: t.decided_at)
        s = bad = unresolved = 0
        for t in ts:
            if t.net is not None and t.exit_at is not None and t.exit_at <= end + c.settle_s:
                s += t.net
                bad += t.net < -c.reserve - 1e-9
            else:
                s -= c.reserve
                unresolved += 1
        os_ = opp_day.get(day, [])
        m = {k: sum(1 for o in os_ if missed.get(o.id) == k and o.id not in {t.opp for t in ts}) for k in MISSED}
        final = now >= end + c.evidence_wait_s or not any(t.waiting for t in ts)
        out.append(Day(certify.Cohort(day, len(ts), s, m["budget"], unresolved, bad),
                       opportunities=sum(1 for o in os_ if o.eligibility == "pass"), missed=m,
                       filled=sum(1 for t in ts if t.filled),
                       graduated=sum(1 for t in ts if t.filled and next(
                           (o.graduated_at for o in os_ if o.id == t.opp), None) is not None),
                       refused=sum(1 for o in os_ if o.eligibility == "refused"),
                       unresolved_eligibility=sum(1 for o in os_ if o.eligibility == "unresolved"),
                       up_s=up.by_day.get(day) if up.known else None, final=final))
    return out


def paired(res: Result) -> tuple[dict, list[str]]:
    """Paper against the reference account on the same opportunities (step 11): each kind of mismatch counted, keyed
    by opportunity, and GPT's two engineering alarms (an unexplained admission disagreement; a paired mean gap over 2
    points after 100 matched outcomes). The population mismatches (the replay against the rule) stand beside."""
    by = {t.opp: t for t in res.trades}
    k = {"replay buys, rule refuses": 0, "rule passes, replay doesn't buy": 0, "the account admits, paper doesn't": 0,
         "paper buys, the account refuses": 0, "both buy at different prices": 0, "entries match, exits differ": 0,
         "gross matches, net differs": 0}
    unexplained, gaps, price_gaps = 0, [], []
    for o in res.opportunities:
        t = by.get(o.id)
        if o.replay_bought and o.eligibility != "pass":
            k["replay buys, rule refuses"] += 1
        if o.eligibility == "pass" and o.replay_bought is False:
            k["rule passes, replay doesn't buy"] += 1
        if t is not None and not o.paper_bought:
            k["the account admits, paper doesn't"] += 1
            last = o.decisions[-1].decision
            if decision_class(last) not in ("account", "bought"):
                unexplained += 1
        if o.paper_bought and t is None:
            k["paper buys, the account refuses"] += 1
        if t is not None and t.filled and o.paper_bought:
            fill = next((d.fill_frac for d in o.decisions if d.bought and d.fill_frac), None)
            if fill and t.entry_px and abs(fill / t.entry_px - 1) > 0.005:
                k["both buy at different prices"] += 1
                price_gaps.append(fill / t.entry_px - 1)
            if o.paper and t.net is not None:
                if _kind(o.paper["reason"]) != _kind(t.reason):
                    k["entries match, exits differ"] += 1
                gaps.append(t.net - o.paper["net"])
    alarms = []
    if unexplained:
        alarms.append(f"ALARM: {unexplained} admission(s) paper refused for a reason that isn't its account's: an "
                      f"implementation disagreement to inspect")
    if len(gaps) >= 100 and abs(sum(gaps) / len(gaps)) > 0.02:
        alarms.append(f"ALARM: the paired mean gap is {100 * sum(gaps) / len(gaps):+.1f} points over {len(gaps)} "
                      f"matched outcomes (over 2): inspect the clock, the fills, the exits or the costs")
    k["matched outcomes"] = len(gaps)
    k["paired mean gap, points"] = round(100 * sum(gaps) / len(gaps), 2) if gaps else None
    k["mean fill gap, %"] = round(100 * sum(price_gaps) / len(price_gaps), 2) if price_gaps else None
    return k, alarms


def _kind(reason: str) -> str:
    r = (reason or "").lower()
    for key in ("hybrid", "agent", "buyback", "graduated", "time stop", "max hold", "dead coin", "failed"):
        if key in r:
            return key
    return "other"


def eight_part_table(res: Result, tested: bool = True) -> list[tuple[str, str, str, str]]:
    """The smallest trustworthy scorer's eight components (the seventh review, finding 13), each with its minimum
    design, the check that settles it, and what this run found."""
    c = res.contract
    ids = [o.id for o in res.opportunities]
    trades_ok = all(t.opp in set(ids) for t in res.trades) and len(ids) == len(set(ids))
    unres = [t for t in res.trades if t.unresolved]
    waiting = [t for t in unres if t.waiting]
    return [
        ("Opportunity identity", "one id a coin and first pass; every rule result and reason kept",
         "every account trade and every rule pass reconciles to one opportunity",
         f"{len(res.trades)} trades on {len(ids)} opportunities, ids unique: {'ok' if trades_ok else 'BROKEN'}"),
        ("Causal clock", "scan, validation, submission and landing apart; the anchor is the validation",
         "changing later events never changes an earlier decision (tests/test_scorer.py's perturbation fixture)",
         "draws keyed by opportunity; admissions from earlier exits only" + ("; tested" if tested else "")),
        ("Admission", f"stake {c.stake_sol:g} SOL, {c.slots} slots, balance {c.balance_sol:g}, the "
                      f"{c.stake_cap:g}-stake day budget, slot waits at recorded decisions, positions across midnight",
         "cash and tokens reconcile after every event", "reconciled after every event (a failure raises)"),
        ("Execution", f"latency drawn from {len(c.latency_s)} frozen value(s) (median "
                      f"{sorted(c.latency_s)[len(c.latency_s) // 2]:g} s), fail rate {c.fail_rate:.1%}, the frozen "
                      f"costs, the {c.buy_slippage_bps} bps limit",
         "matches decoded transaction examples", "NOT YET: no measured landing time or failure rate (the live stage)"),
        ("Exit machine", "the engine's decide_exit on the prices as known then, the sale's latency and retries",
         "makes the engine's decisions on the same event fixtures",
         "decide_exit itself; the buyback-done exit never fires (no boost mode in the evidence)"),
        ("Missing evidence", "admitted positions kept and charged the reserve; a slot held to the deadline",
         "missing evidence that changes a later admission blocks GO",
         f"{len(unres)} unresolved ({len(waiting)} waiting for a path), {len(res.blocking)} blocking"),
        ("Settlement", f"days settle {c.settle_s / 3600:g} h after they end, wait {c.evidence_wait_s / 3600:g} h for "
                       f"evidence; written days never change",
         "restart and rollover fixtures keep every obligation",
         f"{sum(1 for d in res.days if d.final)} of {len(res.days)} days final"),
        ("Diagnostics", "paper against the account by opportunity (paired)",
         "no unexplained admission mismatch before a GO",
         "; ".join(paired(res)[1]) or "no alarm"),
    ]
