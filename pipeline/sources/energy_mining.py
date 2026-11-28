"""Power plants (WRI + UPME renewables), oil fields (ANH fiscalised production) and mining (ANM royalties)."""

from __future__ import annotations

import re

from ..core.source import Source, SourceInfo
from ._resource_util import num
from .dane import mpio
from .datos import read_csv, soql

YEAR = 2025


def n(text) -> float | None:
    """Numbers published as text with thousands commas ('8,731.00', '- 0')."""
    s = re.sub(r"[^\d.\-]", "", str(text or "").replace(",", ""))
    return num(s) if s not in ("", "-") else None


class PowerPlants(Source):
    WRI_URL = "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip"
    WRI_FILE = "global_power_plant_database_v_1_3.zip"
    FNCER_URL = soql("vy9n-w6hc", limit=5000)
    FNCER_FILE = "upme_fncer_proyectos.csv"
    # Plants commissioned after the WRI snapshot that dominate the system (operator's published capacity and site).
    ADDED = [{"name": "Hidroituango", "fuel": "hydro", "mw": 2400, "lat": 7.137, "lon": -75.665,
              "detail": "EPM; units entered service 2022–2025 (after the WRI v1.3 snapshot)"}]
    info = SourceInfo(
        id="power_plants",
        title="Power plants: Global Power Plant Database and UPME renewable projects",
        publisher="World Resources Institute (GPPD); Unidad de Planeación Minero Energética (UPME), via datos.gov.co",
        homepage="https://datasets.wri.org/dataset/globalpowerplantdatabase",
        license="WRI GPPD: CC BY 4.0; UPME: open data (datos.gov.co)",
        description="The large hydro, gas, coal and oil plants of the national grid with their capacity (WRI Global "
        "Power Plant Database v1.3, 2021, plus Hidroituango), and the solar and wind projects registered with UPME "
        "(placed at their municipality's seat).",
        used_for=["Power plants on the map", "Energy advisor"],
    )

    def fetch(self, force=False):
        self.download(self.WRI_URL, self.WRI_FILE, force=force, expect_binary=True)
        self.download(self.FNCER_URL, self.FNCER_FILE, force=force)

    def _wri_rows(self):
        import csv
        import io
        import zipfile

        with zipfile.ZipFile(self.raw_dir / self.WRI_FILE) as z:
            name = next(n for n in z.namelist() if n.endswith("global_power_plant_database.csv"))
            with z.open(name) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                    if r.get("country") == "COL":
                        yield r

    def process(self):
        fuel = {"Hydro": "hydro", "Gas": "gas_plant", "Coal": "coal_plant", "Oil": "oil_plant", "Solar": "solar", "Wind": "wind"}
        plants = []
        for r in self._wri_rows():
            f = fuel.get(r.get("primary_fuel") or "")
            if not f:
                continue
            if f in ("solar", "wind"):
                continue  # the UPME list below is newer and complete for these
            plants.append({"name": r["name"], "fuel": f, "mw": num(r.get("capacity_mw")), "lat": num(r.get("latitude")),
                           "lon": num(r.get("longitude")), "detail": r.get("owner") or None,
                           "year": num(r.get("commissioning_year"))})
        plants += self.ADDED
        renew = []
        for r in read_csv(self.raw_dir / self.FNCER_FILE):
            t = (r.get("tipo") or "").lower()
            f = "solar" if "solar" in t else "wind" if "eólic" in t or "eolic" in t else None
            if not f:
                continue
            renew.append({"name": (r.get("proyecto") or "").strip(), "fuel": f, "mw": num(r.get("capacidad")),
                          "municipio": mpio(r.get("codigo_municipio")), "date": (r.get("fecha_estimada_fpo") or "")[:10]})
        print(f"    {len(plants)} grid plants, {len(renew)} solar/wind projects")
        return {"vintage": "WRI GPPD v1.3 (2021) + UPME FNCER", "_files": [self.WRI_FILE, self.FNCER_FILE],
                "plants": plants, "renewables": renew}


