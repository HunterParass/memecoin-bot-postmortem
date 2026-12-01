"""Print the BDCs found so far that show a listing sign and filed since Jul 2021 (SEC metadata only).

Usage: python -I peek_list.py <scratch-root> [all]
"""
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import fetch_sec  # noqa: E402


def main(root, show_all=False):
    rows = fetch_sec.bdc_rows(root)
    keep = [r for r in rows if fetch_sec.listed_sign(r) and r["last_periodic"] >= "2021-07-01"]
    print("BDCs:", len(rows), "listed sign + recent:", len(keep))
    for r in sorted(keep if not show_all else rows, key=lambda x: x["name"]):
        print(f'{r["cik"]} {r["name"][:38]:38s} t=[{r["tickers"][:22]}] ex=[{r["exchanges"][:12]}] '
              f'{r["first_periodic"]}..{r["last_periodic"]} L=[{r["listing_forms"]}] c={r["n54c"]} fy={r["fy_end"]}')


if __name__ == "__main__":
    main(sys.argv[1], len(sys.argv) > 2)
