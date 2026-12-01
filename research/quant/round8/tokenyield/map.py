"""Step 2 (no prices): DefiLlama fee/revenue entities -> CoinGecko ids -> Binance USDT pairs.

An entity is what pays one token: a parent protocol (all its products), a stand-alone protocol, or a chain.
  python -I map.py entities   # writes entities.json (every entity with fee data and a CoinGecko id)
  python -I map.py tokens     # after the emissions/summaries/months downloads: tokens.json and map_counts.txt
"""
import json
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, __import__("os").path.dirname(__file__))
from common import HERE, SCRATCH  # noqa: E402


def load(p):
    return json.loads((SCRATCH / p).read_text())


def cmd_entities():
    cfg = load("llama_config/config.json")
    prot = {str(p["id"]): p for p in cfg["protocols"]}
    parents = {p["id"]: p for p in cfg["parentProtocols"]}
    chains = cfg["chainCoingeckoIds"]
    fees = load("llama_overview/dailyFees.json")["protocols"]
    hold = load("llama_overview/dailyHoldersRevenue.json")["protocols"]
    hold_ids = {str(p["defillamaId"]): p for p in hold}
    ents = {}
    why = Counter()
    for p in fees + [h for h in hold if str(h["defillamaId"]) not in {str(f["defillamaId"]) for f in fees}]:
        did = str(p["defillamaId"])
        if p.get("protocolType") == "chain":
            c = chains.get(p["name"]) or chains.get(p.get("displayName") or "") or {}
            gid = c.get("geckoId")
            if not gid:
                why["chain without gecko id"] += 1
                continue
            key = ("chain", p["slug"])
        else:
            par = p.get("parentProtocol")
            gid = None
            if par and parents.get(par, {}).get("gecko_id"):
                gid = parents[par]["gecko_id"]
                key = ("parent", par.split("#", 1)[1])
            elif prot.get(did, {}).get("gecko_id"):
                gid = prot[did]["gecko_id"]
                key = ("protocol", p["slug"])
            else:
                why["protocol without gecko id (itself or parent)"] += 1
                continue
        e = ents.setdefault(key, {"kind": key[0], "slug": key[1], "gecko_id": gid, "members": [],
                                  "categories": set(), "has_holders_entry": False})
        if e["gecko_id"] != gid:
            why["entity with two gecko ids (first kept)"] += 1
        e["members"].append(p["name"])
        e["categories"].add(p.get("category") or "")
        if did in hold_ids and (hold_ids[did].get("totalAllTime") or 0) > 0:
            e["has_holders_entry"] = True
    out = []
    for e in ents.values():
        e["categories"] = sorted(e["categories"])
        out.append(e)
    out.sort(key=lambda e: (e["kind"], e["slug"]))
    (HERE / "entities.json").write_text(json.dumps(out, indent=0))
    print("fee entries:", len(fees), " entities with a gecko id:", len(out), dict(why))
    print("by kind:", Counter(e["kind"] for e in out))
    print("with a holders-revenue entry > 0:", sum(e["has_holders_entry"] for e in out))
    print("distinct gecko ids:", len({e["gecko_id"] for e in out}))


def binance_bases():
    ei = load("binance_meta/exchangeinfo.json")
    s3 = load("binance_meta/s3_spot_symbols.json")
    pairs = {}
    for x in ei["symbols"]:
        if x["quoteAsset"] == "USDT":
            pairs[x["symbol"]] = {"base": x["baseAsset"], "status": x["status"], "in_api": True}
    for s in s3:
        if s.endswith("USDT") and s not in pairs:
            pairs[s] = {"base": s[:-4], "status": None, "in_api": False}
    by_base = defaultdict(list)
    for s, x in pairs.items():
        by_base[x["base"]].append(s)
    return pairs, by_base


def cmd_symbols():
    """The USDT pairs whose monthly file names are listed (dates only): every candidate by CoinGecko symbol."""
    ents = json.loads((HERE / "entities.json").read_text())
    cg = {c["id"]: c for c in load("coingecko_list/coins_list_platforms.json")}
    pairs, by_base = binance_bases()
    want, mapped = set(), []
    for e in ents:
        c = cg.get(e["gecko_id"])
        if c and by_base.get(c["symbol"].upper()):
            want.update(by_base[c["symbol"].upper()])
            mapped.append(e)
    want = sorted(s for s in want if re.fullmatch(r"[A-Z0-9]{1,20}USDT", s))
    (HERE / "symbols_to_list.json").write_text(json.dumps(want))
    (HERE / "entities_mapped.json").write_text(json.dumps(mapped, indent=0))
    print("candidate USDT pairs:", len(want), " entities with a candidate pair:", len(mapped),
          " gecko ids:", len({e["gecko_id"] for e in mapped}))


if __name__ == "__main__":
    {"entities": cmd_entities, "symbols": cmd_symbols}[sys.argv[1]]()
