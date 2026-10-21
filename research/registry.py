"""Where each pre-registered test keeps its first decisive verdict (read once), shared by the studies.

A record is a JSON file next to the journal plus an append-only log beside it (the same name, .log). The first
verdict of a test in EITHER counts, so losing or replacing the JSON file doesn't make a test readable again (third
outside review, Oct 20). Deleting both on purpose still would: local files can't prevent that. The JSON is replaced
atomically (written to a temporary file, then renamed over the old one).

Fourth outside review, Oct 20: a damaged record or log stops the reading (RegistryError) instead of being skipped, which
could have let a test be read a second time; verdicts kept only in the JSON (written before the log existed) are copied
into the log before anything new is written; a reading holds a lock file beside the record, so two runs at once can't
both take the first read; and the studies need the bot's config file to exist (load_config falls back to defaults
without one, which put the record somewhere else).

Sixth outside review, Oct 21 (finding 8): every entry is checked when read, a log line must be [test name, entry] and
a JSON item test name: entry, each entry a dict with a verdict (or a model's calls). {"night": null} used to read as
"no verdict", the same as a test nobody has read; anything malformed now stops the reading (RegistryError) like a
damaged file does.
"""

from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

LOCK_STALE_S = 2 * 3600.0   # a lock older than this was left by a run that died: taken over


class RegistryError(Exception):
    """The record can't be trusted or used right now: nothing is read until it is fixed."""


def _log(record: Path) -> Path:
    return record.with_suffix(".log")


def _is_entry(entry) -> bool:
    """A verdict (a non-empty string) or a model's calls (a non-empty dict or list); seventh review: key presence
    alone let {"verdict": null} through."""
    if not isinstance(entry, dict):
        return False
    if "verdict" in entry:
        return isinstance(entry["verdict"], str) and entry["verdict"].strip() != ""
    return isinstance(entry.get("calls"), (dict, list)) and bool(entry["calls"])


def _checked(test, entry, where: str):
    if not isinstance(test, str) or not test or not _is_entry(entry):
        raise RegistryError(f"{where} isn't a verdict ({str([test, entry])[:80]}): nothing is read until it is "
                            f"repaired by hand")
    return test, entry


def read(record: Path | None) -> dict:
    """{test: its first decisive entry}: the log's first entry of each test, then the JSON for any the log lacks."""
    out: dict = {}
    if record is None:
        return out
    if _log(record).exists():
        for n, line in enumerate(_log(record).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except ValueError as exc:
                raise RegistryError(f"{_log(record)} line {n} is damaged ({exc}): nothing is read until it is "
                                    f"repaired by hand (keep every intact line)") from exc
            if not isinstance(item, list) or len(item) != 2:
                raise RegistryError(f"{_log(record)} line {n} isn't [test, verdict]: nothing is read until it is "
                                    f"repaired by hand (keep every intact line)")
            test, entry = _checked(item[0], item[1], f"{_log(record)} line {n}")
            out.setdefault(test, entry)
    if record.exists():
        try:
            data = json.loads(record.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise RegistryError(f"{record} is damaged ({exc}): nothing is read until it is repaired by hand") from exc
        if not isinstance(data, dict):
            raise RegistryError(f"{record} isn't a record of verdicts: nothing is read until it is repaired by hand")
        for test, entry in data.items():
            out.setdefault(*_checked(test, entry, f"{record}'s {test!r}"))
    return out


def first(record: Path | None, test: str) -> dict | None:
    return read(record).get(test)


def migrate(record: Path) -> int:
    """Copy into the log every verdict the JSON holds and the log doesn't (written before the log existed), so losing
    the JSON can't lose them. Returns how many."""
    read(record)                  # checks every entry first
    logged: set = set()
    if _log(record).exists():
        for line in _log(record).read_text(encoding="utf-8").splitlines():
            if line.strip():
                logged.add(json.loads(line)[0])
    if not record.exists():
        return 0
    data = json.loads(record.read_text(encoding="utf-8"))
    todo = [(k, v) for k, v in data.items() if k not in logged]
    if todo:
        with open(_log(record), "a", encoding="utf-8") as fh:
            for k, v in todo:
                fh.write(json.dumps([k, v]) + "\n")
    return len(todo)


def save(record: Path, test: str, entry: dict) -> None:
    """Keep `test`'s first decisive verdict: appended to the log, and the JSON rewritten atomically."""
    read(record)                  # a damaged record stops the write too
    migrate(record)
    with open(_log(record), "a", encoding="utf-8") as fh:
        fh.write(json.dumps([test, entry]) + "\n")
    data = read(record)
    data.setdefault(test, entry)
    tmp = record.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, record)


@contextmanager
def lock(record: Path):
    """Hold the record for one reading: a second run at the same time is refused (RegistryError) rather than both
    taking the first read. A lock left by a run that died is taken over after LOCK_STALE_S."""
    path = record.with_suffix(".lock")
    for attempt in (1, 2):
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                age = time.time() - path.stat().st_mtime
            except FileNotFoundError:
                continue
            if age < LOCK_STALE_S or attempt == 2:
                raise RegistryError(f"another reading holds {path.name} (since {age / 60:.0f} min ago): run it again "
                                    f"when that one is done (a lock older than {LOCK_STALE_S / 3600:g} h is taken over)")
            path.unlink(missing_ok=True)
    else:
        raise RegistryError(f"couldn't take {path.name}: run it again")
    try:
        os.write(fd, f"{os.getpid()} {time.time():.0f}\n".encode())
        os.close(fd)
        yield
    finally:
        path.unlink(missing_ok=True)


def config_file(config: str | None, default: Path) -> Path:
    """The bot's config file the studies read the journal's place from; it must exist (load_config would quietly use
    the defaults, and with them another journal and another record)."""
    path = Path(config) if config else default
    if not path.exists():
        raise RegistryError(f"no config at {path}: the journal and its verdict record can't be located, so nothing "
                            f"is read (pass --config, or --db for the journal itself)")
    return path
