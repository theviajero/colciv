"""A tiny ESRI shapefile reader (standard library only): polygons and polylines plus their DBF attributes.

Enough for administrative boundaries and protected areas: shape types 3/5 (PolyLine/Polygon), 13/15 (Z) and
23/25 (M) are read as plain x/y rings; points (1, 11, 21) as a single-point ring. Attributes come from the DBF
(dBASE III), decoded with the encoding in the .cpg file when present, else UTF-8 with a Latin-1 fallback.
"""

from __future__ import annotations

import struct
import zipfile
from pathlib import Path
from typing import IO, Iterator


def _read_dbf(f: IO[bytes], encoding: str) -> Iterator[dict]:
    head = f.read(32)
    n, hlen, rlen = struct.unpack("<IHH", head[4:12])
    desc = f.read(hlen - 32)  # field descriptors (32 bytes each), then 0x0D (+ optional padding)
    fields = []
    for k in range(0, len(desc) - 31, 32):
        d = desc[k:k + 32]
        if d[0] == 0x0D:
            break
        name = d[:11].split(b"\0")[0].decode("ascii", "replace")
        fields.append((name, chr(d[11]), d[16]))
    for _ in range(n):
        rec = f.read(rlen)
        if not rec or rec[0] == 0x1A:
            break
        pos, out = 1, {}
        for name, typ, size in fields:
            raw = rec[pos:pos + size]
            pos += size
            try:
                txt = raw.decode(encoding).strip()
            except UnicodeDecodeError:
                txt = raw.decode("latin-1").strip()
            if typ in "NF":
                try:
                    out[name] = float(txt) if txt else None
                except ValueError:
                    out[name] = None
            else:
                out[name] = txt
        yield out


def _read_shp(f: IO[bytes]) -> Iterator[list[list[tuple[float, float]]]]:
    f.read(100)
    while True:
        rh = f.read(8)
        if len(rh) < 8:
            return
        _, clen = struct.unpack(">ii", rh)
        content = f.read(clen * 2)
        typ = struct.unpack("<i", content[:4])[0]
        if typ == 0:
            yield []
        elif typ in (1, 11, 21):
            x, y = struct.unpack("<dd", content[4:20])
            yield [[(x, y)]]
        elif typ in (3, 5, 13, 15, 23, 25):
            nparts, npts = struct.unpack("<ii", content[36:44])
            parts = list(struct.unpack(f"<{nparts}i", content[44:44 + 4 * nparts]))
            base = 44 + 4 * nparts
            pts = struct.unpack(f"<{2 * npts}d", content[base:base + 16 * npts])
            rings = []
            for k, start in enumerate(parts):
                end = parts[k + 1] if k + 1 < nparts else npts
                rings.append([(pts[2 * j], pts[2 * j + 1]) for j in range(start, end)])
            yield rings
        else:
            raise ValueError(f"unsupported shape type {typ}")


def read_shapefile(base: Path | str, zf: zipfile.ZipFile | None = None) -> Iterator[tuple[dict, list]]:
    """Yield (attributes, rings) per record. `base` is the path without extension (inside `zf` if given)."""
    base = str(base)

    def opener(ext):
        if zf is not None:
            return zf.open(base + ext)
        return open(base + ext, "rb")

    encoding = "utf-8"
    try:
        with opener(".cpg") as c:
            enc = c.read().decode("ascii", "ignore").strip().lower()
            encoding = {"utf-8": "utf-8", "utf8": "utf-8", "1252": "cp1252", "iso-8859-1": "latin-1"}.get(enc, enc or "utf-8")
    except (KeyError, FileNotFoundError):
        pass
    with opener(".shp") as shp, opener(".dbf") as dbf:
        yield from zip(_read_dbf(dbf, encoding), _read_shp(shp))


def simplify_ring(ring: list[tuple[float, float]], tol_deg: float) -> list[tuple[float, float]]:
    """Drop vertices closer than `tol_deg` (degrees) to the last kept one; keeps the ring closed."""
    if len(ring) <= 4:
        return ring
    out = [ring[0]]
    for p in ring[1:-1]:
        q = out[-1]
        if abs(p[0] - q[0]) >= tol_deg or abs(p[1] - q[1]) >= tol_deg:
            out.append(p)
    out.append(ring[-1])
    return out if len(out) >= 4 else ring
