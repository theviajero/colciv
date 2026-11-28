"""Departments and municipalities of Colombia (DANE Marco Geoestadístico Nacional, via OCHA HDX COD-AB)."""

from __future__ import annotations

import zipfile

from ..core.shapefile import read_shapefile, simplify_ring
from ..core.source import Source, SourceInfo

URL = (
    "https://data.humdata.org/dataset/50ea7fee-f9af-45a7-8a52-abb9c790a0b6/resource/"
    "32fba556-0109-4d1c-84cb-c8abddf7775b/download/col-administrative-divisions-shapefiles.zip"
)
FILE = "col-administrative-divisions-shapefiles.zip"
SIMPLIFY_DEG = 0.004  # ~450 m: far below the 10 km hexes, and keeps the interim small

# ISO 3166-2:CO subdivision codes, used as the short "abbr" (like US postal codes in usaciv).
ISO = {
    "05": "ANT", "08": "ATL", "11": "DC", "13": "BOL", "15": "BOY", "17": "CAL", "18": "CAQ", "19": "CAU", "20": "CES",
    "23": "COR", "25": "CUN", "27": "CHO", "41": "HUI", "44": "LAG", "47": "MAG", "50": "MET", "52": "NAR", "54": "NSA",
    "63": "QUI", "66": "RIS", "68": "SAN", "70": "SUC", "73": "TOL", "76": "VAC", "81": "ARA", "85": "CAS", "86": "PUT",
    "88": "SAP", "91": "AMA", "94": "GUA", "95": "GUV", "97": "VAU", "99": "VID",
}
# Short display names (the official ones are long: "Archipiélago de San Andrés, Providencia y Santa Catalina").
SHORT = {"11": "Bogotá D.C.", "88": "San Andrés", "54": "Norte de Santander", "76": "Valle del Cauca"}


def _code(pcode: str | None, n: int) -> str:
    c = (pcode or "").strip().upper().removeprefix("CO")
    return c.zfill(n)


class Boundaries(Source):
    info = SourceInfo(
        id="boundaries",
        title="Marco Geoestadístico Nacional: departments and municipalities",
        publisher="DANE, distributed by OCHA (HDX Common Operational Datasets)",
        homepage="https://data.humdata.org/dataset/cod-ab-col",
        license="Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO); source DANE MGN 2020",
        description="Outlines of the 33 departments (including Bogotá D.C.) and the 1,122 municipalities and "
        "non-municipal areas, with their DIVIPOLA codes (2-digit department, 5-digit municipality). Geometry is "
        "simplified to ~450 m for the hex map.",
        used_for=["Land vs. water", "Department borders", "Municipality lookup for every hex"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        zf = zipfile.ZipFile(self.raw_dir / FILE)
        names = zf.namelist()

        def base(level):
            shp = next(n for n in names if n.lower().endswith(f"adm{level}_mgn_20200416.shp") or
                       (f"adm{level}" in n.lower() and n.lower().endswith(".shp")))
            return shp[:-4]

        def rings_of(rings):
            out = []
            for r in rings:
                s = simplify_ring([(round(x, 5), round(y, 5)) for x, y in r], SIMPLIFY_DEG)
                if len(s) >= 4:
                    out.append(s)
            return out

        states, counties = [], []
        b1, b2 = base(1), base(2)
        for props, rings in read_shapefile(b1, zf):
            fips = _code(props.get("ADM1_PCODE"), 2)
            name = props.get("ADM1_ES") or fips
            states.append({"fips": fips, "abbr": ISO.get(fips, fips), "name": SHORT.get(fips, name), "official": name,
                           "rings": rings_of(rings)})
        for props, rings in read_shapefile(b2, zf):
            geoid = _code(props.get("ADM2_PCODE"), 5)
            counties.append({"geoid": geoid, "state_fips": geoid[:2], "name": props.get("ADM2_ES") or geoid,
                             "rings": rings_of(rings)})
        print(f"    {len(states)} departments, {len(counties)} municipalities")
        return {
            "vintage": "DANE MGN 2020 (HDX COD-AB)",
            "_files": [FILE],
            "states": sorted(states, key=lambda s: s["fips"]),
            "counties": sorted(counties, key=lambda c: c["geoid"]),
        }
