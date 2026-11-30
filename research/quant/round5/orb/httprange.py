"""A read-only, seekable file over HTTP range requests (for pyarrow.parquet), with a gentle pace."""
import io
import time

import httpx

UA = {"User-Agent": "research-script/1.0"}


class HTTPRangeFile(io.RawIOBase):
    def __init__(self, url, gap_s=0.25, block=1 << 17):
        self.url = url
        self.c = httpx.Client(headers=UA, follow_redirects=True, timeout=60)
        r = self._req("HEAD", None)
        self.size = int(r.headers["content-length"])
        self.pos = 0
        self.gap_s = gap_s
        self.block = block
        self.cache = {}
        self.bytes_fetched = 0
        self.requests = 0
        self._last = 0.0

    def _req(self, method, rng):
        for i in range(6):
            try:
                h = {} if rng is None else {"Range": f"bytes={rng[0]}-{rng[1]}"}
                r = self.c.request(method, self.url, headers=h)
                if r.status_code in (200, 206):
                    return r
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(5 * (i + 1))
                    continue
                r.raise_for_status()
            except httpx.TransportError:
                time.sleep(5 * (i + 1))
        raise RuntimeError(f"failed {method} {self.url} {rng}")

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        if whence == 0:
            self.pos = off
        elif whence == 1:
            self.pos += off
        else:
            self.pos = self.size + off
        return self.pos

    def _fetch(self, a, b):
        d = time.time() - self._last
        if d < self.gap_s:
            time.sleep(self.gap_s - d)
        self._last = time.time()
        r = self._req("GET", (a, b))
        self.bytes_fetched += len(r.content)
        self.requests += 1
        return r.content

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        a, b = self.pos, self.pos + n - 1
        if n >= self.block:
            data = self._fetch(a, b)
        else:
            # small reads (footers, page headers) go through 1 MB aligned blocks
            out = []
            p = a
            while p <= b:
                k = p // self.block
                if k not in self.cache:
                    lo = k * self.block
                    hi = min(self.size - 1, lo + self.block - 1)
                    self.cache[k] = self._fetch(lo, hi)
                    if len(self.cache) > 8:
                        self.cache.pop(next(iter(self.cache)))
                blk = self.cache[k]
                off = p - k * self.block
                take = min(len(blk) - off, b - p + 1)
                out.append(blk[off:off + take])
                p += take
            data = b"".join(out)
        self.pos += len(data)
        return data

    def readinto(self, buf):
        data = self.read(len(buf))
        buf[:len(data)] = data
        return len(data)