class OilFields(Source):
    URL = soql("fdvb-hsrf", where=f"vigencia='{YEAR}'", limit=50000)
    FILE = f"produccion_crudo_{YEAR}.csv"
    info = SourceInfo(
        id="oil_fields",
        title=f"Fiscalised crude-oil production by field ({YEAR})",
        publisher="Ministerio de Minas y Energía / ANH, via datos.gov.co",
        homepage="https://www.datos.gov.co/d/fdvb-hsrf",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description=f"Barrels of crude oil produced in {YEAR} at every field, with the field's coordinates and operator, "
        "summed over the months published.",
        used_for=["Oil fields on the map", "Energy advisor"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        fields: dict[str, dict] = {}
        months = set()
        for r in read_csv(self.raw_dir / self.FILE):
            name = (r.get("campo") or "").strip().upper()
            if not name:
                continue
            f = fields.setdefault(name, {"name": name.title(), "bbl": 0.0, "lat": None, "lon": None, "operators": set(),
                                         "municipio": (r.get("municipio") or "").title(), "dept": (r.get("departamento") or "").title()})
            f["bbl"] += n(r.get("produccion_bls")) or 0
            f["lat"] = f["lat"] or num(r.get("latitud"))
            f["lon"] = f["lon"] or num(r.get("longitud"))
            if r.get("operadora"):
                f["operators"].add(r["operadora"].strip())
            months.add(r.get("mes"))
        out = [{**f, "operators": sorted(f["operators"])[:2], "bbl": round(f["bbl"])} for f in fields.values()
               if f["lat"] and f["lon"] and f["bbl"] > 0]
        out.sort(key=lambda f: -f["bbl"])
        print(f"    {len(out)} producing fields, {sum(f['bbl'] for f in out) / max(1, len(months)) / 30.4:,.0f} bbl/day "
              f"over {len(months)} months")
        return {"vintage": f"ANH {YEAR} ({len(months)} months)", "_files": [self.FILE], "year": YEAR, "months": len(months),
                "fields": out}


class Mining(Source):
    URL = soql("r85m-vv6c", where=f"a_o_liquidado='{YEAR}'", limit=50000)
    FILE = f"anm_regalias_{YEAR}.csv"
    MINERALS = {"gold": ("ORO",), "coal": ("CARBON",), "emerald": ("ESMERALDA",), "nickel": ("NIQUEL", "NÍQUEL"),
                "silver": ("PLATA",), "platinum": ("PLATINO",)}
    info = SourceInfo(
        id="mining",
        title=f"Mineral production paying royalties, by municipality ({YEAR})",
        publisher="Agencia Nacional de Minería (ANM), via datos.gov.co",
        homepage="https://www.datos.gov.co/d/r85m-vv6c",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="Volumes of gold, silver, platinum, coal, nickel and emeralds on which royalties were paid, by "
        "municipality. Informal and illegal mining (much of Colombia's gold) is not in these figures.",
        used_for=["Mines on the map", "Energy & resources advisor"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        out: dict[str, dict] = {}
        units = {}
        for r in read_csv(self.raw_dir / self.FILE):
            rec = (r.get("recurso_natural") or "").upper()
            kind = next((k for k, keys in self.MINERALS.items() if any(rec.startswith(x) for x in keys)), None)
            code = mpio(r.get("codigo_dane"))
            v = n(r.get("volumenes_de_explotacion"))
            if not kind or not code or not v or v <= 0:
                continue
            unit = (r.get("unidad_medida") or "").strip().upper()
            if kind == "emerald" and "QUILAT" not in unit:
                continue
            d = out.setdefault(code, {}).setdefault(kind, {"volume": 0.0, "royalties": 0.0})
            d["volume"] += v
            d["royalties"] += n(r.get("regalias_pagadas")) or 0
            units[kind] = unit
        res = {c: {k: {"volume": round(v["volume"], 2), "royalties": round(v["royalties"])} for k, v in d.items()} for c, d in out.items()}
        print(f"    {len(res)} municipalities; units {units}")
        return {"vintage": f"ANM {YEAR}", "_files": [self.FILE], "year": YEAR, "units": units, "municipios": res}
