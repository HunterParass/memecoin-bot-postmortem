"""Read ws_lag.py's JSON lines: how late each curve-write notification arrived, against the node's own slot clocks."""
import json
import statistics as st
import sys
from collections import defaultdict


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))]


def show(name, xs):
    xs = [x * 1000 for x in xs]
    if not xs:
        print(f"{name}: none")
        return
    print(f"{name}: n={len(xs)} p10 {pct(xs, .1):.0f} p50 {pct(xs, .5):.0f} p90 {pct(xs, .9):.0f} "
          f"max {max(xs):.0f} ms")


for path in sys.argv[1:]:
    print("==", path)
    su = defaultdict(dict)      # slot -> type -> (node ts s, arrival s)
    slot_at = {}
    prog = defaultdict(list)    # sub -> [(slot, at, acct)]
    for line in open(path):
        d = json.loads(line)
        k = d.get("k")
        if k == "su":
            su[d["slot"]][d["type"]] = (d["ts"] / 1000.0 if d.get("ts") else None, d["at"])
        elif k == "slot":
            slot_at.setdefault(d["slot"], d["at"])
        elif k == "prog":
            prog[d["sub"]].append((d["slot"], d["at"], d["acct"]))
    # clock check: arrival minus the node's own timestamp for each stage (one-way network + our clock offset)
    for typ in ("firstShredReceived", "completed", "frozen", "optimisticConfirmation", "root"):
        show(f"  {typ}: arrival - node ts", [v[typ][1] - v[typ][0] for v in su.values() if typ in v and v[typ][0]])
    show("  slot length (firstShred to next firstShred)",
         [su[s + 1]["firstShredReceived"][0] - su[s]["firstShredReceived"][0]
          for s in su if "firstShredReceived" in su[s] and "firstShredReceived" in su.get(s + 1, {})])
    show("  firstShred -> frozen (node)", [v["frozen"][0] - v["firstShredReceived"][0] for v in su.values()
                                           if "frozen" in v and "firstShredReceived" in v])
    show("  frozen -> optimisticConfirmation (node)", [v["optimisticConfirmation"][0] - v["frozen"][0]
                                                       for v in su.values()
                                                       if "frozen" in v and "optimisticConfirmation" in v])
    for sub, name in ((3, "processed"), (4, "confirmed")):
        rows = prog.get(sub, [])
        first = {}
        for slot, at, acct in rows:
            first.setdefault((slot, acct), at)
        print(f"  {name}: {len(rows)} notifications, {len(first)} distinct (slot, curve)")
        show(f"    arrival - firstShredReceived (node ts)",
             [at - su[s]["firstShredReceived"][0] for (s, _), at in first.items()
              if "firstShredReceived" in su.get(s, {})])
        show(f"    arrival - frozen (node ts)",
             [at - su[s]["frozen"][0] for (s, _), at in first.items() if "frozen" in su.get(s, {})])
        show(f"    arrival - our slotNotification arrival",
             [at - slot_at[s] for (s, _), at in first.items() if s in slot_at])
    p, c = prog.get(3, []), prog.get(4, [])
    pf, cf = {}, {}
    for s, at, a in p:
        pf.setdefault((s, a), at)
    for s, at, a in c:
        cf.setdefault((s, a), at)
    both = [cf[k] - pf[k] for k in cf if k in pf]
    show("  confirmed - processed, same (slot, curve)", both)
    print(f"  confirmed writes also seen processed: {len(both)} of {len(cf)}; processed not confirmed: "
          f"{len([k for k in pf if k not in cf])}")
