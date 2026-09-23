"""RugCheck API client (https://api.rugcheck.xyz, Swagger at /swagger).

`/v1/tokens/{mint}/report/summary` returns a score and a list of risks;
`/v1/tokens/{mint}/report` returns the full report (holders, markets, LP lock).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..utils.http import HttpApi


@dataclass
class RugRisk:
    name: str
    level: str  # "danger" | "warn" | "info"
    score: float
    value: str = ""
    description: str = ""


@dataclass
class RugReport:
    mint: str
    score: float | None
    score_normalised: float | None
    risks: list[RugRisk] = field(default_factory=list)
    rugged: bool = False
    lp_locked_pct: float | None = None
    insiders_detected: int | None = None
    creator: str | None = None
    raw: dict = field(default_factory=dict)

    @property
    def danger_risks(self) -> list[RugRisk]:
        return [r for r in self.risks if r.level.lower() == "danger"]


def parse_report(mint: str, d: dict[str, Any]) -> RugReport:
    risks = [
        RugRisk(
            name=str(r.get("name", "")),
            level=str(r.get("level", "")),
            score=float(r.get("score") or 0),
            value=str(r.get("value") or ""),
            description=str(r.get("description") or ""),
        )
        for r in d.get("risks") or []
        if isinstance(r, dict)
    ]
    lp = d.get("lpLockedPct")
    if lp is None:
        markets = d.get("markets") or []
        pcts = [((m.get("lp") or {}).get("lpLockedPct")) for m in markets if isinstance(m, dict)]
        pcts = [p for p in pcts if p is not None]
        lp = max(pcts) if pcts else None
    return RugReport(
        mint=mint,
        score=d.get("score"),
        score_normalised=d.get("score_normalised"),
        risks=risks,
        rugged=bool(d.get("rugged")),
        lp_locked_pct=lp,
        insiders_detected=d.get("graphInsidersDetected"),
        creator=d.get("creator"),
        raw=d,
    )


class RugCheck(HttpApi):
    name = "rugcheck"

    def __init__(self, base_url: str, rate_per_s: float, api_key: str | None = None, **kw: Any) -> None:
        headers = {"X-API-KEY": api_key} if api_key else {}
        super().__init__(base_url, rate_per_s, headers=headers, **kw)

    async def summary(self, mint: str) -> RugReport | None:
        d = await self.get(f"/v1/tokens/{mint}/report/summary", allow_404=True)
        return parse_report(mint, d) if d else None

    async def report(self, mint: str) -> RugReport | None:
        d = await self.get(f"/v1/tokens/{mint}/report", allow_404=True)
        return parse_report(mint, d) if d else None
