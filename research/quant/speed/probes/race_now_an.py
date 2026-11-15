"""Read race_now.py's JSON lines: for each curve that entered the top zone (~99%+ of the graduation price) while the
probe was connected, was its first write already complete, and if not, how long until the complete write?
Mechanism only (slots, arrival times, the complete flag). Usage: python -I race_now_an.py <race_now.jsonl>"""
import json
import sys

rows = [json.loads(x) for x in open(sys.argv[1])]
connects = [r["at"] for r in rows if r["k"] == "connect"]
start = connects[0] if connects else rows[0]["at"]
end = rows[-1]["at"]
first, done, z1 = {}, {}, {}
for r in rows:
    if r["k"] == "z1":
        z1.setdefault(r["curve"], r["at"])
    if r["k"] != "w":
        continue
    c = r["curve"]
    first.setdefault(c, r)
    if r["complete"] == 1:
        done.setdefault(c, r)
# a curve whose first write came in the first 60 s may have entered the zone before the probe connected
fresh = {c: r for c, r in first.items() if r["at"] - start > 60}
if z1 and len(sys.argv) < 3 or (len(sys.argv) > 2 and sys.argv[2] == "organic"):
    # organic: seen climbing through the 25-99% zone at least 30 s before reaching the top (not bought out at once)
    fresh = {c: r for c, r in fresh.items() if c in z1 and r["at"] - z1[c] >= 30}
    print("organic curves only (seen in the 25-99% zone 30 s+ before the top zone)")
born_done = [c for c, r in fresh.items() if r["complete"] == 1]
opened = {c: r for c, r in fresh.items() if r["complete"] != 1}
waits, slots, never = [], [], 0
for c, r in opened.items():
    d = done.get(c)
    if d is None:
        never += 1
        continue
    waits.append(d["at"] - r["at"])
    slots.append(d["slot"] - r["slot"])
print(f"probe {(end - start) / 60:.0f} min, {len(connects)} connection(s), {sum(r['k'] == 'drop' for r in rows)} drops")
print(f"curves first seen in the top zone after the first minute: {len(fresh)}")
print(f"  already complete in that first write (finished in the slot that reached ~99%): {len(born_done)}")
print(f"  open at the first write: {len(opened)}; of them completed during the probe: {len(waits)}, not (yet): {never}")
if waits:
    ws = sorted(waits)
    ss = sorted(slots)
    print("  seconds from the first open write to the complete write:", [round(w, 1) for w in ws])
    print("  slots:", ss)
    for lag in (0.5, 1, 2, 3, 5, 10):
        still = sum(w > lag for w in waits) + never
        print(f"  still open {lag:>4} s after the first open write: {still} of {len(opened)} "
              f"({still / len(opened):.0%})")
