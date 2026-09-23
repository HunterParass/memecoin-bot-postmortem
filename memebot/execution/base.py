"""Executor interface shared by paper and live trading."""

from __future__ import annotations

from typing import Protocol

from ..models import Fill, OrderRequest


class Executor(Protocol):
    simulated: bool

    async def buy(self, req: OrderRequest) -> Fill: ...

    async def sell(self, req: OrderRequest) -> Fill: ...

    async def close(self) -> None: ...
