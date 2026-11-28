"""DANE statistics: population projections, municipal value added, poverty (IPM, NBI) and the DIVIPOLA register.

Every table is keyed by DIVIPOLA codes: 2-digit department, 5-digit municipality (always kept as zero-padded strings).
"""

from __future__ import annotations

import csv
import re

from ..core.source import Source, SourceInfo
from ._resource_util import num, xlsx_rows

DANE_LICENSE = "Open data of the Departamento Administrativo Nacional de Estadística (DANE); cite DANE as the source"


def mpio(code) -> str | None:
    """Normalise a municipality code ('5001', '05001', 5001.0) to 5 digits, or None."""
    s = re.sub(r"\D", "", str(code or "").split(".")[0])
    return s.zfill(5) if s and len(s) <= 5 else None


def dpto(code) -> str | None:
    s = re.sub(r"\D", "", str(code or "").split(".")[0])
    return s.zfill(2) if s and len(s) <= 2 else None


def header_rows(path, sheet, must: str):
    """Rows of `sheet` as {header text: value}, starting after the first row containing a cell that equals `must`."""
    header = None
    for row in xlsx_rows(path, sheet):
        if header is None:
            if any(str(v).strip().lower() == must.lower() for v in row.values()):
                header = {col: str(v).strip() for col, v in row.items()}
            continue
        yield {name: row.get(col, "") for col, name in header.items()}


