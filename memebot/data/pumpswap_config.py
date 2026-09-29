"""PumpSwap's global config: where pump.fun switches the BOOST buyback on and off (Ideas #194).

The BOOST strategy exists only because pump.fun buys back graduated coins. PumpSwap's global config account
carries the switch (`boost_enabled`, set by a boost authority) next to the pool fees and the buyback's share
of them. Layout from pump.fun's published IDL (pump_amm.json, GlobalConfig), checked against the live account
on Sept 29 2026 (949 bytes, boost_enabled 1).
"""

from __future__ import annotations

import base64
import struct

from solders.pubkey import Pubkey

PUMP_AMM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
DISCRIMINATOR = bytes([149, 8, 156, 202, 160, 252, 176, 217])


def global_config_address() -> str:
    return str(Pubkey.find_program_address([b"global_config"], Pubkey.from_string(PUMP_AMM))[0])


def decode_config(raw: bytes) -> dict | None:
    """The fields the bot watches, or None if the account isn't a GlobalConfig it knows."""
    if len(raw) < 940 or raw[:8] != DISCRIMINATOR:
        return None
    u64 = lambda off: struct.unpack_from("<Q", raw, off)[0]  # noqa: E731
    return {
        "lp_fee_bps": u64(40),
        "protocol_fee_bps": u64(48),
        "coin_creator_fee_bps": u64(313),
        "buyback_bps": u64(899),
        "boost_enabled": bool(raw[939]),
    }


async def read_config(rpc) -> dict | None:
    res = await rpc.call("getAccountInfo", [global_config_address(), {"encoding": "base64"}])
    value = (res or {}).get("value") or {}
    data = value.get("data")
    if not isinstance(data, list) or not data:
        return None
    return decode_config(base64.b64decode(data[0]))
