"""Build round8/cef's daily panel from this study's fresh downloads with round8/cef's prepare.py, unchanged.

Usage: python -I -B panel.py <scratch-root>
prepare.py reads universe.csv from, and writes checks.json to, its own folder; here both go through a scratch work
folder (a copy of ../cef/universe.csv), so nothing is written into round8/cef. The checks are copied to
panel_checks.json here and compared with round8/cef's checks.json. Writes <root>/panel/panel.npz.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
CEF = os.path.join(os.path.dirname(HERE), "cef")
sys.path.insert(0, CEF)
import prepare  # noqa: E402


def main(root):
    work = os.path.join(root, "work")
    os.makedirs(work, exist_ok=True)
    shutil.copy(os.path.join(CEF, "universe.csv"), os.path.join(work, "universe.csv"))
    prepare.HERE = work
    prepare.main(root)
    shutil.copy(os.path.join(work, "checks.json"), os.path.join(HERE, "panel_checks.json"))
    mine = json.load(open(os.path.join(HERE, "panel_checks.json")))
    theirs = json.load(open(os.path.join(CEF, "checks.json")))
    diff = sorted(k for k in set(mine) | set(theirs) if mine.get(k) != theirs.get(k))
    print("checks that differ from round8/cef's:", diff or "none")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
