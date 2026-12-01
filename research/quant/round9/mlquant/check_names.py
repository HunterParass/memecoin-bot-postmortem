"""Scan this folder's files for any banned word (stored only as hashes): every run of letters and digits, and every
substring of it, is hashed and compared. Prints the file and a code, never the word. Usage: python -I check_names.py"""
import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
from common import BANNED, HERE


def main():
    bad = 0
    for root, _, files in os.walk(HERE):
        for fn in files:
            if fn.endswith((".pyc",)) or fn == "banned_hashes.txt":
                continue
            p = os.path.join(root, fn)
            txt = open(p, encoding="utf-8", errors="ignore").read().lower()
            for w in set(re.findall(r"[a-z0-9]+", txt)):
                for i in range(len(w)):
                    for j in range(i + 3, min(len(w), i + 12) + 1):
                        h = hashlib.sha256(w[i:j].encode()).hexdigest()
                        if h in BANNED:
                            bad += 1
                            print(f"{os.path.relpath(p, HERE)}: a banned word (code {h[:6]})")
    print("clean" if bad == 0 else f"{bad} hits")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
