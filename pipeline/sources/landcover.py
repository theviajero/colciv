"""ESA WorldCover 2021 land cover, rendered by VITO Terrascope's WMS at ~1.1 km and read back into class codes."""

from __future__ import annotations

from ..core.png import decode_png
from ..core.source import Source, SourceInfo

# The WMS draws WorldCover with its fixed official palette, so each pixel's colour maps back to its class code.
# 0.01° per pixel over the map window (≈1.1 km at the equator).
BBOX = (-79.6, -4.6, -66.4, 13.0)  # lon0, lat0, lon1, lat1
STEP = 0.01
W, H = round((BBOX[2] - BBOX[0]) / STEP), round((BBOX[3] - BBOX[1]) / STEP)
URL = (
    "https://titiler.terrascope.be/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap"
    "&LAYERS=esa-worldcover-map-10m-2021-v2_map&STYLES=&CRS=EPSG:4326"
    f"&BBOX={BBOX[1]},{BBOX[0]},{BBOX[3]},{BBOX[2]}&WIDTH={W}&HEIGHT={H}&FORMAT=image/png&TIME=2021-01-01"
)
FILE = f"worldcover_2021_{STEP}deg.png"

PALETTE = {
    10: (0x00, 0x64, 0x00), 20: (0xFF, 0xBB, 0x22), 30: (0xFF, 0xFF, 0x4C), 40: (0xF0, 0x96, 0xFF),
    50: (0xFA, 0x00, 0x00), 60: (0xB4, 0xB4, 0xB4), 70: (0xF0, 0xF0, 0xF0), 80: (0x00, 0x64, 0xC8),
    90: (0x00, 0x96, 0xA0), 95: (0x00, 0xCF, 0x75), 100: (0xFA, 0xE6, 0xA0),
}
CLASSES = {
    10: "Tree cover", 20: "Shrubland", 30: "Grassland", 40: "Cropland", 50: "Built-up", 60: "Bare / sparse vegetation",
    70: "Snow and ice", 80: "Permanent water bodies", 90: "Herbaceous wetland", 95: "Mangroves", 100: "Moss and lichen",
}
LEGEND = {0: ".", 10: "t", 20: "s", 30: "g", 40: "c", 50: "u", 60: "b", 70: "i", 80: "w", 90: "h", 95: "m", 100: "l"}
MAX_DIST2 = 40 ** 2  # a pixel further than this from every palette colour (anti-aliasing, no data) is "unknown"


def classify(rgb: tuple[int, int, int]) -> int:
    best, bd = 0, MAX_DIST2 + 1
    for code, c in PALETTE.items():
        d = (rgb[0] - c[0]) ** 2 + (rgb[1] - c[1]) ** 2 + (rgb[2] - c[2]) ** 2
        if d < bd:
            best, bd = code, d
    return best if bd <= MAX_DIST2 else 0


class Landcover(Source):
    info = SourceInfo(
        id="landcover",
        title="ESA WorldCover 2021 (10 m land cover)",
        publisher="European Space Agency, served by VITO Terrascope",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) "
        "processed by ESA WorldCover consortium",
        description="Global 10 m land cover from Sentinel-1 and -2, rendered by Terrascope's map service at "
        "0.01° (~1.1 km) per pixel and read back into its 11 classes by their fixed legend colours. Each hex's "
        "biome (rainforest, Andean forest, savanna, farmland, wetland, páramo, city…) and its land-cover shares come "
        "from the ~200 pixels inside it.",
        used_for=["Hex land cover (biomes)", "Forest / cropland / grassland / built-up shares"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        w, h, ch, rows = decode_png((self.raw_dir / FILE).read_bytes())
        cache: dict[tuple, int] = {}
        out, counts = [], {}
        for r in rows:
            line = []
            for k in range(0, w * ch, ch):
                rgb = (r[k], r[k + 1], r[k + 2])
                if ch == 4 and r[k + 3] == 0:
                    code = 0
                else:
                    code = cache.get(rgb)
                    if code is None:
                        code = cache[rgb] = classify(rgb)
                counts[code] = counts.get(code, 0) + 1
                line.append(LEGEND[code])
            out.append("".join(line))
        print(f"    {w}×{h} px; class counts {dict(sorted(counts.items()))}")
        return {
            "vintage": "ESA WorldCover 2021 v200, ~1.1 km",
            "_files": [FILE],
            "crs": "EPSG:4326",
            # Pixel CENTRE of column 0 / row 0 and pixel size in degrees (rows go south).
            "x0": BBOX[0] + STEP / 2, "dx": STEP, "y0": BBOX[3] - STEP / 2, "dy": -STEP,
            "cols": w, "rows_n": h,
            "legend": {ch_: code for code, ch_ in LEGEND.items()},
            "classes": CLASSES,
            "rows": out,
        }
