"""Data checks before any rule is computed (PLAN.md section 2): coverage and survivorship, the D0 repair and the
identity check, Yahoo's names against Wikipedia's, missing opens, very large daily moves, the press-release sample,
and the second price source. Writes checks.json. Reads volumes and data quality only; no rule return is computed.
(The second-source comparison and the large-move list read prices, but no event return.)

Usage: python -I checks.py   (after build_panel: python -I -c "import common; common.build_panel()")
"""
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

STOP = {"inc", "corp", "corporation", "company", "co", "the", "group", "holdings", "holding", "plc", "ltd", "limited",
        "class", "a", "b", "c", "com", "incorporated", "international", "and", "of", "sa", "nv", "llc", "lp", "trust",
        "new", "de", "s", "technologies", "industries", "systems", "enterprises"}


def tokens(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 1}


def name_match(a, b):
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return None
    return bool(ta & tb) or any(x.startswith(y) or y.startswith(x) for x in ta for y in tb if min(len(x), len(y)) >= 4)


def located():
    ev = pd.read_csv(os.path.join(HERE, "events.csv"))
    P = C.Panel()
    L = C.locate(P, ev)
    log = pd.read_csv(os.path.join(HERE, "fetch_log.csv")).drop_duplicates("ticker", keep="last")
    L = L.merge(log[["ticker", "name"]].rename(columns={"ticker": "yahoo", "name": "yahoo_name"}), on="yahoo",
                how="left")
    L["name_match"] = [name_match(a, b) if isinstance(a, str) and a else None
                       for a, b in zip(L["name"], L["yahoo_name"].fillna(""))]
    return P, L


