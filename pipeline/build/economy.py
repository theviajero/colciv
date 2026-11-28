"""Cities, departments and the nation, with their yields (cities.json, states.json, nation.json).

Cities
  * the legally constituted metropolitan areas (Ley 1625 de 2013) are one city each, summed over their member
    municipalities (METRO_AREAS below);
  * every other municipality whose urban seat (cabecera) has at least MIN_URBAN people is a city of its own.
  A city sits at its core municipality's seat (DIVIPOLA coordinates) and gets one land hex for its banner.

Yields (game names for real figures; see YIELDS):
  Food = primary-sector value added, Production = secondary, Gold = total value added, Science = higher-education
  students, Commerce (the 5th slot, key "culture") = tertiary value added. Money is current Colombian pesos.
"""

from __future__ import annotations

import math

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "boundaries", "dane_population", "dane_value_added", "divipola", "dane_poverty", "snies", "internet"]
PRODUCES = ["cities.json", "states.json", "nation.json", "_economy"]
OPTIONAL = ["snies", "internet"]

MIN_URBAN = 30_000
CAPITAL = "11001"
# Metropolitan areas constituted under Ley 1625 de 2013 (and earlier laws), core municipality first.
METRO_AREAS = {
    "05001": ("Valle de Aburrá", ["05001", "05088", "05360", "05266", "05631", "05129", "05380", "05212", "05308", "05079"]),
    "08001": ("Barranquilla", ["08001", "08758", "08433", "08573", "08296"]),
    "68001": ("Bucaramanga", ["68001", "68276", "68307", "68547"]),
    "54001": ("Cúcuta", ["54001", "54874", "54405", "54261", "54673", "54553"]),
    "66001": ("Centro Occidente", ["66001", "66170", "66400"]),
    "20001": ("Valledupar", ["20001", "20013", "20621", "20443", "20750"]),
}
SHORT_NAME = {"11001": "Bogotá", "05001": "Medellín", "08001": "Barranquilla", "13001": "Cartagena",
              "76001": "Cali", "47001": "Santa Marta", "68001": "Bucaramanga", "54001": "Cúcuta"}

YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "usd",
     "description": "Value added of primary activities: agriculture, livestock, forestry, fishing and mining "
     "(DANE municipal value added, current pesos). Oil and coal towns score high here too.",
     "i18n": {"es": {"label": "Alimento", "description": "Valor agregado de las actividades primarias: agricultura, "
                     "ganadería, silvicultura, pesca y minería (valor agregado municipal del DANE, pesos corrientes). "
                     "Los municipios petroleros y carboneros también puntúan alto aquí."}}},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Production", "color": "#d9823b", "unit": "usd",
     "description": "Value added of secondary activities: manufacturing, construction, and electricity, gas and "
     "water (DANE municipal value added, current pesos).",
     "i18n": {"es": {"label": "Producción", "description": "Valor agregado de las actividades secundarias: industria "
                     "manufacturera, construcción y electricidad, gas y agua (valor agregado municipal del DANE, pesos corrientes)."}}},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Gold", "color": "#f2c94c", "unit": "usd",
     "description": "Total gross value added per year in current pesos (DANE's municipal value added, the closest "
     "municipal figure to GDP; it excludes taxes on products). A city's value is the sum of its municipalities.",
     "i18n": {"es": {"label": "Oro", "description": "Valor agregado bruto total por año en pesos corrientes (valor "
                     "agregado municipal del DANE, la cifra municipal más cercana al PIB; no incluye los impuestos sobre "
                     "los productos). El valor de una ciudad es la suma de sus municipios."}}},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Science", "color": "#4fa3e0", "unit": "students",
     "description": "Students enrolled in higher education (technical, technological, university and postgraduate), "
     "counted where the programme is taught (SNIES, Ministry of Education).",
     "i18n": {"es": {"label": "Ciencia", "unit": "estudiantes", "description": "Estudiantes matriculados en educación "
                     "superior (técnica, tecnológica, universitaria y posgrado), contados donde se dicta el programa "
                     "(SNIES, Ministerio de Educación)."}}},
    {"key": "culture", "icon": "y-commerce", "emoji": "🏪", "label": "Commerce", "color": "#b07ce0", "unit": "usd",
     "description": "Value added of tertiary activities: commerce, transport, hotels and restaurants, finance, real "
     "estate, public administration, education, health and other services (DANE, current pesos).",
     "i18n": {"es": {"label": "Comercio", "description": "Valor agregado de las actividades terciarias: comercio, "
                     "transporte, hoteles y restaurantes, finanzas, inmobiliarias, administración pública, educación, "
                     "salud y otros servicios (DANE, pesos corrientes)."}}},
]
GROUP_OF = {"food": "primary", "production": "secondary", "gold": "total", "culture": "tertiary"}


