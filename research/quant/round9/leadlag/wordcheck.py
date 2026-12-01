"""Check that no file of this study contains a blocked word (names of AI models and labs, stored only as hashes in
blocklist.sha256). Usage: python -I wordcheck.py <files...>   (prints hits; exit code 1 if any)."""
import hashlib
import re
import sys
from pathlib import Path

BL = set((Path(__file__).resolve().parent / "blocklist.sha256").read_text().split())


def main(files):
    bad = 0
    for f in files:
        t = Path(f).read_text(errors="ignore").lower()
        for w in set(re.findall(r"[a-z0-9]+", t)):
            for i in range(len(w)):
                for j in range(i + 2, min(len(w), i + 12) + 1):
                    if hashlib.sha256(w[i:j].encode()).hexdigest() in BL:
                        print(f, "has a blocked word inside a token of length", len(w))
                        bad += 1
    print("hits", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
