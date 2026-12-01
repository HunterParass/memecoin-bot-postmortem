"""Shared paths and constants for the round-number study (see PLAN.md; every number here is fixed there)."""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def scratch():
    # The scratch root comes from the environment so no machine path is ever committed.
    s = os.environ.get("R9_SCRATCH")
    if not s:
        raise SystemExit("set R9_SCRATCH to an empty scratch folder")
    return s


CRYPTO = ("BTC", "ETH", "SOL")
ETFS = ("SPY", "QQQ")
ASSETS = CRYPTO + ETFS
SYMBOL = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT"}
FIRST_MONTH = {"BTC": "2017-08", "ETH": "2017-08", "SOL": "2020-08"}

FINE = {"BTC": 1000.0, "ETH": 100.0, "SOL": 10.0, "SPY": 10.0, "QQQ": 10.0}
COARSE = {"BTC": 10000.0, "ETH": 1000.0, "SOL": 100.0, "SPY": 100.0, "QQQ": 100.0}
OFFSETS = (0.163, 0.337, 0.409, 0.591, 0.663, 0.837)
KAPPAS = (0.25, 0.5, 1.0)
CRYPTO_H = {"15m": 3, "1h": 12, "4h": 48}  # 5-minute bars
BARS_PER_DAY = {"BTC": 288, "ETH": 288, "SOL": 288, "SPY": 1, "QQQ": 1}
RACE_DAYS = {"crypto": 3, "etf": 10}  # race and holding limits: calendar days (crypto) / trading days (ETFs)
COST = {"BTC": 0.0015, "ETH": 0.0015, "SOL": 0.0015, "SPY": 0.0002, "QQQ": 0.0002}  # per side
COST_LOW = {"BTC": 0.00095, "ETH": 0.00095, "SOL": 0.00095, "SPY": 0.0002, "QQQ": 0.0002}

SPLIT = np.datetime64("2024-01-01T00:00")
EVENTS_FROM = np.datetime64("2018-01-01T00:00")  # crypto; plus 30 days of sigma for every asset
N_RANDOM_LEVELS = 200
N_RANDOM_ENTRIES = 1000
N_BOOT = 10000
BLOCK_DAYS = 20
SEED_LEVELS, SEED_ENTRIES, SEED_BOOT = 20261201, 20261202, 20261203
MIN_EVENTS = 30
ALPHA = 0.01


def is_crypto(a):
    return a in CRYPTO


def random_offsets(n=N_RANDOM_LEVELS, seed=SEED_LEVELS):
    # Uniform on [0.1, 0.9], at least 0.06 from the quarter, half and three-quarter points.
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        f = rng.uniform(0.1, 0.9)
        if min(abs(f - 0.25), abs(f - 0.5), abs(f - 0.75)) >= 0.06:
            out.append(round(float(f), 6))
    return tuple(out)


def random_ath_mults(n=N_RANDOM_LEVELS, seed=SEED_LEVELS + 7):
    rng = np.random.default_rng(seed)
    return tuple(round(float(m), 6) for m in rng.uniform(0.5, 6.5, n))
