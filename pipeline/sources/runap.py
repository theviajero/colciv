"""National parks and other national protected areas (RUNAP, Parques Nacionales Naturales de Colombia)."""

from __future__ import annotations

import zipfile

from ..core.shapefile import read_shapefile, simplify_ring
from ..core.source import Source, SourceInfo

NATIONAL = {"Parque Nacional Natural", "Santuario de Fauna y Flora", "Santuario de Flora", "Santuario de Fauna",
            "Reserva Nacional Natural", "Vía Parque", "Área Natural Única", "Distrito Nacional de Manejo Integrado"}


class Runap(Source):
    URL = "https://storage.googleapis.com/pnn_geodatabase/runap/latest.zip"
    FILE = "runap_latest.zip"
    info = SourceInfo(
        id="runap",
        title="RUNAP: national registry of protected areas",
        publisher="Parques Nacionales Naturales de Colombia",
        homepage="https://runap.parquesnacionales.gov.co/",
        license="Open data of Parques Nacionales Naturales de Colombia; cite the RUNAP",
        description="Boundaries, category and area of every registered protected area. The map uses the areas of the "
        "national system (Parques Nacionales Naturales, sanctuaries, Vía Parque…), whose hexes are drawn as protected "
        "land; the largest national parks are wonders.",
        used_for=["National parks (wonders)", "Protected land on the map"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force, expect_binary=True)

    def process(self):
        zf = zipfile.ZipFile(self.raw_dir / self.FILE)
        shp = next(n for n in zf.namelist() if n.lower().endswith(".shp"))
        areas = []
        cats = {}
        for props, rings in read_shapefile(shp[:-4], zf):
            cat = (props.get("ap_categor") or "").strip()
            cats[cat] = cats.get(cat, 0) + 1
            if cat not in NATIONAL:
                continue
            rr = [simplify_ring([(round(x, 4), round(y, 4)) for x, y in r], 0.01) for r in rings]
            areas.append({"name": (props.get("ap_nombre") or "").strip(), "category": cat,
                          "area_ha": props.get("area_ha_to"), "url": props.get("url") or None,
                          "rings": [r for r in rr if len(r) >= 4]})
        print(f"    {len(areas)} national protected areas; categories {dict(sorted(cats.items(), key=lambda kv: -kv[1])[:8])}")
        return {"vintage": "RUNAP (latest)", "_files": [self.FILE], "areas": areas}
