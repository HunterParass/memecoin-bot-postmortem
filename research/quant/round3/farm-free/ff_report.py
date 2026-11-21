"""farm-free: the tables for RESULTS.md from the scored runs (cache/score_<tag>_null.json, meta_<tag>.json).

The bar (FILTER_ROUND2.md, amended), per seed, on ret and ret_look: lift >= +2, its 90% interval above zero, the
shuffle null's p under 0.05 / the variants, positive in 6+ of 8 folds, 50%+ of buys kept.

python ff_report.py"""

from __future__ import annotations

import json

import ff_common as C
import ff_score as S
import numpy as np

TAGS = ("1", "2", "3")
VARIANTS_MINE = 13            # 6 farmer rules alone, (e) alone, 6 ORs (each at live density on 3 seeds and at full)
VARIANTS_ALL = VARIANTS_MINE + 101   # with r2-nevergrad's 101 behind (e)


def load(tag):
    p = C.CACHE / f"score_{tag}_null.json"
    if not p.exists():
        p = C.CACHE / f"score_{tag}.json"
    return json.loads(p.read_text())


def clears(s, s2, line):
    ok = []
    for x in (s, s2):
        ok.append(x["lift"] >= 2 and x["lo90"] > 0 and x["folds_pos"] >= 6 and x["kept"] >= 0.5
                  and x.get("p", 1.0) < line)
    return all(ok)


def fmt_p(x):
    return f"{x['p']:.4f} ({x['hits']} of {x['shuffles']})" if "p" in x else "-"


def main():
    js = {t: load(t) for t in TAGS + ("full",)}
    meta = {t: json.loads((C.CACHE / f"meta_{t}.json").read_text()) for t in TAGS + ("full",)}
    line = 0.05 / VARIANTS_ALL
    print(f"p line: 0.05/{VARIANTS_MINE} = {0.05 / VARIANTS_MINE:.4f} (this lane), 0.05/{VARIANTS_ALL} = {line:.5f} "
          "(with (e)'s 101)\n")
    print("## registries (live density, seeds 1/2/3)")
    for k in ("own_graduates", "fa_facts", "fap_facts", "fc_facts", "fb_rows", "e_rows", "looks_a_day",
              "fa_recall_wallets", "fa_recall_sol", "fc_precision", "fc_recall_wallets", "fb_precision",
              "fb_recall_wallets"):
        v = [meta[t][k] for t in TAGS]
        print(f"  {k}: {' / '.join(f'{x:.3g}' for x in v)}; full {meta['full'][k]:.3g}")
    print("\n## rules: lift ret (90%), ret_look, look universe; folds; kept; kept mean; null p (ret / ret_look)")
    names = ["e"] + [f"farm:{f}" for f in S.FARM] + [f"e|{f}" for f in S.FARM]
    for n in names:
        print(f"\n{n}")
        for t in TAGS + ("full",):
            a, b, u = js[t][f"{n}|ret"], js[t][f"{n}|ret_look"], js[t][f"{n}|ret_lk"]
            print(f"  {t:4s} ret {a['lift']:+.2f} ({a['lo90']:+.2f} to {a['hi90']:+.2f}) folds {a['folds_pos']}/8 | "
                  f"look {b['lift']:+.2f} ({b['lo90']:+.2f} to {b['hi90']:+.2f}) folds {b['folds_pos']}/8 | "
                  f"uni {u['lift']:+.2f} ({u['lo90']:+.2f} to {u['hi90']:+.2f}) {u['folds_pos']}/8 | kept "
                  f"{a['kept']:.1%} | kept mean {a['kept_mean']:+.2f} / {b['kept_mean']:+.2f} | p {fmt_p(a)} / "
                  f"{fmt_p(b)} / uni {fmt_p(u)} | ng skipped/kept {a.get('never_grad_skipped', np.nan):.1%}/"
                  f"{a.get('never_grad_kept', np.nan):.1%} | clears {clears(a, b, line)}")
            print(f"       folds ret [{' '.join(f'{v:+.1f}' for v in a['folds'])}]  w/o top1% {a['lift_wo_top1']:+.2f}")
        if n.startswith("e|") or n == "e":
            la = [js[t][f"{n}|ret"]["lift"] for t in TAGS]
            lb = [js[t][f"{n}|ret_look"]["lift"] for t in TAGS]
            print(f"  mean of seeds: ret {np.mean(la):+.2f}, ret_look {np.mean(lb):+.2f}")
    print("\n## the farmer half's added lift over (e): incr (90%), excess over a random within-day extra skip, p")
    for f in S.FARM:
        for col in ("ret", "ret_look", "ret_lk"):
            xs = [js[t][f"incr:{f}|{col}"] for t in TAGS]
            print(f"  {f:7s} {col:8s} " + " | ".join(
                f"{x['incr']:+.2f} ({x['lo90']:+.2f} to {x['hi90']:+.2f}) ex {x['excess']:+.2f} p {x['p']:.3f}"
                for x in xs) + f" || mean {np.mean([x['incr'] for x in xs]):+.2f}, excess "
                f"{np.mean([x['excess'] for x in xs]):+.2f}; full {js['full'][f'incr:{f}|{col}']['incr']:+.2f} "
                f"p {js['full'][f'incr:{f}|{col}']['p']:.3f}")


if __name__ == "__main__":
    main()
