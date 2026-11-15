"""replicator: the frozen finalist run exactly as the exam runs it (exam.rows_of, pools through qlab.pools), on the
discovery days; it must give run.py's FINAL number."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import exam  # noqa: E402
import qlab  # noqa: E402

if __name__ == "__main__":
    out = exam.rows_of("replicator", qlab.days(), [])
    (HERE / "cache" / "exam_rows.json").write_text(json.dumps(out, default=str))
    for k, f in out["finalists"].items():
        rows = f["disc"]
        print(qlab.report(k, rows, tried=2), "errors:", f["errors"][:3])
        print(qlab.report(k + " (at the 67 tries behind the rule)", rows, tried=67))
        print("most open at once:", exam.most_open(rows))
