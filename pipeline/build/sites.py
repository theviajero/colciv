"""Sites on the map: resources.json (power, oil, mines), infrastructure.json (roads, rail, ports, airports) and
wonders.json (UNESCO World Heritage, the largest national parks, curated landmarks).

Rules that pick sites are published in the files (`rules`, type `description`) so the UI can quote them.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .economy import METRO_AREAS

REQUIRES = ["_world", "boundaries", "divipola", "natural_earth", "natural_earth_roads", "ports", "airports",
            "power_plants", "oil_fields", "mining", "runap", "cities.json"]
PRODUCES = ["resources.json", "infrastructure.json", "wonders.json"]

SAMPLE_KM = 3.0
SITE_RINGS = 2


def es(d: dict, **kw) -> dict:
    d["i18n"] = {"es": kw}
    return d


# ------------------------------------------------------------------ placement


class Locator:
    def __init__(self, world, grid, proj, bounds):
        self.grid, self.proj = grid, proj
        self.owner, self.county, self.geoids = world["owner"], world["county"], world["counties"]
        abbr_of = {s["fips"]: s["abbr"] for s in bounds["states"]}
        self.abbrs = [abbr_of.get(f) for f in world["states"]]
        city_ids = {c["id"] for c in json.loads((WEB_DATA / "cities.json").read_text())}
        self.cbsa_of = {m: core for core, (_, ms) in METRO_AREAS.items() for m in ms}
        for cid in city_ids:
            self.cbsa_of.setdefault(cid, cid)
        self.city_ids = city_ids

    def land_cell(self, x, y, rings=SITE_RINGS) -> int:
        grid, owner = self.grid, self.owner
        cell = grid.cell_at(x, y)
        if cell < 0:
            return -1
        if owner[cell] >= 0:
            return cell
        seen, frontier = {cell}, [cell]
        for _ in range(rings):
            ring = list(dict.fromkeys(n for c in frontier for n in grid.neighbours(c) if n not in seen))
            seen.update(ring)
            land = [n for n in ring if owner[n] >= 0]
            if land:
                return min(land, key=lambda n: math.dist(grid.center(*grid.col_row(n)), (x, y)))
            frontier = ring
        return -1

    def place(self, lon, lat, rings=SITE_RINGS) -> dict | None:
        if lon is None or lat is None:
            return None
        x, y = self.proj(lon, lat)
        cell = self.land_cell(x, y, rings)
        if cell < 0:
            return None
        ci = self.county[cell]
        geoid = self.geoids[ci] if ci >= 0 else None
        cbsa = self.cbsa_of.get(geoid) if geoid else None
        return {"x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid,
                "cbsa": cbsa if cbsa in self.city_ids else None, "state": self.abbrs[self.owner[cell]]}


# ------------------------------------------------------------------ resources

RES_TYPES = [
    es({"id": "hydro", "name": "Hydro plant", "category": "energy", "emoji": "💧", "icon": "r-hydro", "color": "#5aa9e6", "unit": "MW",
        "description": "Hydroelectric plants of 100 MW or more (WRI Global Power Plant Database v1.3, plus Hidroituango). "
        "Hydro supplies about two-thirds of Colombia's electricity.", "source": "power_plants"},
       name="Central hidroeléctrica", description="Centrales hidroeléctricas de 100 MW o más (WRI Global Power Plant "
       "Database v1.3, más Hidroituango). El agua genera cerca de dos tercios de la electricidad de Colombia."),
    es({"id": "gas_plant", "name": "Gas plant", "category": "energy", "emoji": "🔥", "icon": "r-gas_plant", "color": "#e8913a", "unit": "MW",
        "description": "Natural-gas power plants of 100 MW or more (WRI GPPD v1.3).", "source": "power_plants"},
       name="Termoeléctrica a gas", description="Termoeléctricas a gas natural de 100 MW o más (WRI GPPD v1.3)."),
    es({"id": "coal_plant", "name": "Coal plant", "category": "energy", "emoji": "🏭", "icon": "r-coal_plant", "color": "#8a8a8a", "unit": "MW",
        "description": "Coal power plants of 100 MW or more (WRI GPPD v1.3).", "source": "power_plants"},
       name="Termoeléctrica a carbón", description="Termoeléctricas a carbón de 100 MW o más (WRI GPPD v1.3)."),
    es({"id": "solar", "name": "Solar project", "category": "energy", "emoji": "☀️", "icon": "r-solar", "color": "#f2c94c", "unit": "MW",
        "description": "Solar projects of 9 MW or more registered with UPME (FNCER) with an estimated start date, placed at "
        "their municipality's seat. A registration is not proof of operation: some projects are delayed or cancelled.",
        "source": "power_plants"},
       name="Proyecto solar", description="Proyectos solares de 9 MW o más registrados en la UPME (FNCER) con fecha estimada de "
       "entrada, ubicados en la cabecera de su municipio. Un registro no prueba que opere: algunos están retrasados o cancelados."),
    es({"id": "wind", "name": "Wind project", "category": "energy", "emoji": "🌬️", "icon": "r-wind", "color": "#a8e0e8", "unit": "MW",
        "description": "Wind projects registered with UPME (FNCER) with an estimated start date, placed at their "
        "municipality's seat (La Guajira). Most of La Guajira's registered wind capacity has not been built yet.",
        "source": "power_plants"},
       name="Proyecto eólico", description="Proyectos eólicos registrados en la UPME (FNCER) con fecha estimada de entrada, "
       "ubicados en la cabecera de su municipio (La Guajira). La mayor parte de la capacidad eólica registrada en La Guajira aún no se ha construido."),
    es({"id": "oil", "name": "Oil field", "category": "energy", "emoji": "🛢️", "icon": "r-oil", "color": "#3a3a3a", "unit": "barrels / day",
        "description": "Oil fields producing 1,000 barrels a day or more on average (ANH fiscalised production, 2025). "
        "Fields in the same hex are summed.", "source": "oil_fields"},
       name="Campo petrolero", unit="barriles / día", description="Campos que producen en promedio 1.000 barriles diarios o más "
       "(producción fiscalizada ANH, 2025). Los campos de un mismo hexágono se suman."),
    es({"id": "coal_mine", "name": "Coal mine", "category": "mineral", "emoji": "⛏️", "icon": "r-coal_mine", "color": "#555555", "unit": "tonnes / year",
        "description": "Municipalities that paid royalties on 100,000 tonnes of coal or more in 2025 (ANM), placed at the seat.", "source": "mining"},
       name="Mina de carbón", unit="toneladas / año", description="Municipios que pagaron regalías por 100.000 toneladas de carbón o más en 2025 (ANM), en la cabecera."),
    es({"id": "gold", "name": "Gold", "category": "mineral", "emoji": "🥇", "icon": "r-gold", "color": "#f2c94c", "unit": "kg / year",
        "description": "Municipalities that paid royalties on 200 kg of gold or more in 2025 (ANM). Much of Colombia's gold is "
        "mined informally or illegally and is not counted.", "source": "mining"},
       name="Oro", unit="kg / año", description="Municipios que pagaron regalías por 200 kg de oro o más en 2025 (ANM). Buena parte "
       "del oro colombiano se extrae de manera informal o ilegal y no se cuenta."),
    es({"id": "emerald", "name": "Emeralds", "category": "mineral", "emoji": "💎", "icon": "r-emerald", "color": "#2ecc71", "unit": "carats / year",
        "description": "Municipalities that paid royalties on emeralds in 2025 (ANM): the Boyacá emerald belt.", "source": "mining"},
       name="Esmeraldas", unit="quilates / año", description="Municipios que pagaron regalías por esmeraldas en 2025 (ANM): el cinturón esmeraldífero de Boyacá."),
    es({"id": "nickel", "name": "Nickel", "category": "mineral", "emoji": "🔩", "icon": "r-iron", "color": "#9aa7b0", "unit": "tonnes / year",
        "description": "Municipalities that paid royalties on nickel in 2025 (ANM): Cerro Matoso, Córdoba.", "source": "mining"},
       name="Níquel", unit="toneladas / año", description="Municipios que pagaron regalías por níquel en 2025 (ANM): Cerro Matoso, Córdoba."),
    es({"id": "platinum", "name": "Platinum", "category": "mineral", "emoji": "⚪", "icon": "r-platinum", "color": "#d9d9e0", "unit": "kg / year",
        "description": "Municipalities that paid royalties on 5 kg of platinum or more in 2025 (ANM): the Chocó rivers.", "source": "mining"},
       name="Platino", unit="kg / año", description="Municipios que pagaron regalías por 5 kg de platino o más en 2025 (ANM): los ríos del Chocó."),
]


def build_resources(loc: Locator, divi: dict):
    pp = load_interim("power_plants")
    oil = load_interim("oil_fields")
    mining = load_interim("mining")
    items = []

    def add(type_, name, lon, lat, value, detail, rings=SITE_RINGS):
        at = loc.place(lon, lat, rings)
        if at:
            items.append({"type": type_, "name": name, **{k: at[k] for k in ("x", "y", "cell")},
                          "value": value, "detail": detail, "state": at["state"], "cbsa": at["cbsa"]})

    for p in pp["plants"]:
        if (p.get("mw") or 0) >= 100 and p["fuel"] in ("hydro", "gas_plant", "coal_plant"):
            add(p["fuel"], p["name"], p["lon"], p["lat"], round(p["mw"]), p.get("detail"))
    for p in pp["renewables"]:
        d = divi.get(p.get("municipio") or "") or {}
        if (p.get("date") or "9999") >= "2100":
            continue  # no estimated start date (UPME writes 2999)
        if (p["fuel"] == "wind" or (p.get("mw") or 0) >= 9) and d.get("lon") is not None:
            add(p["fuel"], p["name"].title(), d["lon"], d["lat"], round(p["mw"] or 0, 1), p.get("date") or None)
    days = 30.4 * max(1, oil["months"])
    by_cell: dict[int, dict] = {}
    for f in oil["fields"]:
        at = loc.place(f["lon"], f["lat"])
        if not at:
            continue
        d = by_cell.setdefault(at["cell"], {"at": at, "bbl": 0, "names": []})
        d["bbl"] += f["bbl"] / days
        d["names"].append((f["bbl"], f["name"], ", ".join(f["operators"])))
    for d in by_cell.values():
        if d["bbl"] < 1000:
            continue
        d["names"].sort(reverse=True)
        top = d["names"][0]
        more = f" + {len(d['names']) - 1}" if len(d["names"]) > 1 else ""
        at = d["at"]
        items.append({"type": "oil", "name": top[1] + more, "x": at["x"], "y": at["y"], "cell": at["cell"],
                      "value": round(d["bbl"]), "detail": top[2] or None, "state": at["state"], "cbsa": at["cbsa"]})
    thresholds = {"coal": ("coal_mine", 100_000, 1), "gold": ("gold", 200_000, 1e-3), "emerald": ("emerald", 1, 1),
                  "nickel": ("nickel", 1, 0.00045359237), "platinum": ("platinum", 5_000, 1e-3)}
    for code, minerals in mining["municipios"].items():
        d = divi.get(code) or {}
        for kind, (t, min_vol, factor) in thresholds.items():
            m = minerals.get(kind)
            if m and m["volume"] >= min_vol and d.get("lon") is not None:
                add(t, d.get("name", code).title(), d["lon"], d["lat"], round(m["volume"] * factor), None)
    items.sort(key=lambda it: (it["type"], -(it["value"] or 0)))
    national = {t["id"]: {"count": 0, "value": 0, "unit": t["unit"]} for t in RES_TYPES}
    states: dict[str, dict] = {}
    for it in items:
        national[it["type"]]["count"] += 1
        national[it["type"]]["value"] += it["value"] or 0
        s = states.setdefault(it["state"], {}).setdefault(it["type"], {"count": 0, "value": 0, "unit": national[it["type"]]["unit"]})
        s["count"] += 1
        s["value"] += it["value"] or 0
    write_web("resources.json", {
        "types": RES_TYPES, "items": items,
        "summary": {"note": "Totals of the mapped sites only (each type's threshold applies).",
                    "i18n": {"es": {"note": "Totales solo de los sitios del mapa (aplica el umbral de cada tipo)."}},
                    "national": national, "states": states},
    })
    return Counter(it["type"] for it in items)


# ------------------------------------------------------------------ roads, rail, ports, airports


def _axial(grid, cell):
    col, row = grid.col_row(cell)
    return col - (row - (row & 1)) // 2, row


def _from_axial(grid, q, r):
    col = q + (r - (r & 1)) // 2
    return grid.index(col, r) if 0 <= col < grid.cols and 0 <= r < grid.rows else -1


def hex_walk(grid, a, b):
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    n = (abs(q1 - q2) + abs(r1 - r2) + abs((q1 + r1) - (q2 + r2))) // 2
    if n <= 1:
        return [a, b] if a != b else [a]
    out = []
    for i in range(n + 1):
        t = i / n
        x, z = q1 + (q2 - q1) * t + 1e-6, r1 + (r2 - r1) * t + 1e-6
        y = -x - z
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy <= dz:
            rz = -rx - ry
        c = _from_axial(grid, rx, rz)
        if c >= 0 and (not out or out[-1] != c):
            out.append(c)
    return out


def sample_cells(grid, pts, keep=None):
    runs, run = [], []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / SAMPLE_KM))
        for i in range(steps + 1):
            t = i / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            if keep is not None and not keep(x, y):
                if len(run) > 1:
                    runs.append(run)
                run = []
                continue
            c = grid.cell_at(x, y)
            if c >= 0 and (not run or run[-1] != c):
                run.append(c)
    if len(run) > 1:
        runs.append(run)
    return runs


def links_of(grid, run):
    full = [run[0]]
    for a, b in zip(run, run[1:]):
        full += hex_walk(grid, a, b)[1:]
    out = []
    for c in full:
        while len(out) >= 2 and c in grid.neighbours(out[-2]):
            out.pop()
        if not out or out[-1] != c:
            out.append(c)
    return [(u, v) if u < v else (v, u) for u, v in zip(out, out[1:]) if u != v]


def build_infrastructure(loc: Locator, world, grid, proj):
    owner = world["owner"]
    ne = load_interim("natural_earth_roads")
    foreign = load_interim("natural_earth")["countries"]
    fidx = ShapeIndex([Shape([[proj(lon, lat) for lon, lat in r] for r in c["rings"]]) for c in foreign], cell_km=100)
    keep = lambda x, y: fidx.locate(x, y) < 0  # noqa: E731

    cls_of = {}
    for f in ne["roads"]:
        major = f["type"] == "Major Highway" or (f["scalerank"] is not None and f["scalerank"] <= 5)
        cls = 0 if major else 1
        if f["type"] not in ("Major Highway", "Secondary Highway", "Road") or (f["scalerank"] or 99) > 8:
            continue
        for line in f["lines"]:
            for run in sample_cells(grid, [proj(lon, lat) for lon, lat in line], keep):
                for a, b in links_of(grid, run):
                    if owner[a] < 0 or owner[b] < 0:
                        continue
                    cls_of[(a, b)] = min(cls, cls_of.get((a, b), 9))
    roads = [[a, b, c, None] for (a, b), c in sorted(cls_of.items())]
    tier_of = {}
    for f in ne["rail"]:
        for line in f["lines"]:
            for run in sample_cells(grid, [proj(lon, lat) for lon, lat in line], keep):
                for a, b in links_of(grid, run):
                    if owner[a] >= 0 and owner[b] >= 0:
                        tier_of[(a, b)] = 0
    rail = [[a, b, t] for (a, b), t in sorted(tier_of.items())]

    ports_src = load_interim_payload("ports")
    ports = []
    for p in ports_src["data"]["ports"]:
        at = loc.place(p["lon"], p["lat"], 3)
        if not at:
            continue
        ports.append({"id": p["id"], "name": p["name"], "type": "inland" if p["river"] > p["tons"] / 2 else "coastal",
                      "rank": p["rank"], "tons": p["tons"], "exports": p["exports"], "imports": p["imports"],
                      "domestic": p["coastal"] + p["river"], "foreign": p["exports"] + p["imports"],
                      "year": ports_src["data"]["year"], **at, "i18n": {"es": {"name": p["name_es"]}}})
    air_src = load_interim_payload("airports")
    airports = []
    for a in air_src["data"]["airports"]:
        at = loc.place(a["lon"], a["lat"])
        if not at:
            continue
        pax = a["passengers"]
        hub = "L" if pax >= 5e6 else "M" if pax >= 1e6 else "S" if pax >= 2.5e5 else "N"
        airports.append({"id": a["id"], "name": a["name"], "city": a["city"], "hub": hub, "enplanements": pax,
                         "enplanements_prev": None, "cargo_lbs": None, "year": air_src["data"]["year"], **at})
    write_web("infrastructure.json", {
        "version": 1,
        "vintage": {"roads": "Natural Earth v5.1.2 (1:10m)", "rail": "Natural Earth v5.1.2 (1:10m)",
                    "ports": ports_src["vintage"], "airports": air_src["vintage"],
                    "i18n": {"es": {"ports": ports_src["vintage"].replace("months", "meses")}}},
        "sources": ["natural_earth_roads", "ports", "airports"],
        "rules": es({"roads": "Natural Earth 1:10m roads in Colombia, sampled every 3 km and snapped to hex-centre links. "
                     "Class 0: major highways (the trunk network); class 1: secondary highways and roads.",
                     "rail": "Natural Earth 1:10m railways in Colombia (the Atlantic line and the Cerrejón coal railway); "
                     "most of the network is out of service.",
                     "ports": "Port zones of the Superintendencia de Transporte ranked by total tonnes moved, drawn at their main terminal.",
                     "airports": "Airports with 50,000 or more boarding passengers (Aerocivil): large ≥ 5 million, "
                     "medium ≥ 1 million, small ≥ 250,000."},
                    roads="Vías de Natural Earth 1:10m en Colombia, muestreadas cada 3 km y ajustadas a enlaces entre centros "
                    "de hexágonos. Clase 0: troncales principales; clase 1: vías secundarias.",
                    rail="Vías férreas de Natural Earth 1:10m en Colombia (la línea del Atlántico y el ferrocarril del "
                    "Cerrejón); buena parte de la red está fuera de servicio.",
                    ports="Zonas portuarias de la Superintendencia de Transporte por toneladas movilizadas, dibujadas en su terminal principal.",
                    airports="Aeropuertos con 50.000 o más pasajeros embarcados (Aerocivil): grandes ≥ 5 millones, "
                    "medianos ≥ 1 millón, pequeños ≥ 250.000."),
        "road_classes": [es({"id": "major", "name": "Trunk road"}, name="Troncal"),
                         es({"id": "secondary", "name": "Secondary road"}, name="Vía secundaria")],
        "rail_tiers": [es({"id": "main", "name": "Railway"}, name="Ferrocarril")],
        "hubs": es({"L": "Large airport", "M": "Medium airport", "S": "Small airport", "N": "Regional airport"},
                   L="Aeropuerto grande", M="Aeropuerto mediano", S="Aeropuerto pequeño", N="Aeropuerto regional"),
        "roads": roads, "rail": rail, "ports": ports, "airports": airports,
    })
    return len(roads), len(rail), len(ports), len(airports)


# ------------------------------------------------------------------ wonders

UNESCO = [  # (id, English name, Spanish name, kind, lon, lat, year)
    ("unesco-285", "Port, Fortresses and Group of Monuments, Cartagena", "Puerto, fortalezas y conjunto monumental de Cartagena", "landmark", -75.551, 10.423, 1984),
    ("unesco-711", "Los Katíos National Park", "Parque Nacional Natural Los Katíos", "natural", -77.15, 7.85, 1994),
    ("unesco-742", "Historic Centre of Santa Cruz de Mompox", "Centro histórico de Santa Cruz de Mompox", "landmark", -74.427, 9.239, 1995),
    ("unesco-743", "National Archeological Park of Tierradentro", "Parque Arqueológico Nacional de Tierradentro", "landmark", -76.022, 2.584, 1995),
    ("unesco-744", "San Agustín Archaeological Park", "Parque Arqueológico de San Agustín", "landmark", -76.288, 1.884, 1995),
    ("unesco-1121", "Coffee Cultural Landscape of Colombia", "Paisaje Cultural Cafetero de Colombia", "landmark", -75.68, 4.85, 2011),
    ("unesco-1174", "Chiribiquete National Park, the Maloca of the Jaguar", "Parque Nacional Chiribiquete, la maloca del jaguar", "natural", -72.9, 0.85, 2018),
]
LANDMARKS = [  # curated: (id, English, Spanish, lon, lat, note)
    ("lm-salt-cathedral", "Salt Cathedral of Zipaquirá", "Catedral de Sal de Zipaquirá", -74.013, 5.019),
    ("lm-lajas", "Las Lajas Sanctuary", "Santuario de Las Lajas", -77.586, 0.805),
    ("lm-ciudad-perdida", "Ciudad Perdida (Teyuna)", "Ciudad Perdida (Teyuna)", -73.925, 11.038),
    ("lm-penol", "El Peñol de Guatapé", "Piedra del Peñol", -75.178, 6.221),
    ("lm-cano-cristales", "Caño Cristales", "Caño Cristales", -73.79, 2.26),
    ("lm-monserrate", "Monserrate", "Monserrate", -74.056, 4.606),
    ("lm-villa-de-leyva", "Villa de Leyva", "Villa de Leyva", -73.525, 5.633),
]
N_PARKS = 10


def build_wonders(loc: Locator, grid, proj):
    runap = load_interim("runap")["areas"]
    owner = grid and loc.owner
    wonders = []
    for k, (wid, en, sp, kind, lon, lat, year) in enumerate(UNESCO):
        at = loc.place(lon, lat)
        if not at:
            continue
        wonders.append({"id": wid, "name": en, "short": en.split(",")[0], "kind": kind, "rule": "unesco", "rank": k + 1,
                        "metrics": {"inscribed": year}, **at, "cells": None, "curated": False,
                        "i18n": {"es": {"name": sp, "short": sp.split(" de ")[0] if len(sp) > 40 else sp}}})
    parks = sorted((a for a in runap if a["category"] == "Parque Nacional Natural"), key=lambda a: -(a["area_ha"] or 0))
    taken_names = {w["name"].lower() for w in wonders}
    rank = 0
    for a in parks:
        if rank >= N_PARKS:
            break
        shapes = [Shape([[proj(lon, lat) for lon, lat in r] for r in a["rings"]])]
        cells = [i for i in range(grid.size) if owner[i] >= 0 and shapes[0].contains(*grid.center(*grid.col_row(i)))]
        if not cells:
            continue
        cx = sum(grid.center(*grid.col_row(i))[0] for i in cells) / len(cells)
        cy = sum(grid.center(*grid.col_row(i))[1] for i in cells) / len(cells)
        cell = min(cells, key=lambda i: math.dist(grid.center(*grid.col_row(i)), (cx, cy)))
        ci = loc.county[cell]
        geoid = loc.geoids[ci] if ci >= 0 else None
        name = a["name"]
        en = f"{name} National Park"
        sp = f"Parque Nacional Natural {name}"
        if any(name.lower() in t for t in taken_names):
            continue
        rank += 1
        wonders.append({"id": f"pnn-{rank}", "name": en, "short": name, "kind": "natural", "rule": "national_park",
                        "rank": rank, "metrics": {"area_km2": round((a["area_ha"] or 0) / 100), "visits": None, "year": None},
                        "x": round(cx, 1), "y": round(cy, 1), "cell": cell, "cells": sorted(cells), "county": geoid,
                        "cbsa": None, "state": loc.abbrs[owner[cell]], "curated": False, "i18n": {"es": {"name": sp}}})
    for k, (wid, en, sp, lon, lat) in enumerate(sorted(LANDMARKS, key=lambda t: t[1])):
        at = loc.place(lon, lat)
        if at:
            wonders.append({"id": wid, "name": en, "short": en, "kind": "landmark", "rule": "landmark", "rank": k + 1,
                            "metrics": {}, **at, "cells": None, "curated": True, "i18n": {"es": {"name": sp, "short": sp}}})
    write_web("wonders.json", {
        "version": 1, "vintage": {"unesco": "UNESCO World Heritage List", "parks": "RUNAP (latest)"},
        "sources": ["runap"],
        "rules": [
            es({"id": "unesco", "kind": "landmark", "kinds": ["landmark", "natural"],
                "text": "Every UNESCO World Heritage site in mainland Colombia (Malpelo is an ocean island off the map)."},
               text="Todos los sitios Patrimonio de la Humanidad de la UNESCO en la Colombia continental (Malpelo es una isla oceánica fuera del mapa)."),
            es({"id": "national_park", "kind": "natural", "kinds": ["natural"],
                "text": f"The {N_PARKS} largest Parques Nacionales Naturales by area (RUNAP), not already listed by UNESCO. "
                "Their hexes are drawn as protected land."},
               text=f"Los {N_PARKS} Parques Nacionales Naturales más extensos (RUNAP) que no están ya en la lista de la UNESCO. "
               "Sus hexágonos se dibujan como tierra protegida."),
            es({"id": "landmark", "kind": "landmark", "curated": True,
                "text": "Hand-picked by this project: famous places that no data rule above selects. Listed alphabetically."},
               text="Elegidos a mano por este proyecto: lugares famosos que ninguna regla de datos anterior selecciona. En orden alfabético."),
        ],
        "national": {"park_visits": None, "park_visits_year": None, "r1_universities": None},
        "wonders": wonders,
    })
    return len(wonders)


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("boundaries")
    divi = load_interim("divipola")["municipios"]
    grid, proj = HexGrid(**world["grid"]), MapProjection(**world["projection"])
    loc = Locator(world, grid, proj, bounds)
    res = build_resources(loc, divi)
    nroads, nrail, nports, nair = build_infrastructure(loc, world, grid, proj)
    nw = build_wonders(loc, grid, proj)
    print(f"    resources {dict(res)}; {nroads} road links, {nrail} rail links, {nports} ports, {nair} airports; {nw} wonders")
