"""The portfolio engine, the random-picks null and the block bootstrap (shared by study.py and selftest.py).

A period is a list of months. Each month has: the trade index r (a daily close), the next trade index, the pool
(token indices), and for every token that may be held, its value path relative to the trade close ("rel", with a
token that stops trading sold at its last close and kept as cash) and its per-side cost rate.
"""
import numpy as np

FEE = 0.001
FORCED_SLIP = 0.01


def slip_of(median_vol):
    if median_vol >= 100e6:
        return 0.0005
    if median_vol >= 20e6:
        return 0.001
    if median_vol >= 5e6:
        return 0.0025
    if median_vol >= 1e6:
        return 0.005
    return FORCED_SLIP


def run_portfolio(months, picks, cost_mult=1.0, income=None):
    """Simulate equal-weight holdings. picks[m] = list of token indices held from month m's trade close.
    Returns (daily values from the first trade close to the last close, including the start value 1 before the
    first purchase; total cost paid; mean monthly turnover as buys+sells share).
    income[m][k] (optional): cash income as a fraction of the token's starting value, added at month end."""
    vals = [1.0]
    value = 1.0
    hold = {}  # token -> value
    cash = value
    tot_cost, turns = 0.0, []
    for m, mo in enumerate(months):
        tgt = picks[m]
        total = cash + sum(hold.values())
        w_d = {k: v / total for k, v in hold.items()}
        w_t = {k: 1.0 / len(tgt) for k in tgt} if tgt else {}
        cost, turn = 0.0, 0.0
        for k in set(w_d) | set(w_t):
            dw = abs(w_t.get(k, 0.0) - w_d.get(k, 0.0))
            turn += dw
            cost += dw * (FEE + mo["slip"].get(k, FORCED_SLIP)) * cost_mult
        turns.append(turn)
        total *= (1.0 - cost)
        tot_cost += cost
        hold ={k: total * w for k, w in w_t.items()}
        cash = total - sum(hold.values())
        # daily path through this month (excluding the trade day itself, which is the previous mark)
        n = mo["ndays"]
        path = np.full(n, cash)
        end_hold, end_cash = {}, cash
        for k, v in hold.items():
            rel = mo["rel"][k]
            sold = mo["sold_at"].get(k)
            if sold is None:
                path += v * rel
                end_hold[k] = v * rel[-1]
            else:
                exit_cost = (FEE + FORCED_SLIP) * cost_mult
                p = v * rel.copy()
                p[sold:] = v * rel[sold] * (1 - exit_cost)
                path += p
                end_cash += v * rel[sold] * (1 - exit_cost)
                tot_cost += exit_cost * v / total if total > 0 else 0.0
            if income is not None:
                inc = v * income[m].get(k, 0.0)
                path[-1] += inc
                end_cash += inc
        vals.extend(path.tolist())
        hold, cash = end_hold, end_cash
    # final liquidation at the last close
    total = cash + sum(hold.values())
    exit_c = sum(v * (FEE + months[-1]["slip_end"].get(k, FORCED_SLIP)) * cost_mult for k, v in hold.items())
    vals[-1] = total - exit_c
    tot_cost += exit_c / total if total > 0 else 0.0
    return np.array(vals), tot_cost, float(np.mean(turns)) if turns else 0.0


def random_picks(months, rule_picks, rng):
    """One random portfolio with the rule's size and name turnover each month, drawn from the same pool."""
    out, prev = [], []
    prev_rule = []
    for m, mo in enumerate(months):
        pool = mo["pool"]
        n = len(rule_picks[m])
        rule_dropped = len(set(prev_rule) - set(rule_picks[m]))
        cur = [k for k in prev if k in pool]
        forced = len(prev) - len(cur)
        extra = max(0, rule_dropped - forced)
        if extra and cur:
            drop = set(rng.choice(cur, size=min(extra, len(cur)), replace=False).tolist())
            cur = [k for k in cur if k not in drop]
        if len(cur) > n:
            cur = rng.choice(cur, size=n, replace=False).tolist()
        avail = [k for k in pool if k not in cur]
        need = n - len(cur)
        if need > 0 and avail:
            cur = cur + rng.choice(avail, size=min(need, len(avail)), replace=False).tolist()
        out.append(cur)
        prev, prev_rule = cur, rule_picks[m]
    return out


def weekly_marks(vals, start_offset=0):
    """Values every 7 days from the start (index 0 = the value before the first purchase)."""
    idx = np.arange(start_offset, len(vals), 7)
    return vals[idx]


def block_boot_mean_p(diff, nboot=10000, block=4, seed=20261201):
    """Circular block bootstrap, centred: share of resampled means (minus the observed) >= the observed mean."""
    diff = np.asarray(diff, float)
    n = len(diff)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(nboot, -1)[:, :n] % n
    means = diff[idx].mean(axis=1)
    obs = diff.mean()
    return float(np.mean(means - obs >= obs)), float(obs)


def sharpe(r):
    r = np.asarray(r, float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(52)) if sd > 0 else 0.0


def block_boot_sharpe_p(ra, rb, nboot=10000, block=4, seed=20261202):
    """Paired circular block bootstrap of the Sharpe gap (simple weekly returns), centred."""
    ra, rb = np.asarray(ra, float), np.asarray(rb, float)
    n = len(ra)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(nboot, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(nboot, -1)[:, :n] % n
    a, b = ra[idx], rb[idx]
    sa = a.mean(1) / a.std(1, ddof=1) * np.sqrt(52)
    sb = b.mean(1) / b.std(1, ddof=1) * np.sqrt(52)
    gap = np.nan_to_num(sa - sb)
    obs = sharpe(ra) - sharpe(rb)
    return float(np.mean(gap - obs >= obs)), float(obs)


def max_drawdown(vals):
    peak = np.maximum.accumulate(vals)
    return float(np.min(vals / peak - 1.0))