def econ_profile(codes: list[str], *, pops: dict, y0: int, y1: int, year: int, va: dict, va_year: int,
                 pov: dict, students: dict | None = None, internet: dict | None = None) -> dict:
    """Sum the municipal figures of `codes` into an economic profile: the same one a city, a department, the nation
    or an inset (San Andrés) gets. All figures come from the interim data: pops = dane_population "municipios",
    va = dane_value_added (with "groups" and "year"), pov = dane_poverty ("ipm"/"nbi" per geoid), students = snies
    "municipios" or None, internet = the internet interim or None. Money is current Colombian pesos; IPM/NBI are
    2018 figures weighted by 2018 population.
    """
    def pop(code, y=year, part="total"):
        return (pops.get(code, {}).get(part) or {}).get(str(y))

    P = sum(pop(c) or 0 for c in codes) or None
    P0 = sum(pop(c, y0) or 0 for c in codes) or None
    urban = sum(pop(c, year, "urban") or 0 for c in codes)
    g = {k: 0 for k in ("primary", "secondary", "tertiary", "total")}
    has_va = False
    for c in codes:
        rec = va["groups"].get(c)
        if rec:
            has_va = True
            for k in g:
                g[k] += rec.get(k) or 0
    yields = {}
    for y in YIELDS:
        if y["key"] == "science":
            yields["science"] = sum(students.get(c, 0) for c in codes) if students else None
        else:
            yields[y["key"]] = g[GROUP_OF[y["key"]]] if has_va else None
    wsum = lambda d: (sum((d.get(c) or 0) * (pop(c, 2018) or 0) for c in codes if d.get(c) is not None)  # noqa: E731
                      / max(1, sum(pop(c, 2018) or 0 for c in codes if d.get(c) is not None))) if any(d.get(c) is not None for c in codes) else None
    out = {
        "population": P, "urban_share": round(urban / P, 4) if P else None,
        "yields": yields, "gdp": g["total"] if has_va else None, "gdp_year": va_year,
        "gdp_by_sector": {k: g[k] for k in ("primary", "secondary", "tertiary")} if has_va else None,
        "gdp_per_capita": round(g["total"] / P) if has_va and P else None,
        "growth": round(P / P0 - 1, 4) if P and P0 else None, "growth_years": [y0, year],
        "ipm": round(wsum(pov["ipm"]), 4) if wsum(pov["ipm"]) is not None else None,
        "nbi": round(wsum(pov["nbi"]), 4) if wsum(pov["nbi"]) is not None else None,
        "pop_series": {str(y): sum(pop(c, y) or 0 for c in codes) for y in range(y0, y1 + 1)},
    }
    if internet:
        acc = sum((internet["municipios"].get(c) or {}).get("accesses") or 0 for c in codes)
        out["internet"] = round(acc / P, 4) if P and acc else None
    return out


def _opt(name):
    try:
        return load_interim(name)
    except FileNotFoundError:
        return None


