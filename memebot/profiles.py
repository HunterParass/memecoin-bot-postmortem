"""Settings tuned to the size of the bankroll (`memebot init --bankroll 0.8`).

With a small account the fixed costs of each trade (transaction fees, the
token-account deposit) are a much bigger share of every position, and a
5-position spread leaves each position too small to be worth its fees.
The small-account profile trades fewer, slightly larger positions and keeps
a fee reserve.
"""

from __future__ import annotations

import re
from typing import Any

SMALL_ACCOUNT_MAX_SOL = 3.0


def bankroll_overrides(bankroll_sol: float) -> dict[tuple[str, str], Any]:
    """(section, key) -> value for config.yaml."""
    b = float(bankroll_sol)
    out: dict[tuple[str, str], Any] = {("risk", "starting_balance_sol"): round(b, 4)}
    if b >= SMALL_ACCOUNT_MAX_SOL:
        return out
    out.update({
        ("risk", "risk_per_trade_pct"): 2.0,
        ("risk", "max_position_pct"): 15,
        ("risk", "min_position_sol"): round(max(0.02, b * 0.05), 3),
        ("risk", "max_position_sol"): round(max(0.05, b * 0.15), 3),
        ("risk", "max_open_positions"): 3,
        ("risk", "max_positions_per_strategy"): 2,
        ("risk", "reserve_sol"): round(max(0.03, b * 0.04), 3),
        ("risk", "daily_loss_limit_pct"): 10,
        ("risk", "max_drawdown_pct"): 30,
        ("profit_sweep", "min_sweep_sol"): round(max(0.03, b * 0.06), 3),
        # The nightly Claude review needs paid API credit (a Claude Pro plan does not include it).
        ("review", "enabled"): False,
    })
    return out


def _fmt(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def apply_overrides(yaml_text: str, overrides: dict[tuple[str, str], Any]) -> str:
    """Change `key: value` lines inside top-level sections, keeping comments and layout.
    Keys missing from a section are appended to the end of that section."""
    lines = yaml_text.splitlines()
    pending = dict(overrides)
    section = None
    section_end: dict[str, int] = {}
    for i, line in enumerate(lines):
        top = re.match(r"^([A-Za-z_]+):", line)
        if top:
            section = top.group(1)
            section_end[section] = i
            continue
        if section is None:
            continue
        if line.strip():
            section_end[section] = i
        m = re.match(r"^(  )([A-Za-z_]+):(\s*)([^#\n]*?)(\s*#.*)?$", line)
        if m and (section, m.group(2)) in pending:
            value = _fmt(pending.pop((section, m.group(2))))
            comment = m.group(5) or ""
            if comment:  # keep the comment column where it was
                gap = len(comment) - len(comment.lstrip())
                pad = max(1, gap + len(m.group(4)) - len(value))
                comment = " " * pad + comment.lstrip()
            lines[i] = f"{m.group(1)}{m.group(2)}: {value}{comment}"
    # append missing keys at the end of their section (or as a new section)
    for (sec, key), value in sorted(pending.items(), key=lambda kv: -section_end.get(kv[0][0], 10**9)):
        if sec in section_end:
            lines.insert(section_end[sec] + 1, f"  {key}: {_fmt(value)}")
        else:
            lines.extend([f"{sec}:", f"  {key}: {_fmt(value)}"])
    return "\n".join(lines) + "\n"
