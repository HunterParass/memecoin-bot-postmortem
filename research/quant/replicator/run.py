"""replicator: score the finalist on the discovery days (pools from stage 2's cache, so a day doesn't rescan every
pool file; `--live` loads them through qlab.pools as the exam does) and save the trades with their diagnostics.

  python research/quant/replicator/run.py [--live] [--reading FINAL|BLIND|STRATPOOL|NAME=k:v,k:v] [days...]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402
import qlab  # noqa: E402
import finalists as F  # noqa: E402


def parse_reading(s: str) -> tuple[str, dict]:
    if s in ("FINAL", "BLIND", "STRATPOOL"):
        return s, dict(getattr(F, s))
    name, _, kv = s.partition("=")
    base, _, changes = kv.partition("+")
    rd = dict(getattr(F, base))
    for item in filter(None, changes.split(",")):
        k, v = item.split(":")
        rd[k] = {"True": True, "False": False}.get(v, v)
    return name, rd


def run(rd: dict, days: list[str], pools, diag: bool = True) -> pd.DataFrame:
    rows = []
    for d in days:
        rows += F.late_curve_trades(qlab, d, pools=pools, diag=diag, reading=rd)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    args = sys.argv[1:]
    live = "--live" in args
    name, rd = ("FINAL", dict(F.FINAL))
    if "--reading" in args:
        name, rd = parse_reading(args[args.index("--reading") + 1])
    days = [a for a in args if a[:2] == "20" and len(a) == 10] or qlab.days()
    pools = None if live else pd.read_parquet(HERE / "cache" / "pools.parquet")
    df = run(rd, days, pools)
    df.to_parquet(HERE / "cache" / f"trades_{name}{'_live' if live else ''}.parquet", index=False)
    ok = df[df["ret"].notna()]
    print(df["why"].value_counts().to_dict())
    print(qlab.report(f"replicator {name}", [dict(day=a, ret=b) for a, b in zip(ok["day"], ok["ret"])]))