def ring_cells(grid: HexGrid, start: int, rings: int):
    seen, frontier = {start}, [start]
    yield start
    for _ in range(rings):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield n
        frontier = nxt


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("boundaries")
    popd = load_interim("dane_population")
    va = load_interim("dane_value_added")
    divi = load_interim("divipola")["municipios"]
    pov = load_interim("dane_poverty")
    snies = _opt("snies")
    internet = _opt("internet")

    grid, proj = HexGrid(**world["grid"]), MapProjection(**world["projection"])
    owner, county = world["owner"], world["county"]
    state_fips = world["states"]
    geoids = world["counties"]
    y0, y1 = popd["years"]
    year = min(y1, 2025)  # the "turn": the latest full year of the projections that is not in the future
    va_year = va["year"]

    muni_names = {c["geoid"]: c["name"] for c in bounds["counties"]}
    pops = popd["municipios"]

    def pop(code, y=year, part="total"):
        return (pops.get(code, {}).get(part) or {}).get(str(y))

    students = (snies or {}).get("municipios", {})

    def econ(codes: list[str]) -> dict:
        return econ_profile(codes, pops=pops, y0=y0, y1=y1, year=year, va=va, va_year=va_year, pov=pov,
                            students=students or None, internet=internet)

    # --- cities -------------------------------------------------------------------------------------------------
    in_metro = {m for _, (_, ms) in METRO_AREAS.items() for m in ms}
    groups: list[tuple[str, str, list[str], bool]] = []  # (core, name, members, metro)
    for core, (aname, members) in METRO_AREAS.items():
        groups.append((core, aname, [m for m in members if m in pops], True))
    for code in pops:
        if code in in_metro or code[:2] == "88":
            continue
        if (pop(code, year, "urban") or 0) >= MIN_URBAN:
            groups.append((code, muni_names.get(code) or popd["names"].get(code, code), [code], False))

    state_index = {f: k for k, f in enumerate(state_fips)}
    cells_by_county: dict[int, list[int]] = {}
    for i, k in enumerate(county):
        if k >= 0 and owner[i] >= 0:
            cells_by_county.setdefault(k, []).append(i)
    county_index = {g: k for k, g in enumerate(geoids)}

    cities = []
    for core, aname, members, metro in groups:
        e = econ(members)
        d = divi.get(core) or {}
        if d.get("lon") is None:
            continue
        x, y = proj(d["lon"], d["lat"])
        name = SHORT_NAME.get(core) or muni_names.get(core) or aname
        dept = core[:2]
        full = (f"Área Metropolitana de {aname}" if metro else name) + f", {bounds_name(bounds, dept)}"
        footprint = sorted({i for m in members for i in cells_by_county.get(county_index.get(m, -1), [])})
        cities.append({
            "id": core, "name": name, "full": full,
            "states": sorted({next((s["abbr"] for s in bounds["states"] if s["fips"] == m[:2]), m[:2]) for m in members}),
            "metro": metro, "capital": core == CAPITAL, "x": round(x, 1), "y": round(y, 1), "cell": None,
            "counties": sorted(members), "footprint": footprint, **e,
            "i18n": {"en": {"full": (f"{aname} Metropolitan Area" if metro else name) + f", {bounds_name(bounds, dept)}"}},
        })
    cities.sort(key=lambda c: -(c["population"] or 0))

    # Banner cells: the hex under the seat, snapped to the nearest Colombian land hex, unique where possible.
    taken = set()
    for c in cities:
        start = grid.cell_at(c["x"], c["y"])
        best = None
        for i in ring_cells(grid, max(0, start), 6):
            if owner[i] < 0:
                continue
            cx, cy = grid.center(*grid.col_row(i))
            score = (i in taken, math.hypot(cx - c["x"], cy - c["y"]))
            if best is None or score < best[0]:
                best = (score, i)
            if best[0][0] is False and best[0][1] < grid.radius:
                break
        c["cell"] = best[1] if best else None
        if c["cell"] is not None:
            taken.add(c["cell"])
            if c["cell"] not in c["footprint"]:
                c["footprint"] = sorted(c["footprint"] + [c["cell"]])

    rank_keys = ["population", "gdp", "gdp_per_capita", "growth"] + [y["key"] for y in YIELDS]

    def ranks(rows):
        val = lambda r, k: r["yields"].get(k) if k in {y["key"] for y in YIELDS} else r.get(k)  # noqa: E731
        for k in rank_keys:
            order = sorted([r for r in rows if val(r, k) is not None], key=lambda r: (-val(r, k), -(r["population"] or 0)))
            pos = {id(r): n + 1 for n, r in enumerate(order)}
            for r in rows:
                r.setdefault("ranks", {})[k] = pos.get(id(r))

    ranks(cities)
    for c in cities:
        others = sorted((o for o in cities if o is not c and o["population"]),
                        key=lambda o: abs(math.log(o["population"] / c["population"])))
        c["peers"] = [o["id"] for o in others[:5]]

    # --- departments --------------------------------------------------------------------------------------------
    by_dept: dict[str, list[str]] = {}
    for code in pops:
        by_dept.setdefault(code[:2], []).append(code)
    states = []
    for k, fips in enumerate(state_fips):
        s = next(s for s in bounds["states"] if s["fips"] == fips)
        e = econ(by_dept.get(fips, []))
        cells = [i for i, o in enumerate(owner) if o == k]
        land = None
        if cells:
            land = {key: round(sum(world["pct"][key][i] for i in cells) / len(cells) / 100, 3) for key in world["pct"]}
        lx = sum(grid.center(*grid.col_row(i))[0] for i in cells) / len(cells) if cells else None
        ly = sum(grid.center(*grid.col_row(i))[1] for i in cells) / len(cells) if cells else None
        states.append({"fips": fips, "abbr": s["abbr"], "name": s["name"], "official": s.get("official"), **e,
                       "land": land, "cells": len(cells),
                       "label": {"x": round(lx, 1), "y": round(ly, 1), "angle": 0,
                                 "size": max(10, min(60, math.sqrt(len(cells)) * 4))} if cells else None})
    ranks(states)
    yk = {y["key"] for y in YIELDS}
    for st in states:
        st["ranks"] = {k: v for k, v in st["ranks"].items() if k in yk}  # the panel ranks the yields only
        st["energy"] = None  # mapped power sites per department live in resources.json summary.states

    all_codes = [c for c in pops if c[:2] != "88"]
    nation = econ(all_codes)
    write_web("cities.json", cities)
    write_web("states.json", states)
    write_web("nation.json", {
        "vintage": f"DANE {year}", "year": year, "gdp_vintage": f"DANE municipal value added, {va_year}p",
        "currency": "COP", "nation": nation, "yields": YIELDS,
        "note": "San Andrés, Providencia y Santa Catalina are in every total; they are drawn in an inset, not at scale.",
        "i18n": {"es": {"vintage": f"DANE {year}", "gdp_vintage": f"Valor agregado municipal DANE, {va_year}p",
                        "note": "San Andrés, Providencia y Santa Catalina cuentan en los totales; se dibujan en un recuadro, no a escala."}},
        "industries": {"primary": "Primary activities", "secondary": "Secondary activities", "tertiary": "Tertiary activities"},
    })
    write_web_noop = None  # noqa: F841
    from ..core.store import save_interim
    save_interim("_economy", {"year": year, "cities": [c["id"] for c in cities]})
    print(f"    {len(cities)} cities ({sum(c['metro'] for c in cities)} metropolitan areas), {len(states)} departments; "
          f"nation population {nation['population']:,}, value added {nation['gdp'] / 1e12:,.0f} billones")


def bounds_name(bounds, fips):
    return next((s["name"] for s in bounds["states"] if s["fips"] == fips), fips)
