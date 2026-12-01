"""Ken French's SIC -> Fama-French 12 industry definitions (Siccodes12.zip) into scratch french/."""
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def main():
    d = common.S + 'french/'
    os.makedirs(d, exist_ok=True)
    url = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip'
    code = common.get(url, d + 'Siccodes12.zip')
    print('http', code)
    with zipfile.ZipFile(d + 'Siccodes12.zip') as z:
        for n in z.namelist():
            if n.lower().endswith('.txt'):
                with z.open(n) as fi, open(d + 'Siccodes12.txt', 'wb') as fo:
                    fo.write(fi.read())
    print(open(d + 'Siccodes12.txt').read()[:300])


if __name__ == '__main__':
    main()
