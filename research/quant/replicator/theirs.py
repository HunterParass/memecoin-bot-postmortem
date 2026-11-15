"""replicator: strat-pool's own finalists on the discovery days, as the exam runs them (exam.rows_of), saved for the
trade-by-trade comparison. Run from the repo root."""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import exam  # noqa: E402
import qlab  # noqa: E402

if __name__ == "__main__":
    t0 = time.time()
    sys.path.insert(0, str(HERE.parent / "strat-pool"))
    import poolsim  # noqa: E402

    print("data complete:", poolsim.data_complete(qlab), flush=True)
    poolsim.prefetch(qlab.days())            # one pools() scan per 6 days, cached in strat-pool/cache (ignored)
    out = exam.rows_of("strat-pool", qlab.days(), [])
    (HERE / "cache" / "theirs.json").write_text(json.dumps(out, default=str))
    for k, f in out["finalists"].items():
        print(qlab.report(k, f["disc"]), f["errors"][:3], flush=True)
    print(f"{time.time() - t0:.0f} s")
