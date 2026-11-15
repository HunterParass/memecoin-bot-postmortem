"""Group definitions for the coins today's rule never buys (all from coins() columns known at seen time,
except 'night' and 'stalled' which are descriptive labels only)."""
import numpy as np
import qlab

G = qlab.G

def label(df):
    d = df.copy()
    seen = d["seen_ts"].notna()
    d["g_nonstd"] = ~d["standard"]
    d["g_hifee"] = d["cfee60"] > 100
    d["g_badlook"] = seen & ((d["seen_px"] > 0.97 * G) | (d["seen_px"] < 0.85 * d["seen_high"]))
    d["g_instant"] = ~seen
    d["g_night"] = d["bought"] & ~d["eligible"] if "bought" in d else False
    d["g_stalled"] = seen & d["t85"].isna()
    d["g_clean"] = seen & d["standard"] & ~d["g_hifee"] & ~d["g_badlook"]
    return d
