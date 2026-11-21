"""Every chain request the bot makes accepts version-1 transactions (Nov 21).

The decision-path recorder v4 asked Helius for `maxSupportedTransactionVersion: 0`. The node refused every read that
met a version-1 transaction ("Transaction version (1) is not supported by the requesting client"), so no v4 path was
ever kept (the owner's doctor, Nov 21). chain_tape has asked for 1 since Nov 6. This test keeps every request in the
bot's own code at 1 or more.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "memebot"
PAT = re.compile(r"""["']maxSupportedTransactionVersion["']\s*:\s*(\d+)""")


def test_every_request_accepts_version_1():
    seen, low = 0, []
    for path in sorted(ROOT.rglob("*.py")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for m in PAT.finditer(line):
                seen += 1
                if int(m.group(1)) < 1:
                    low.append(f"{path.relative_to(ROOT.parent)}:{n}")
    assert seen >= 8, f"expected the bot's chain requests, found {seen}"
    assert not low, f"requests that refuse version-1 transactions: {low}"
