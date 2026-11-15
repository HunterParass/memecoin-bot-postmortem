"""The buy's price between the trigger and the fill: the lab's convention (the last curve price 2 s after the
decision) against dearer fills (the average of the window's trades, halfway to the trigger's price, the highest)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402
import lc  # noqa: E402
import qlab  # noqa: E402

coins = data.load()
print("| entry | buy filled at | latency | trades | mean % | w/o top 1% | median | Aug 10-30 | Aug 31-Sep 13 | 90% interval | P(mean<=0) |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
NAMES = {"last": "the last price (as scored)", "mean": "the average trade price of the window",
         "mid": "halfway to the trigger's price", "worst": "the window's highest price"}
for x in (0.99, 0.995, 0.997):
    for bf in ("last", "mean", "mid", "worst"):
        for lat in (2.0, 3.0):
            rows = lc.run(coins, lc.params(x=x, buy_fill=bf, lat=lat))
            a, b = data.halves(rows)
            e = qlab.evaluate(rows)
            print(f"| {x:g} | {NAMES[bf]} | {lat:g} s | {len(rows)} | {e['mean']:+.2f} | {e['mean_wo_top1pct']:+.2f} | "
                  f"{e['median']:+.2f} | {lc.mean(a):+.2f} | {lc.mean(b):+.2f} | {e['lo90']:+.2f} to {e['hi90']:+.2f} | "
                  f"{e['p_mean_le_0']:.3f} |", flush=True)
