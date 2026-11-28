"""Open data from datos.gov.co (Socrata): higher-education enrolment, fixed internet, Saber 11 scores, health regime."""

from __future__ import annotations

import csv
import urllib.parse

from ..core.source import Source, SourceInfo
from ._resource_util import num
from .dane import mpio

BASE = "https://www.datos.gov.co/resource/"


def soql(dataset: str, **params) -> str:
    return BASE + dataset + ".csv?" + urllib.parse.urlencode({f"${k}": v for k, v in params.items()}, safe="(),*")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


class Snies(Source):
    YEAR = 2021
    URL = soql("y9ga-zwzy", where=f"a_o='{YEAR}'", limit=5000)
    FILE = f"snies_matricula_{YEAR}.csv"
    info = SourceInfo(
        id="snies",
        title=f"Higher-education enrolment by municipality ({YEAR})",
        publisher="Ministerio de Educación Nacional (SNIES), via datos.gov.co",
        homepage="https://www.datos.gov.co/d/y9ga-zwzy",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="Students enrolled in technical, technological, university, specialisation, master's and doctoral "
        f"programmes, by the municipality where the programme is offered, {YEAR} (the latest year published).",
        used_for=["Science yield", "Students per 1,000 residents lens"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        levels = ["tecnica_profesional", "tecnologica", "universitaria", "especializacion", "maestria", "doctorado"]
        out, detail = {}, {}
        for r in read_csv(self.raw_dir / self.FILE):
            code = mpio(r.get("c_digo_delmunicipio"))
            if not code:
                continue
            vals = {k: int(num(r.get(k)) or 0) for k in levels}
            out[code] = out.get(code, 0) + sum(vals.values())
            d = detail.setdefault(code, {k: 0 for k in levels})
            for k in levels:
                d[k] += vals[k]
            d["ies"] = int(num(r.get("ies_con_oferta")) or 0)
        print(f"    {len(out)} municipalities with students, {sum(out.values()):,} students")
        return {"vintage": f"SNIES {self.YEAR}", "_files": [self.FILE], "year": self.YEAR, "municipios": out, "detail": detail}


class Internet(Source):
    URL = soql("tvzi-ba2g", order="anno DESC, trimestre DESC", limit=2000)
    FILE = "internet_fijo_ultimo.csv"
    info = SourceInfo(
        id="internet",
        title="Fixed internet accesses by municipality (latest quarter)",
        publisher="Ministerio de Tecnologías de la Información y las Comunicaciones (MinTIC), via datos.gov.co",
        homepage="https://www.datos.gov.co/d/tvzi-ba2g",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="Fixed internet subscriptions (accesses) per municipality as reported by providers to MinTIC, and "
        "penetration = accesses per 100 residents. A household connection counts once, so 30 per 100 residents is "
        "close to universal household coverage.",
        used_for=["Internet lens"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        rows = list(read_csv(self.raw_dir / self.FILE))
        latest = max((int(r["anno"]), int(r["trimestre"])) for r in rows)
        out = {}
        for r in rows:
            if (int(r["anno"]), int(r["trimestre"])) != latest:
                continue
            code = mpio(r.get("codigo_dane_municipio"))
            if code:
                out[code] = {"accesses": int(num(r.get("accesos_fijos_internet")) or 0),
                             "penetration": round((num(r.get("penetracion")) or 0) / 100, 4)}
        print(f"    {len(out)} municipalities, {latest[0]} Q{latest[1]}")
        return {"vintage": f"MinTIC, {latest[0]} Q{latest[1]}", "_files": [self.FILE], "period": list(latest), "municipios": out}


class Saber11(Source):
    URL = soql("rnvb-vnyh", select="cole_cod_mcpio_ubicacion,avg(punt_global) as g,avg(punt_matematicas) as m,"
               "avg(punt_lectura_critica) as l,avg(punt_ingles) as e,count(*) as n",
               group="cole_cod_mcpio_ubicacion", limit=5000)
    FILE = "saber11_2020_2_por_municipio.csv"
    info = SourceInfo(
        id="saber11",
        title="Saber 11 results by municipality (2020, second semester)",
        publisher="ICFES, via datos.gov.co",
        homepage="https://www.datos.gov.co/d/rnvb-vnyh",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="Average global score (0–500) of the national secondary-school leaving exam, by the municipality "
        "of the student's school. The calendar-A cohort (most of the country) sits it in the second semester.",
        used_for=["Saber 11 lens"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        out = {}
        for r in read_csv(self.raw_dir / self.FILE):
            code = mpio(r.get("cole_cod_mcpio_ubicacion"))
            n = int(num(r.get("n")) or 0)
            if code and n:
                out[code] = {"global": round(num(r.get("g")) or 0, 1), "math": round(num(r.get("m")) or 0, 1),
                             "reading": round(num(r.get("l")) or 0, 1), "english": round(num(r.get("e")) or 0, 1), "n": n}
        print(f"    {len(out)} municipalities")
        return {"vintage": "ICFES Saber 11, 2020-2", "_files": [self.FILE], "municipios": out}


class HealthRegime(Source):
    URL = soql("hn4i-593p", select="codmunicipio,idregimen,sum(numpersonas) as n", group="codmunicipio,idregimen", limit=10000)
    FILE = "afiliados_salud_regimen.csv"
    info = SourceInfo(
        id="health_regime",
        title="Health-system affiliates by municipality and regime (April 2022)",
        publisher="Ministerio de Salud y Protección Social, via datos.gov.co",
        homepage="https://www.datos.gov.co/d/hn4i-593p",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="People affiliated to the contributory regime (those who, or whose family, pay contributions from "
        "formal work or a pension) versus the subsidised regime (paid by the state). The contributory share is a "
        "common proxy for formal employment.",
        used_for=["Formality lens (contributory share)"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        out: dict[str, dict] = {}
        for r in read_csv(self.raw_dir / self.FILE):
            code = mpio(r.get("codmunicipio"))
            reg = (r.get("idregimen") or "").strip().upper()[:1]
            if code and reg:
                d = out.setdefault(code, {"C": 0, "S": 0, "E": 0})
                d[reg] = d.get(reg, 0) + int(num(r.get("n")) or 0)
        res = {c: {"contributory": d["C"], "subsidised": d["S"], "other": d.get("E", 0),
                   "share": round(d["C"] / (d["C"] + d["S"]), 4) if d["C"] + d["S"] else None} for c, d in out.items()}
        print(f"    {len(res)} municipalities")
        return {"vintage": "MinSalud, April 2022", "_files": [self.FILE], "municipios": res}
