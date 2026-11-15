"""Write out/choose.md and out/poll_choose.md: every registered variant's choose-weeks score (and the check weeks
of those that were checked)."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import search  # noqa: E402
import search_poll  # noqa: E402

HEAD = ["| # | variant | trades (Aug 10-30) | mean 2 s | w/o top 1% | mean 3 s | w/o top 1% | score | weeks (2 s) | "
        "check weeks: trades, mean 2 s / 3 s |", "|---|---|---|---|---|---|---|---|---|---|"]
for mod, cj, kj, dst in ((search, "choose.json", "checked.json", "choose.md"),
                         (search_poll, "poll_choose.json", "poll_checked.json", "poll_choose.md")):
    ch = json.loads((HERE / "out" / cj).read_text())
    ck = json.loads((HERE / "out" / kj).read_text())
    L = list(HEAD)
    for i, name in enumerate(mod.REG, 1):
        r = ch[name]
        a, b = r["lat2"], r["lat3"]
        c = ck.get(name)
        cs = f"{c['lat2']['n']:.0f}, {c['lat2']['mean']:+.2f} / {c['lat3']['mean']:+.2f}" if c else ""
        L.append(f"| {i} | {name} | {a['n']:.0f} | {a['mean']:+.2f} | {a['wo']:+.2f} | {b['mean']:+.2f} | {b['wo']:+.2f} | "
                 f"{r['score']:+.2f} | {' / '.join(f'{w:+.1f}' for w in a['weeks'])} | {cs} |")
    (HERE / "out" / dst).write_text("\n".join(L) + "\n")
    print(dst, len(mod.REG), "variants")
