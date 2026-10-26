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
        "boost_authority": str(Pubkey.from_bytes(raw[907:939])),   # who signs the buybacks (IDL, live Oct 26)
        "boost_enabled": bool(raw[939]),
    }


async def read_config(rpc) -> dict | None:
    res = await rpc.call("getAccountInfo", [global_config_address(), {"encoding": "base64"}])
    value = (res or {}).get("value") or {}
    data = value.get("data")
    if not isinstance(data, list) or not data:
        return None
    return decode_config(base64.b64decode(data[0]))


# The programs BOOST depends on (pump.fun's curve, PumpSwap, pump.fun's fees). Each is an upgradeable program: its
# account points at a ProgramData account whose header holds the slot it was last deployed in. pump.fun ships
# upgrades without notice (pump_fees on Oct 12 2026: no docs commit, no post, the settings above unchanged), so a new
# slot is the earliest sign that something about the trade may have changed.
PUMP_PROGRAMS = {
    "pump.fun curve": "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
    "PumpSwap": PUMP_AMM,
    "pump.fun fees": "pfeeUxB6jkeY1Hxd7CsFCAjcbHA9rWtchMGdZ6VojVZ",
}


def program_data_address(raw: bytes) -> str | None:
    """An upgradeable program account (tag 2): the ProgramData address it points at."""
    if len(raw) < 36 or struct.unpack_from("<I", raw, 0)[0] != 2:
        return None
    return str(Pubkey.from_bytes(raw[4:36]))


def deployed_slot(raw: bytes) -> int | None:
    """A ProgramData account (tag 3): the slot the program was last deployed in."""
    if len(raw) < 12 or struct.unpack_from("<I", raw, 0)[0] != 3:
        return None
    return struct.unpack_from("<Q", raw, 4)[0]


def _raw(acc) -> bytes | None:
    data = (acc or {}).get("data")
    return base64.b64decode(data[0]) if isinstance(data, list) and data else None


async def read_program_slots(rpc) -> dict[str, int] | None:
    """{program name: last deployed slot}, two reads; None if any program can't be read."""
    res = await rpc.call("getMultipleAccounts", [list(PUMP_PROGRAMS.values()), {"encoding": "base64"}])
    pdas = [program_data_address(r) if (r := _raw(a)) else None for a in (res or {}).get("value") or []]
    if len(pdas) != len(PUMP_PROGRAMS) or None in pdas:
        return None
    res = await rpc.call("getMultipleAccounts", [pdas, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 12}}])
    slots = [deployed_slot(r) if (r := _raw(a)) else None for a in (res or {}).get("value") or []]
    if len(slots) != len(PUMP_PROGRAMS) or None in slots:
        return None
    return dict(zip(PUMP_PROGRAMS, slots))
