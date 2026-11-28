"""The Colombian pipeline pieces: shapefile/DBF reader, PNG decoder, WorldCover palette, DIVIPOLA codes, relief and
land-cover rules, number parsing. Standard library only, no network."""

import io
import struct
import unittest
import zlib
from collections import Counter

from pipeline.build import world
from pipeline.core.png import decode_png
from pipeline.core.shapefile import _read_dbf, _read_shp, simplify_ring
from pipeline.sources import landcover
from pipeline.sources.dane import dpto, mpio
from pipeline.sources.energy_mining import n as parse_num


def dbf_bytes(fields, rows):
    """A minimal dBASE III file: fields = [(name, type, size)], rows = [[str, ...]]."""
    rlen = 1 + sum(size for _, _, size in fields)
    hlen = 32 + 32 * len(fields) + 1
    head = struct.pack("<BBBBIHH20x", 3, 26, 1, 1, len(rows), hlen, rlen)
    desc = b"".join(name.encode().ljust(11, b"\0") + typ.encode() + b"\0" * 4 + bytes([size, 0]) + b"\0" * 14
                    for name, typ, size in fields)
    body = b"".join(b" " + b"".join(v.encode("utf-8").ljust(size) for v, (_, _, size) in zip(row, fields)) for row in rows)
    return head + desc + b"\r" + body + b"\x1a"


def png_bytes(rows, filt):
    """An 8-bit RGB PNG whose scanlines all use filter type `filt` (0 none, 1 sub, 2 up)."""
    w, h = len(rows[0]), len(rows)
    raw = b""
    prev = bytes(3 * w)
    for r in rows:
        line = bytes(v for px in r for v in px)
        if filt == 1:
            enc = bytes((line[i] - (line[i - 3] if i >= 3 else 0)) & 255 for i in range(len(line)))
        elif filt == 2:
            enc = bytes((line[i] - prev[i]) & 255 for i in range(len(line)))
        else:
            enc = line
        raw += bytes([filt]) + enc
        prev = line

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class ShapefileTest(unittest.TestCase):
    def test_dbf_fields_line_up_with_values(self):
        # Regression: reading the header terminator as a whole 32-byte descriptor shifted every value by a field.
        data = dbf_bytes([("ADM1_ES", "C", 20), ("ADM1_PCODE", "C", 6), ("AREA", "N", 8)],
                         [["Antioquia", "CO05", "63612.0"], ["Bogotá", "CO11", "1605.0"]])
        recs = list(_read_dbf(io.BytesIO(data), "utf-8"))
        self.assertEqual(recs[0]["ADM1_ES"], "Antioquia")
        self.assertEqual(recs[0]["ADM1_PCODE"], "CO05")
        self.assertEqual(recs[1]["ADM1_ES"], "Bogotá")
        self.assertEqual(recs[1]["AREA"], 1605.0)

    def test_polygon_rings(self):
        pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 0.0)]
        content = struct.pack("<i4d2i", 5, 0, 0, 1, 1, 1, len(pts)) + struct.pack("<i", 0) + b"".join(struct.pack("<2d", *p) for p in pts)
        rec = struct.pack(">ii", 1, len(content) // 2) + content
        shp = b"\0" * 100 + rec
        self.assertEqual(list(_read_shp(io.BytesIO(shp))), [[pts]])

    def test_simplify_keeps_ring_closed(self):
        ring = [(0, 0), (0.0001, 0), (1, 0), (1, 1), (0, 1), (0, 0)]
        out = simplify_ring(ring, 0.01)
        self.assertEqual(out[0], out[-1])
        self.assertNotIn((0.0001, 0), out)


class PngTest(unittest.TestCase):
    def test_filters_round_trip(self):
        rows = [[(0, 100, 0), (255, 255, 76)], [(0, 100, 200), (250, 0, 0)]]
        for f in (0, 1, 2):
            w, h, ch, out = decode_png(png_bytes(rows, f))
            self.assertEqual((w, h, ch), (2, 2, 3))
            self.assertEqual(out[1][3:6], bytes([250, 0, 0]), f"filter {f}")


class LandcoverTest(unittest.TestCase):
    def test_palette_maps_back_to_classes(self):
        for code, rgb in landcover.PALETTE.items():
            self.assertEqual(landcover.classify(rgb), code)
        self.assertEqual(landcover.classify((0, 0, 0)), 0)  # sea / no data
        self.assertEqual(landcover.classify((2, 98, 3)), 10)  # a near-palette pixel still classifies


class DivipolaTest(unittest.TestCase):
    def test_codes_are_zero_padded_strings(self):
        self.assertEqual(mpio("5001"), "05001")
        self.assertEqual(mpio(5001.0), "05001")
        self.assertEqual(mpio("11001"), "11001")
        self.assertIsNone(mpio(""))
        self.assertIsNone(mpio("123456"))
        self.assertEqual(dpto("5"), "05")

    def test_numbers_with_thousands_commas(self):
        self.assertEqual(parse_num("8,731.00"), 8731.0)
        self.assertIsNone(parse_num("- "))


class TerrainRulesTest(unittest.TestCase):
    def test_high_plateau_is_flat(self):
        # The Sabana de Bogotá: 2,600 m but smooth. Height alone never makes a mountain below the páramo.
        self.assertEqual(world.classify_relief(2600, 30, 2700), world.FLAT)

    def test_paramo_and_summits_are_peaks(self):
        self.assertEqual(world.classify_relief(3800, 150, 4100), world.PEAKS)
        self.assertEqual(world.classify_relief(2500, 400, 5200), world.PEAKS)
        self.assertEqual(world.classify_relief(1500, 300, 3000), world.MOUNTAINS)
        self.assertEqual(world.classify_relief(800, 100, 1100), world.HILLS)

    def test_cover_by_elevation(self):
        trees = Counter({10: 90, 30: 10})
        self.assertEqual(world.dominant_cover(trees, 100, 200), 2)  # rainforest
        self.assertEqual(world.dominant_cover(trees, 100, 2000), 1)  # Andean forest
        grass = Counter({30: 80, 10: 20})
        self.assertEqual(world.dominant_cover(grass, 100, 300), 5)  # savanna & pasture
        self.assertEqual(world.dominant_cover(grass, 100, 3500), 4)  # páramo
        city = Counter({50: 30, 10: 70})
        self.assertEqual(world.dominant_cover(city, 100, 2600), 9)  # urban threshold wins
        self.assertEqual(world.dominant_cover(Counter(), 0, 100), 0)


if __name__ == "__main__":
    unittest.main()
