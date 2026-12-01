"""Engine checks on made-up data (no real price or NAV is used). Exits non-zero on a failed check.

Usage: python -I dryrun.py <scratch-root>     (writes <root>/dryrun/panel/...)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402


def make(root):
    days = [str(d) for d in np.arange(np.datetime64("2021-01-04"), np.datetime64("2022-12-31")) if
            np.is_busday(d)]
    T, N = len(days), 12
    P = np.full((N, T), 10.0)
    P[0, :] = 10.0 * np.exp(np.linspace(0, np.log(2), T))     # BDC 0 doubles over the sample
    P[1, 300:] = np.nan                                         # BDC 1 delists on day 300
    DV = np.full((N, T), 1e6)
    DIV = np.zeros((N, T))
    DIV[2, 100] = 0.5                                           # one dividend
    reports, navs = {}, {}
    ciks = [f"{i:010d}" for i in range(N)]
    for i, c in enumerate(ciks):
        ends = ["2020-12-31", "2021-03-31", "2021-06-30", "2021-09-30", "2021-12-31", "2022-03-31", "2022-06-30",
                "2022-09-30"]
        pubs = ["2021-03-01", "2021-05-10", "2021-08-09", "2021-11-08", "2022-03-01", "2022-05-09", "2022-08-08",
                "2022-11-07"]
        nav = 10.0 / (1 - 0.02 * i) if i else 10.0                # discounts 0%, -2%, -4% ... by construction
        reports[c] = [[e, p] for e, p in zip(ends, pubs)]
        navs[c] = [[e, nav, p, "FY" if e.endswith("12-31") else "Q"] for e, p in zip(ends, pubs)]
    d = os.path.join(root, "dryrun", "panel")
    os.makedirs(d, exist_ok=True)
    np.savez_compressed(os.path.join(d, "panel.npz"), days=np.array(days), tickers=np.array([f"T{i}" for i in
                        range(N)]), ciks=np.array(ciks), P=P, DV=DV, DIV=DIV, SF=np.ones((N, T)),
                        member_from=np.zeros(N, int), member_to=np.full(N, T), tb_daily=np.full(T, 0.0001),
                        SPY=np.linspace(100, 120, T))
    json.dump({"reports": reports, "navs": navs}, open(os.path.join(d, "reports.json"), "w"))
    return os.path.join(root, "dryrun")


def main(root):
    r = make(root)
    p = core.Panel(r)
    ok = True

    def check(name, cond):
        nonlocal ok
        print("ok  " if cond else "FAIL", name)
        ok &= bool(cond)

    decs = p.decision_days()
    sig = p.signals(decs)
    k = [i for i, d in enumerate(decs) if p.days[d] >= "2021-11-20"][0]
    check("discount of BDC 5 is -10%", abs(sig["delta"][k, 5] + 0.10) < 1e-9)
    check("BDC 0 at a premium as it grows", sig["delta"][k, 0] > 0)
    check("widest 3 are the highest numbers", set(core.widest(sig, k, 3).tolist()) == {11, 10, 9})
    check("NAV change is 0 when NAV is flat", abs(np.nanmax(np.abs(sig["navchg"][k]))) < 1e-12)
    ks = list(range(k, len(decs)))
    book = core.Book(p, [decs[i] for i in ks])
    picks = [np.array([0]) for _ in ks]
    o = book.run(picks, sig["cost"][ks])
    a, b = decs[k], p.T - 1
    grow = p.P[0, b] / p.P[0, a]
    check("holding BDC 0 gives its growth minus one purchase cost",
          abs(o["value"][-1] - grow * (1 - sig["cost"][k, 0])) < 1e-9)
    check("own NAV of a flat-NAV BDC is flat", abs(o["nav"][-1] - 1) < 1e-9)
    picks2 = [np.array([2, 3]) for _ in ks]
    o2 = book.run(picks2, sig["cost"][ks])
    check("dividend before the window does not count", abs(o2["value"][-1] - (1 - sig["cost"][k, 2])) < 1e-9)
    tb = core.rets(p.TBI[o["marks"]])
    check("monthly marks chain to the total", abs(np.prod(1 + core.rets(o["value"])) - o["value"][-1]) < 1e-9)
    check("T-bill marks positive", (tb > 0).all())
    check("marks are the start, month ends and the end only", o["marks"] == book.marks)
    # NAV index: a dividend of 0.5 on a NAV of 10 between period ends adds about 5% to that quarter
    i2 = 2
    j0 = p.didx["2021-03-31"] if "2021-03-31" in p.didx else None
    j1 = p.didx["2021-06-30"]
    check("NAV index adds the dividend over its quarter", abs(p.NI[i2, j1] / p.NI[i2, j0] - (1 + 0.5 / p.navs[i2][
        "2021-06-30"])) < 1e-9)
    rnd = core.random_null(book, picks2, [np.arange(12) for _ in ks], sig["cost"][ks], n_paths=50,
                           stat=lambda x: float(np.mean(core.rets(x["value"]))))
    check("random null runs", len(rnd) == 50 and np.isfinite(rnd).all())
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