class Population(Source):
    URL = "https://www.dane.gov.co/files/censo2018/proyecciones-de-poblacion/Municipal/PPED-AreaMun-2018-2042_VP.xlsx"
    FILE = "PPED-AreaMun-2018-2042_VP.xlsx"
    FIRST, LAST = 2018, 2026

    info = SourceInfo(
        id="dane_population",
        title="Population projections by municipality and area, 2018–2042 (post-Censo 2018)",
        publisher="DANE",
        homepage="https://www.dane.gov.co/index.php/estadisticas-por-tema/demografia-y-poblacion/proyecciones-de-poblacion",
        license=DANE_LICENSE,
        description="DANE's official population estimates and projections for every municipality, split into the "
        "urban seat (cabecera municipal) and the rest (centros poblados y rural disperso), backed by the 2018 "
        "National Population and Housing Census. Years 2018–2026 are used.",
        used_for=["Population of cities and departments", "Growth since 2018", "Density and urbanisation lenses"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force, expect_binary=True)

    def process(self):
        pop: dict[str, dict] = {}
        names: dict[str, str] = {}
        for r in header_rows(self.raw_dir / self.FILE, "PobMunicipalxÁrea", "MPIO"):
            code = mpio(r.get("MPIO"))
            year = num(r.get("AÑO"))
            total = num(r.get("TOTAL"))
            area = (r.get("ÁREA GEOGRÁFICA") or "").lower()
            if not code or year is None or total is None or not (self.FIRST <= year <= self.LAST):
                continue
            y = str(int(year))
            rec = pop.setdefault(code, {})
            key = "total" if area.startswith("total") else "urban" if area.startswith("cabecera") else "rural"
            rec.setdefault(key, {})[y] = int(total)
            names[code] = r.get("DPMP") or names.get(code, code)
        print(f"    {len(pop)} municipalities, years {self.FIRST}–{self.LAST}")
        return {"vintage": f"DANE population projections (CNPV 2018), {self.FIRST}–{self.LAST}", "_files": [self.FILE],
                "years": [self.FIRST, self.LAST], "names": names, "municipios": pop}


class ValueAdded(Source):
    URL = "https://www.dane.gov.co/files/operaciones/PIB/anex-PIBDep-ValorAgreMuni-2011-2024p.xlsx"
    FILE = "anex-PIBDep-ValorAgreMuni-2011-2024p.xlsx"

    info = SourceInfo(
        id="dane_value_added",
        title="Municipal value added, 2011–2024p (base 2015)",
        publisher="DANE, Cuentas departamentales",
        homepage="https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales",
        license=DANE_LICENSE,
        description="Gross value added of every municipality in current pesos (DANE's 'indicador de importancia "
        "económica municipal'), split into primary activities (agriculture, livestock, forestry, fishing, mining and "
        "quarrying), secondary activities (manufacturing, electricity, gas and water, construction) and tertiary "
        "activities (commerce, transport, finance, public administration and other services). Latest year provisional.",
        used_for=["Gold (value added)", "Food, Production and Commerce yields", "GDP per person lens"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force, expect_binary=True)

    def process(self):
        path = self.raw_dir / self.FILE
        # Cuadro 1: the total series. Columns are years ("2024p" = provisional).
        series: dict[str, dict] = {}
        years = []
        for r in header_rows(path, "Cuadro 1", "Código Municipio"):
            code = mpio(r.get("Código Municipio"))
            if not code:
                continue
            for k, v in r.items():
                m = re.match(r"^(\d{4})", k or "")
                val = num(v)
                if m and val is not None:
                    series.setdefault(code, {})[m.group(1)] = round(val * 1e9)
                    if m.group(1) not in years:
                        years.append(m.group(1))
        latest = max(years)
        # The per-year sheets (Cuadro 2..15) carry the three activity groups; find the latest year's sheet.
        by_group: dict[str, dict] = {}
        # Cuadro 2 is 2011, Cuadro 3 is 2012, … (one sheet per year); the latest year's sheet holds the groups.
        rows = list(xlsx_rows(path, f"Cuadro {int(latest) - 2009}"))
        hdr_i = next(i for i, row in enumerate(rows) if any("primarias" in str(v).lower() for v in row.values()))
        hdr = {c: str(v).lower() for c, v in rows[hdr_i].items()}
        col = {
            "code": next(c for c, v in hdr.items() if "código" in v and "munic" in v),
            "primary": next(c for c, v in hdr.items() if "primarias" in v),
            "secondary": next(c for c, v in hdr.items() if "secundarias" in v),
            "tertiary": next(c for c, v in hdr.items() if "terciarias" in v),
            "total": next(c for c, v in hdr.items() if v.startswith("valor agregado")),
        }
        for row in rows[hdr_i + 1:]:
            code = mpio(row.get(col["code"]))
            if not code:
                continue
            vals = {g: num(row.get(c)) for g, c in col.items() if g != "code"}
            by_group[code] = {g: (round(v * 1e9) if v is not None else None) for g, v in vals.items()}
        print(f"    {len(series)} municipalities, {min(years)}–{latest}; activity groups for {len(by_group)}")
        return {"vintage": f"DANE municipal value added, {latest} (provisional)", "_files": [self.FILE],
                "year": int(latest), "unit": "COP (current pesos)", "series": series, "groups": by_group,
                "provisional": True}


class DeptGDP(Source):
    URL = "https://www.dane.gov.co/files/operaciones/PIB/anex-PIBDep-Activecono-2025pr.xlsx"
    FILE = "anex-PIBDep-Activecono-2025pr.xlsx"

    info = SourceInfo(
        id="dane_gdp_dept",
        title="Departmental GDP by economic activity (CIIU Rev. 4, 12 sections), 2005–2025pr",
        publisher="DANE, Cuentas departamentales",
        homepage="https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales",
        license=DANE_LICENSE,
        description="Value added of every department by the 12 large branches of activity, current pesos, plus "
        "taxes on products (GDP = value added + taxes). The latest year is a preliminary figure.",
        used_for=["GDP by industry for departments and the nation"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force, expect_binary=True)

    def process(self):
        # Parsed by the builder-friendly generic reader: every row of the first data sheet with its header.
        path = self.raw_dir / self.FILE
        rows = list(xlsx_rows(path, None))
        hdr_i = next(i for i, row in enumerate(rows) if any("código" in str(v).lower() for v in row.values()))
        hdr = rows[hdr_i]
        out = []
        for row in rows[hdr_i + 1:]:
            rec = {str(hdr.get(c, c)).strip(): v for c, v in row.items()}
            out.append(rec)
        return {"vintage": "DANE departmental GDP by activity, 2025pr", "_files": [self.FILE], "header": list(map(str, hdr.values())), "rows": out}


class Divipola(Source):
    URL = "https://www.datos.gov.co/resource/gdxc-w37w.csv?$limit=5000"
    FILE = "divipola_municipios.csv"

    info = SourceInfo(
        id="divipola",
        title="DIVIPOLA: codes and seat coordinates of municipalities",
        publisher="DANE, via datos.gov.co",
        homepage="https://www.datos.gov.co/Mapas-Nacionales/DIVIPOLA-C-digos-municipios/gdxc-w37w",
        license=DANE_LICENSE,
        description="The official register of municipalities: DIVIPOLA code, name, department, type and the "
        "longitude/latitude of the municipal seat (cabecera).",
        used_for=["City positions (the municipal seat)", "Municipality names"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        out = {}
        with open(self.raw_dir / self.FILE, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                code = mpio(r.get("cod_mpio"))
                lon = num((r.get("longitud") or "").replace(",", "."))
                lat = num((r.get("latitud") or "").replace(",", "."))
                if code:
                    out[code] = {"name": (r.get("nom_mpio") or "").strip(), "dept": (r.get("dpto") or "").strip(),
                                 "type": (r.get("tipo_municipio") or "").strip(), "lon": lon, "lat": lat}
        print(f"    {len(out)} municipalities")
        return {"vintage": "DIVIPOLA (datos.gov.co)", "_files": [self.FILE], "municipios": out}


class Poverty(Source):
    IPM_URL = ("https://www.dane.gov.co/files/investigaciones/condiciones_vida/pobreza/2018/informacion-censal/"
               "anexo-censal-pobreza-municipal-2018.xlsx")
    IPM_FILE = "anexo-censal-pobreza-municipal-2018.xlsx"
    NBI_URL = "https://www.dane.gov.co/files/censo2018/informacion-tecnica/CNPV-2018-NBI.xlsx"
    NBI_FILE = "CNPV-2018-NBI.xlsx"

    info = SourceInfo(
        id="dane_poverty",
        title="Multidimensional poverty (IPM) and unmet basic needs (NBI) by municipality, Censo 2018",
        publisher="DANE",
        homepage="https://www.dane.gov.co/index.php/estadisticas-por-tema/pobreza-y-condiciones-de-vida/pobreza-multidimensional",
        license=DANE_LICENSE,
        description="Share of people in multidimensional poverty (IPM: 15 deprivations in education, childhood, "
        "work, health and housing, poor if deprived in ≥ 33% of the weighted indicators) and with unmet basic needs "
        "(NBI), from the 2018 census. The only municipal poverty figures DANE publishes.",
        used_for=["Poverty lenses (IPM, NBI)", "City and department panels"],
    )

    def fetch(self, force=False):
        self.download(self.IPM_URL, self.IPM_FILE, force=force, expect_binary=True)
        self.download(self.NBI_URL, self.NBI_FILE, force=force, expect_binary=True)

    def process(self):
        ipm, ipm_urban, ipm_rural = {}, {}, {}
        for r in header_rows(self.raw_dir / self.IPM_FILE, "4_IPM Mpio dominios", "Cabeceras"):
            code = None
            for k, v in r.items():
                if code is None and re.fullmatch(r"\d{4,5}", str(v).split(".")[0] or ""):
                    code = mpio(v)
            if not code:
                continue
            vals = {k.lower(): num(v) for k, v in r.items()}
            tot = next((v for k, v in vals.items() if k in ("ipm", "ipm municipal") or k.startswith("total")), None)
            urb = next((v for k, v in vals.items() if k.startswith("cabecera")), None)
            rur = next((v for k, v in vals.items() if "rural" in k), None)
            if tot is not None:
                ipm[code] = round(tot / 100, 4)
            if urb is not None:
                ipm_urban[code] = round(urb / 100, 4)
            if rur is not None:
                ipm_rural[code] = round(rur / 100, 4)
        nbi, miseria = {}, {}
        rows = list(xlsx_rows(self.raw_dir / self.NBI_FILE, "Municipios"))
        hdr_i = next(i for i, row in enumerate(rows) if any("municipio" in str(v).lower() and "código" in str(v).lower() for v in row.values()))
        # NBI has two header rows: the group ("Total", "Cabecera", "Resto") above the measure names.
        hdr = {c: str(v).lower() for c, v in rows[hdr_i].items()}
        c_dep = next(c for c, v in hdr.items() if "código" in v and "depart" in v)
        c_mun = next(c for c, v in hdr.items() if "código" in v and "munic" in v)
        sub = {c: str(v).lower() for c, v in rows[hdr_i + 1].items()} if hdr_i + 1 < len(rows) else {}
        # The first "prop de personas en nbi" and "prop de personas en miseria" columns are the municipal totals.
        def first(pred):
            cols = sorted([c for c, v in {**hdr, **sub}.items() if pred(v)], key=lambda c: (len(c), c))
            return cols[0] if cols else None
        c_nbi = first(lambda v: "nbi" in v and "prop" in v and "personas" in v)
        c_mis = first(lambda v: "miseria" in v)
        for row in rows[hdr_i + 1:]:
            d, m = dpto(row.get(c_dep)), str(row.get(c_mun) or "").split(".")[0]
            if not d or not m.isdigit():
                continue
            code = d + m.zfill(3)[-3:]
            v_nbi = num(row.get(c_nbi)) if c_nbi else None
            v_mis = num(row.get(c_mis)) if c_mis else None
            if v_nbi is not None:
                nbi[code] = round(v_nbi / 100, 4)
            if v_mis is not None:
                miseria[code] = round(v_mis / 100, 4)
        print(f"    IPM {len(ipm)} (urban {len(ipm_urban)}, rural {len(ipm_rural)}), NBI {len(nbi)}, miseria {len(miseria)}")
        return {"vintage": "DANE, Censo 2018 (IPM and NBI)", "_files": [self.IPM_FILE, self.NBI_FILE],
                "ipm": ipm, "ipm_urban": ipm_urban, "ipm_rural": ipm_rural, "nbi": nbi, "miseria": miseria}