def main():
    P, L = located()
    out = {}
    L["era"] = L["year"].map(C.era_of)
    # coverage (survivorship): events with any Yahoo data, by type and era
    cov = L.assign(has=L["status"] != "no_yahoo_data").groupby(["type", "era"])["has"].agg(["size", "sum"])
    out["coverage_by_type_era"] = {f"{t}|{e}": {"events": int(r["size"]), "with_yahoo": int(r["sum"])}
                                   for (t, e), r in cov.iterrows()}
    out["status_by_type_source"] = {f"{t}|{s}|{st}": int(n) for (t, s, st), n in
                                    L.groupby(["type", "source", "status"]).size().items()}
    ok = L[L["status"] == "ok"]
    out["d0_offset_from_last_day_before_E"] = {str(int(k)): int(v) for k, v in
                                               ok["d0_off"].value_counts().sort_index().items()}
    out["relvol_quantiles_ok"] = {str(q): float(ok["relvol"].quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}
    fv = L[L["status"] == "failed_volume_check"]
    out["failed_volume_check"] = {"n": int(len(fv)),
                                  "by_source": {k: int(v) for k, v in fv["source"].value_counts().items()},
                                  "name_match_true": int((fv["name_match"] == True).sum()),  # noqa: E712
                                  "examples": fv[["event_id", "name", "yahoo", "yahoo_name", "relvol"]]
                                  .head(25).astype(str).values.tolist()}
    wk = ok[ok["name"].fillna("") != ""]
    out["name_check_ok_events"] = {"with_wiki_name": int(len(wk)), "match": int((wk["name_match"] == True).sum()),  # noqa: E712
                                   "no_match_examples": wk.loc[wk["name_match"] == False,  # noqa: E712
                                                               ["event_id", "name", "yahoo", "yahoo_name"]]
                                   .astype(str).values.tolist()[:40]}
    # announcement dates
    adds = L[L["type"] == "add"]
    out["adds_announcement"] = {f"{e}|{s}": int(n) for (e, s), n in adds.groupby(["era", "A_src"]).size().items()}
    lag = adds[adds["t1"] >= 0]
    out["adds_t1_to_d0_days"] = {str(int(k)): int(v) for k, v in
                                 (lag.loc[lag["status"] == "ok", "d0"] - lag.loc[lag["status"] == "ok", "t1"])
                                 .value_counts().sort_index().items()}
    # missing opens on T1 (additions with A, identity ok)
    mo = []
    for _, e in lag[lag["status"] == "ok"].iterrows():
        if e["t1"] < P.n and not np.isfinite(P.aopen[e["t1"], e["j"]]):
            mo.append(e["event_id"])
    out["missing_open_on_t1"] = mo
    # very large daily moves (above 50%) inside any event window [D0-70, D0+60] of an ok event
    big = []
    for _, e in ok.iterrows():
        a = P.aclose[max(e["d0"] - 70, 1):min(e["d0"] + 61, P.n), e["j"]]
        r = a[1:] / a[:-1] - 1.0
        if np.nanmax(np.abs(r)) > 0.5 if np.isfinite(r).any() else False:
            big.append(e["event_id"])
    out["windows_with_a_daily_move_above_50pct"] = big
    # press-release sample
    pc_path = os.path.join(HERE, "press_check.csv")
    if os.path.exists(pc_path):
        pc = pd.read_csv(pc_path)
        eff = pc[pc["timing_date"].notna()]
        rows = []
        for _, r in eff.iterrows():
            m = L[(L["type"] == "add") & (L["prn_title"].fillna("") == str(r["title"])[:90])]
            td = pd.Timestamp(r["timing_date"])
            d0_rel = P.idx_on_or_after(td) - 1 if r["kind"] == "effective_before_open" else P.idx_on_or_before(td)
            for _, e in m.iterrows():
                rows.append({"event_id": e["event_id"], "release": r["date"], "A": e["A"], "A_wiki": e["A_wiki"],
                             "kind": r["kind"], "timing_date": r["timing_date"], "E_table": e["E"],
                             "status": e["status"], "d0_release": str(P.days[d0_rel].date()),
                             "d0_ours": str(P.days[e["d0"]].date()) if e["d0"] >= 0 else "",
                             "d0_agrees": bool(e["d0"] == d0_rel) if e["d0"] >= 0 else None})
        rr = pd.DataFrame(rows)
        out["press_sample"] = {
            "sampled": int(len(pc)), "timing_read": int(len(eff)), "matched_events": int(len(rr)),
            "A_wiki_equals_release": int((rr["A_wiki"] == rr["release"]).sum()) if len(rr) else 0,
            "d0_agrees": int((rr["d0_agrees"] == True).sum()) if len(rr) else 0,  # noqa: E712
            "d0_checked": int(rr["d0_agrees"].notna().sum()) if len(rr) else 0,
            "rows": rr.astype(str).values.tolist() if len(rr) else [],
        }
    # release times of the PR Newswire-matched additions, by year
    adds_t = L[(L["type"] == "add") & L["A_time"].notna() & (L["A_time"].astype(str) != "")]
    hh = adds_t["A_time"].astype(str).str.split(":").str[0].astype(int)
    out["prn_release_time_by_year"] = {
        str(y): {"before_9:30": int(((g < 9)).sum()), "9:30-16:00": int(((g >= 9) & (g < 16)).sum()),
                 "after_16:00": int((g >= 16).sum())} for y, g in hh.groupby(adds_t["year"])}
    out["T1_rule_counts"] = {str(k): int(v) for k, v in L.loc[L["type"] == "add", "T1_rule"].fillna("none")
                             .value_counts().items()}
    # second source
    ss = os.path.join(C.RAW, "second")
    if os.path.isdir(ss):
        res = {}
        for f in sorted(os.listdir(ss)):
            t = f.split(".")[0].upper()
            try:
                d = json.load(open(os.path.join(ss, f)))
                rows = d["data"]["data"] if isinstance(d.get("data"), dict) else d["data"]
                s = pd.Series({pd.Timestamp(x["t"]): float(x["c"]) for x in rows}).sort_index()
            except Exception as ex:  # noqa: BLE001
                res[t] = f"unreadable: {type(ex).__name__}"
                continue
            if t not in P.col:
                continue
            j = P.col[t]
            raw_close = pd.Series(P.dvol[:, j] / P.vol[:, j], index=P.days)
            both = pd.concat([s, raw_close], axis=1, join="inner").dropna()
            both = both[both.index <= C.END]
            if len(both) < 50:
                res[t] = f"overlap {len(both)} days"
                continue
            rr = both.pct_change().dropna()
            diff = (both.iloc[:, 0] / both.iloc[:, 1] - 1).abs()
            res[t] = {"days": int(len(both)), "close_diff_over_0.5pct_share": float((diff > 0.005).mean()),
                      "daily_return_corr": float(rr.iloc[:, 0].corr(rr.iloc[:, 1]))}
        out["second_source"] = res
    with open(os.path.join(HERE, "checks.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    L.drop(columns=["reason"]).to_csv(os.path.join(HERE, "events_located.csv"), index=False)
    print(json.dumps({k: v for k, v in out.items() if k in ("coverage_by_type_era", "d0_offset_from_last_day_before_E",
                                                            "relvol_quantiles_ok", "press_sample")}, indent=1,
                     default=str))
    print("failed volume:", out["failed_volume_check"]["n"], out["failed_volume_check"]["by_source"])
    print("name check:", {k: v for k, v in out["name_check_ok_events"].items() if k != "no_match_examples"})
    print("missing opens:", len(mo), "big moves:", len(big))


if __name__ == "__main__":
    main()
