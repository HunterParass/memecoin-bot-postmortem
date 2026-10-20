"""Where each pre-registered test keeps its first decisive verdict (read once), shared by the studies.

A record is a JSON file next to the journal plus an append-only log beside it (the same name, .log). The first
verdict of a test in EITHER counts, so losing or replacing the JSON file doesn't make a test readable again (third
outside review, Oct 20). Deleting both on purpose still would: local files can't prevent that. The JSON is replaced
atomically (written to a temporary file, then renamed over the old one).
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def _log(record: Path) -> Path:
    return record.with_suffix(".log")


def read(record: Path | None) -> dict:
    """{test: its first decisive entry}: the log's first entry of each test, then the JSON for any the log lacks."""
    out: dict = {}
    if record is None:
        return out
    if _log(record).exists():
        for line in _log(record).read_text(encoding="utf-8").splitlines():
            try:
                test, entry = json.loads(line)
            except ValueError:
                continue
            out.setdefault(test, entry)
    if record.exists():
        try:
            for test, entry in json.loads(record.read_text(encoding="utf-8")).items():
                out.setdefault(test, entry)
        except ValueError:
            pass
    return out


def first(record: Path | None, test: str) -> dict | None:
    return read(record).get(test)


def save(record: Path, test: str, entry: dict) -> None:
    """Keep `test`'s first decisive verdict: appended to the log, and the JSON rewritten atomically."""
    with open(_log(record), "a", encoding="utf-8") as fh:
        fh.write(json.dumps([test, entry]) + "\n")
    data = read(record)
    data.setdefault(test, entry)
    tmp = record.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, record)
