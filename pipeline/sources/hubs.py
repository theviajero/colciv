"""Ports (Superintendencia de Transporte tonnage) and airports (Aerocivil passengers + OurAirports positions)."""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ._resource_util import num
from .datos import read_csv, soql

PORT_YEAR = 2025
# Port zones as the Superintendencia reports them, placed at their main terminal (approximate, from the World Port
# Index and the terminals' public locations). Off-map zones (San Andrés) are kept in the totals only.
PORT_ZONES = {
    "CIENAGA": ("Ciénaga (coal terminals)", 11.03, -74.24, "Puerto de Ciénaga (carbón)"),
    "G. MORROSQUILLO": ("Golfo de Morrosquillo (Coveñas)", 9.42, -75.69, "Golfo de Morrosquillo (Coveñas)"),
    "GUAJIRA": ("Puerto Bolívar (La Guajira)", 12.25, -71.96, "Puerto Bolívar (La Guajira)"),
    "CARTAGENA": ("Cartagena", 10.39, -75.52, "Cartagena"),
    "BARRANQUILLA": ("Barranquilla", 10.97, -74.78, "Barranquilla"),
    "BUENAVENTURA": ("Buenaventura", 3.89, -77.07, "Buenaventura"),
    "SANTA MARTA": ("Santa Marta", 11.25, -74.22, "Santa Marta"),
    "TURBO": ("Turbo (Urabá)", 8.09, -76.73, "Turbo (Urabá)"),
    "TUMACO": ("Tumaco", 1.81, -78.76, "Tumaco"),
    "BARRANCABERMEJA": ("Barrancabermeja (river)", 7.07, -73.86, "Barrancabermeja (fluvial)"),
    "Z.P. RIO MAGDALENA": ("Magdalena river ports", 9.24, -74.75, "Puertos del río Magdalena"),
    "SAN ANDRES": ("San Andrés", 12.58, -81.70, "San Andrés"),
}


class Ports(Source):
    URL = soql("5r3g-zv5z", where=f"anno_vigencia='{PORT_YEAR}'", limit=50000)
    FILE = f"trafico_portuario_{PORT_YEAR}.csv"
    info = SourceInfo(
        id="ports",
        title=f"Maritime and river port traffic by port zone ({PORT_YEAR})",
        publisher="Superintendencia de Transporte, via datos.gov.co",
        homepage="https://www.datos.gov.co/d/5r3g-zv5z",
        license="Open data (datos.gov.co, CC BY-SA 4.0)",
        description="Tonnes moved by every port company, summed by port zone: exports, imports, coastal (cabotaje), "
        "river, transshipment and transit. Each zone is drawn at its main terminal.",
        used_for=["Ports on the map", "Commerce advisor"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force)

    def process(self):
        keys = ["exportacion", "importacion", "cabotaje", "fluvial", "transbordo", "transito_internacional"]
        zones: dict[str, dict] = {}
        months = set()
        for r in read_csv(self.raw_dir / self.FILE):
            z = (r.get("zona_portuaria") or "").strip().upper()
            d = zones.setdefault(z, {k: 0.0 for k in keys})
            for k in keys:
                d[k] += num(r.get(k)) or 0
            months.add(r.get("mes_vigencia"))
        out = []
        for z, d in zones.items():
            meta = PORT_ZONES.get(z)
            tons = sum(d.values())
            if not meta or tons <= 0:
                continue
            out.append({"id": z, "name": meta[0], "name_es": meta[3], "lat": meta[1], "lon": meta[2], "tons": round(tons),
                        "exports": round(d["exportacion"]), "imports": round(d["importacion"]),
                        "coastal": round(d["cabotaje"]), "river": round(d["fluvial"]), "transshipment": round(d["transbordo"])})
        out.sort(key=lambda p: -p["tons"])
        for k, p in enumerate(out):
            p["rank"] = k + 1
        missing = sorted(set(zones) - set(PORT_ZONES))
        print(f"    {len(out)} port zones, {len(months)} months of {PORT_YEAR}; unplaced zones: {missing}")
        return {"vintage": f"Supertransporte {PORT_YEAR} ({len(months)} months)", "_files": [self.FILE],
                "year": PORT_YEAR, "months": len(months), "ports": out}


class Airports(Source):
    YEAR = 2025
    PAX_URL = soql("gb6w-ynu4", select="origen,nombre_origen,sum(pasajeros) as p",
                   where=f"a_o='{YEAR}'", group="origen,nombre_origen", limit=5000)
    PAX_FILE = f"aerocivil_pasajeros_origen_{YEAR}.csv"
    POS_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"
    POS_FILE = "ourairports_airports.csv"
    info = SourceInfo(
        id="airports",
        title=f"Airport passengers ({YEAR}) and positions",
        publisher="Aeronáutica Civil de Colombia (origin–destination traffic, via datos.gov.co); OurAirports",
        homepage="https://www.datos.gov.co/d/gb6w-ynu4",
        license="Aerocivil: open data (datos.gov.co); OurAirports: public domain",
        description=f"Passengers boarding commercial flights at each Colombian airport in {YEAR} (all origin–destination "
        "pairs, domestic and international, summed by origin), placed with OurAirports' coordinates by IATA code.",
        used_for=["Airports on the map", "Commerce advisor"],
    )

    def fetch(self, force=False):
        self.download(self.PAX_URL, self.PAX_FILE, force=force)
        self.download(self.POS_URL, self.POS_FILE, force=force)

    def process(self):
        pos = {}
        for r in read_csv(self.raw_dir / self.POS_FILE):
            if r.get("iso_country") == "CO" and r.get("iata_code"):
                pos[r["iata_code"]] = r
        pax: dict[str, float] = {}
        names = {}
        for r in read_csv(self.raw_dir / self.PAX_FILE):
            code = (r.get("origen") or "").strip().upper()
            if code in pos:
                pax[code] = pax.get(code, 0) + (num(r.get("p")) or 0)
                names[code] = r.get("nombre_origen")
        out = []
        for code, p in pax.items():
            a = pos[code]
            if p < 50_000:
                continue
            out.append({"id": code, "name": a["name"], "city": a.get("municipality") or names.get(code),
                        "lat": num(a["latitude_deg"]), "lon": num(a["longitude_deg"]), "passengers": round(p),
                        "type": a.get("type")})
        out.sort(key=lambda a: -a["passengers"])
        print(f"    {len(out)} airports with ≥ 50,000 boarding passengers")
        return {"vintage": f"Aerocivil {self.YEAR}", "_files": [self.PAX_FILE, self.POS_FILE], "year": self.YEAR, "airports": out}
