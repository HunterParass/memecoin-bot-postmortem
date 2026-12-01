"""The name filter: drop any ticker (or text token) that contains the name of an AI lab or model.

The brief forbids writing such names in any file, so the list is kept only as truncated SHA-256 hashes of the
lowercase words (43 words, 3 to 11 letters). A string is flagged when any run of letters in it, lowercased,
contains one of the hashed words. Over-matching is accepted: a flagged coin is simply left out (counted, not named).

  python -I namefilter.py FILE...     exits 1 and prints the line numbers of any flagged token (a pre-commit scan)
"""
import hashlib
import re
import sys

HASHES = {
    (3, '053ea4804ef1bb33'), (3, '6fcba5d96a4fadfd'), (4, '67f2d22514622d1b'), (4, '9058f79c893a1d7e'),
    (4, 'a4c745facd3a9215'), (4, 'add92b9cde2bdbf3'), (4, 'e12ce8285efc67c6'), (4, 'e4f9c522e1c89280'),
    (5, '09cf980b5ff304ac'), (5, '194cbf5c4433b278'), (5, '3fb22a5597fb91ee'), (5, '57de4cf40144bdf7'),
    (5, '5a5110ebe1544b31'), (5, 'b5d641b432cca81e'), (5, 'cd3ebf2708df4d4c'), (5, 'fc5a1047f5919892'),
    (6, '5d72436256ada538'), (6, '72e8088a05b38ae3'), (6, '7d3194f79e645c42'), (6, 'c857d09db23e6822'),
    (6, 'c9ad8f2cc1294afa'), (7, '3ea125d0bff386e6'), (7, '60965168ce762e94'), (7, '920510199770f4d6'),
    (7, 'c97504235ab15009'), (8, '2a62945e88351cb2'), (8, '6749675d80a1faa7'), (8, '6f7ac1823da81d2e'),
    (8, '90642c3dd333bc0e'), (9, 'c70eca6b0f88f44d'), (10, '45d780f82c9247fc'), (10, 'd931372ba7f836a0'),
    (11, '06e88eae7ee0b406'),
    # ten more, added before any price was read (PLAN.md Amendments)
    (4, '586937124e151c46'), (5, '8a105898989c6e17'), (6, '3669ffb921cca6ee'), (6, '7a65bc79c296ae06'),
    (7, '2c348893efb2316e'), (7, 'e1517be14d06cdb7'), (7, 'fb49d6d5dd712290'), (8, '66c6f57f73358bfa'),
    (8, '751a16d8cb41ea83'), (10, 'e853b4e183ed0870'),
}
LENGTHS = sorted({n for n, _ in HASHES})


def _hit(word: str) -> bool:
    for n in LENGTHS:
        for i in range(len(word) - n + 1):
            if (n, hashlib.sha256(word[i:i + n].encode()).hexdigest()[:16]) in HASHES:
                return True
    return False


def flagged(s: str) -> bool:
    """True if any run of letters in s contains a listed name."""
    return any(_hit(w) for w in re.findall(r"[a-z]+", (s or "").lower()))


def scan(path) -> list:
    bad = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if flagged(line):
                bad.append(i)
    return bad


if __name__ == "__main__":
    rc = 0
    for p in sys.argv[1:]:
        b = scan(p)
        if b:
            rc = 1
            print(p, "flagged lines:", b[:20])
    sys.exit(rc)
