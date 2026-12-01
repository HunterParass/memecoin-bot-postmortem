"""Debug helper for onchain.py: list the token-name candidates in a saved reserve account (only the reserves this
study reads: SOL and LSTs) and the bytes around them.

  python -I research/quant/round8/multiply/inspect_layout.py FILE.bin
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

raw = Path(sys.argv[1]).read_bytes()
print("size", len(raw))
for o in range(200, len(raw) - 400):
    b = raw[o:o + 32]
    n = b.rstrip(b"\0")
    if 2 <= len(n) <= 12 and all(48 <= x <= 122 for x in n) and b[len(n):] == bytes(32 - len(n)):
        ltv, liq = raw[o - 160], raw[o - 159]
        if 0 <= ltv <= liq <= 100 and liq > 0:
            bon = struct.unpack_from("<HHH", raw, o - 158)
            print(o, n, "ltv", ltv, "liq", liq, "bonus", bon, "curve0", struct.unpack_from("<4I", raw, o - 112),
                  "max_age", struct.unpack_from("<Q", raw, o + 64)[0])
