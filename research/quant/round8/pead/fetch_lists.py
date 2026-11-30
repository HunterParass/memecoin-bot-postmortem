"""Step 0: the public lists (index membership, current members, industry codes) into the scratch folder.

(On Nov 30, 2026 these were fetched with the same URLs by hand with curl; this script repeats it for a rerun.)
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import net  # noqa: E402

S = '/tmp/claude-0/-home-user-ClaudeBot/f62d2d9a-0cec-5214-adbc-86d9abf319f5/scratchpad/r8pead/'
FILES = {
    'fja/hist.csv': 'https://raw.githubusercontent.com/fja05680/sp500/master/'
                    'S%26P%20500%20Historical%20Components%20%26%20Changes%20(Updated).csv',
    'wiki/sp500_raw.wiki': 'https://en.wikipedia.org/w/index.php?title=List_of_S%26P_500_companies&action=raw',
    'wiki/hist_raw.wiki': 'https://en.wikipedia.org/w/index.php?title=Historical_components_of_the_S%26P_500&action=raw',
    'french/Siccodes12.zip': 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip',
}


def main():
    for rel, url in FILES.items():
        os.makedirs(os.path.dirname(S + rel), exist_ok=True)
        print(rel, net.get(url, S + rel))
    subprocess.run(['unzip', '-o', '-q', S + 'french/Siccodes12.zip', '-d', S + 'french'], check=True)


if __name__ == '__main__':
    main()
