"""Probe (before the plan): find the SEC CIKs of US crypto trusts by name. Prints names, tickers, CIKs only."""
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net import get  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
QUERIES = ["ETHE", "ETCG", "BCHG", "GDLC", "ZCSL", "GXLM", "MANA", "GLNK", "BAT", "BITW", "OBTC",
           "Grayscale Zcash", "Grayscale Stellar", "Grayscale Decentraland", "Grayscale Basic Attention",
           "Grayscale Chainlink", "Grayscale Ethereum", "Grayscale Ethereum Classic", "Grayscale Bitcoin Cash",
           "Grayscale Digital Large Cap", "Grayscale Avalanche", "Grayscale Aave", "Grayscale Polkadot",
           "Grayscale Cardano", "Grayscale Bittensor", "Grayscale Hedera", "Grayscale Lido", "Grayscale Optimism",
           "Grayscale Smart Contract", "Grayscale Decentralized", "Grayscale Sui", "Grayscale MakerDAO",
           "Grayscale Solana", "Grayscale Litecoin", "Grayscale Horizen", "Grayscale Filecoin", "Grayscale Livepeer",
           "Grayscale Near", "Grayscale Stacks", "Grayscale XRP", "Grayscale Bitcoin", "Grayscale Trust",
           "Osprey Bitcoin", "Bitwise 10", "Valkyrie Bitcoin", "Grayscale Ethereum Mini", "Grayscale Bitcoin Mini",
           "Grayscale Uniswap", "Grayscale Render", "Grayscale Tron", "Grayscale Cosmos", "Grayscale Polygon"]
seen = {}
for q in QUERIES:
    st, body = get("https://efts.sec.gov/LATEST/search-index?keysTyped=" + urllib.parse.quote(q), min_gap=0.7)
    if st != 200:
        print("fail", q, st)
        continue
    for h in json.loads(body)["hits"]["hits"]:
        seen[h["_id"]] = (h["_source"]["entity"], h["_source"].get("tickers"))
json.dump(seen, open(os.path.join(OUT, "entities.json"), "w"), indent=1)
for k, v in sorted(seen.items(), key=lambda x: x[1][0]):
    if any(w in v[0] for w in ("Grayscale", "Bitwise", "Osprey Bitcoin", "Osprey Solana", "Valkyrie")):
        print(k, v)
