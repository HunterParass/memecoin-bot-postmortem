"""One rule for what counts as a verdict in a read-once record (research/registry.py, and the report's check that a
test has read its window, ShadowBook.verdict_kept). Eighth outside review: the two read records differently, so a
record the registry stopped at could still release the report's hidden results."""

from __future__ import annotations


def _text(x) -> bool:
    return isinstance(x, str) and x.strip() != ""


def entry_ok(test, entry) -> bool:
    """A test's first decisive entry: the test named by a non-empty string, and either a verdict (a non-empty
    string) or, for the tests that read several leads at once (E, T, M), its calls: a non-empty dict of lead name to
    call, both non-empty strings."""
    if not _text(test) or not isinstance(entry, dict):
        return False
    if "verdict" in entry:
        return _text(entry["verdict"])
    calls = entry.get("calls")
    return isinstance(calls, dict) and bool(calls) and all(_text(k) and _text(v) for k, v in calls.items())
