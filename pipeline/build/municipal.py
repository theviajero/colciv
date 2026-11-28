"""Lenses (lenses.json) and the municipal table (counties.json), from municipality data spread onto the hexes.

Every Colombian hex is sampled at 7 points (world.py). A municipality's population is spread over the hexes in
proportion to how many of its sample points fall in each hex, so everyone is counted once. Municipalities that no
sample point hits (small ones) are added to the hex holding their seat (DIVIPOLA coordinates). Density = people ÷
the hex's land area; every other lens is the population-weighted mean of the municipalities in the hex.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "boundaries", "dane_population", "dane_value_added", "dane_poverty", "divipola", "snies",
            "internet", "saber11", "health_regime"]
PRODUCES = ["lenses.json", "counties.json"]

YEAR = 2025
FIELD_HIGHER = {"income": "good", "poverty": "bad", "nbi": "bad", "formality": "good", "internet": "good",
                "students": "good", "saber11": "good"}
FIELD_META = {  # key → (unit, description)
    "population": ("people", f"Residents in {YEAR} (DANE projections)."),
    "land_km2": ("km²", "Approximate land area from the hex samples that fall in the municipality."),
    "density": ("people / km²", "Population ÷ approximate area."),
    "growth": ("change", f"Population change 2018–{YEAR}."),
    "urban": ("share", "Share living in the municipal seat (cabecera)."),
    "gdp": ("COP", "Municipal value added (DANE), latest year, current pesos."),
    "income": ("COP per resident", "Value added ÷ population."),
    "poverty": ("share", "Multidimensional poverty (IPM), Censo 2018."),
    "nbi": ("share", "Unmet basic needs (NBI), Censo 2018."),
    "formality": ("share", "Health affiliates in the contributory regime (April 2022)."),
    "internet": ("per resident", "Fixed internet accesses per resident (MinTIC)."),
    "students": ("per 1,000 residents", "Higher-education students per 1,000 residents (SNIES 2021)."),
    "saber11": ("score 0–500", "Average Saber 11 global score (ICFES 2020-2)."),
    "forest": ("share", "Tree cover share (WorldCover)."), "crop": ("share", "Cropland share (WorldCover)."),
    "developed": ("share", "Built-up share (WorldCover)."),
}

GROUPS = [
    {"id": "people", "name": "People", "i18n": {"es": {"name": "Población"}}},
    {"id": "prosperity", "name": "Prosperity", "i18n": {"es": {"name": "Prosperidad"}}},
    {"id": "knowledge", "name": "Knowledge", "i18n": {"es": {"name": "Conocimiento"}}},
    {"id": "land", "name": "Land", "i18n": {"es": {"name": "Territorio"}}},
]
DOMAIN_NOTE = " Colours span the 2nd–98th percentile of hexes; values beyond are drawn at the end colours."
DOMAIN_NOTE_ES = " Los colores abarcan del percentil 2 al 98 de los hexágonos; los valores fuera se pintan con los colores extremos."


def nice(v: float, up: bool) -> float:
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


def L(id, group, name, es, icon, emoji, unit, unit_es, fmt, scale, higher, ramp, source, desc, desc_es, note=None, note_es=None):
    d = {"id": id, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt,
         "scale": scale, "higher_is": higher, "ramp": ramp, "source": source, "description": desc,
         "i18n": {"es": {"name": es, "unit": unit_es, "description": desc_es}}}
    if note:
        d["note"] = note
        d["i18n"]["es"]["note"] = note_es
    return d


# Municipal metrics: key → (lens metadata, digits). The value function is in build().
LENSES = [
    L("growth", "people", "Growth", "Crecimiento", "l-growth", "📈", f"population change 2018–{YEAR}", f"cambio de población 2018–{YEAR}",
      "pct", "linear", "neutral", ["#67001f", "#d6604d", "#f7f7f7", "#92c5de", "#2166ac", "#053061"], "dane_population",
      f"Population change from 2018 to {YEAR} (DANE projections, CNPV 2018 base).",
      f"Cambio de población de 2018 a {YEAR} (proyecciones del DANE, base CNPV 2018)."),
    L("urban", "people", "Urban", "Urbano", "l-developed", "🏙️", "share living in the municipal seat", "proporción que vive en la cabecera",
      "pct", "linear", "neutral", ["#1b1035", "#3d2b6b", "#6a4c93", "#a77cc0", "#dcb6e6", "#fbeefe"], "dane_population",
      f"Share of residents living in the municipal seat (cabecera) rather than in villages and the countryside ({YEAR}).",
      f"Proporción de residentes que viven en la cabecera municipal y no en centros poblados o zona rural ({YEAR})."),
    L("income", "prosperity", "Output per person", "Producción por persona", "l-income", "💵", "value added per resident, COP", "valor agregado por habitante, COP",
      "usd", "log", "good", ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"], "dane_value_added",
      "Municipal value added divided by population. It measures what is produced in the municipality, not residents' "
      "income: oil, mining and industrial towns score high even when their people are poor.",
      "Valor agregado municipal dividido por la población. Mide lo que se produce en el municipio, no el ingreso de sus "
      "habitantes: los municipios petroleros, mineros e industriales puntúan alto aunque su gente sea pobre.",
      "Output where it is produced, not residents' income.", "Producción donde se genera, no ingreso de los habitantes."),
    L("poverty", "prosperity", "Poverty (IPM)", "Pobreza (IPM)", "l-poverty", "🥣", "share of people in multidimensional poverty", "proporción de personas en pobreza multidimensional",
      "pct", "linear", "bad", ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"], "dane_poverty",
      "Multidimensional poverty index (IPM): share of people deprived in at least a third of 15 weighted indicators of "
      "education, childhood and youth, work, health and housing. Censo 2018, the latest municipal figure.",
      "Índice de pobreza multidimensional (IPM): proporción de personas con privaciones en al menos un tercio de 15 "
      "indicadores ponderados de educación, niñez y juventud, trabajo, salud y vivienda. Censo 2018, la última cifra municipal.",
      "Census 2018: the latest municipal poverty figures.", "Censo 2018: las últimas cifras municipales de pobreza."),
    L("nbi", "prosperity", "Unmet needs (NBI)", "Necesidades básicas (NBI)", "l-home", "🏚️", "share of people with unmet basic needs", "proporción de personas con NBI",
      "pct", "linear", "bad", ["#1a0505", "#4a0f0f", "#80201a", "#b8452b", "#e07b54", "#f9c9a8"], "dane_poverty",
      "Share of people with at least one unmet basic need: inadequate housing, no services, overcrowding, children "
      "out of school or high economic dependency (Censo 2018).",
      "Proporción de personas con al menos una necesidad básica insatisfecha: vivienda inadecuada, sin servicios, "
      "hacinamiento, inasistencia escolar o alta dependencia económica (Censo 2018)."),
    L("formality", "prosperity", "Formal work", "Trabajo formal", "l-uninsured", "🩺", "health affiliates in the contributory regime", "afiliados al régimen contributivo",
      "pct", "linear", "good", ["#0b1a2e", "#123a5c", "#1f6390", "#3f91bf", "#88c2e0", "#e3f2fb"], "health_regime",
      "Share of health-system affiliates in the contributory regime (paid by contributions from formal jobs and "
      "pensions) rather than the subsidised one (April 2022). A common proxy for formal employment.",
      "Proporción de afiliados a salud en el régimen contributivo (pagado con aportes de empleos formales y pensiones) "
      "frente al subsidiado (abril de 2022). Una aproximación habitual al empleo formal.",
      "A proxy: affiliation, not a labour survey.", "Una aproximación: afiliación, no encuesta laboral."),
    L("internet", "knowledge", "Internet", "Internet", "l-broadband", "📡", "fixed internet accesses per 100 residents", "accesos fijos a internet por cada 100 habitantes",
      "pct", "linear", "good", ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"], "internet",
      "Fixed internet subscriptions per resident (MinTIC, latest quarter). One subscription serves a household, so "
      "about 30 per 100 residents means nearly every home is connected. Mobile data is not counted.",
      "Suscripciones a internet fijo por habitante (MinTIC, último trimestre). Una suscripción sirve a un hogar, así "
      "que unas 30 por cada 100 habitantes significa casi todos los hogares conectados. No incluye datos móviles."),
    L("students", "knowledge", "Students", "Estudiantes", "l-degrees", "🎓", "higher-education students per 1,000 residents", "estudiantes de educación superior por cada 1.000 habitantes",
      "float", "log", "good", ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"], "snies",
      "Higher-education students enrolled in programmes taught in the municipality, per 1,000 residents (SNIES 2021). "
      "University towns stand out; students who commute or study online are counted where the programme is.",
      "Estudiantes de educación superior matriculados en programas que se dictan en el municipio, por cada 1.000 "
      "habitantes (SNIES 2021). Destacan las ciudades universitarias; se cuentan donde está el programa."),
    L("saber11", "knowledge", "Saber 11", "Saber 11", "l-degree", "📝", "average global score (0–500)", "puntaje global promedio (0–500)",
      "float", "linear", "good", ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"], "saber11",
      "Average global score of the secondary-school leaving exam, by the municipality of the school (ICFES, 2020-2).",
      "Puntaje global promedio del examen de Estado de la media, por el municipio del colegio (ICFES, 2020-2)."),
]
LAND = [
    ("forest", ["forest"], "Forest", "Bosque", "l-forest", "🌳", ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
     "Share of the hex's land under tree cover (ESA WorldCover 2021).", "Proporción de la tierra del hexágono con cobertura arbórea (ESA WorldCover 2021)."),
    ("grassland", ["grass"], "Savanna & pasture", "Sabana y potrero", "l-farmland", "🐄", ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
     "Share of the hex's land that is grassland: the Llanos savannas and cattle pastures (WorldCover cannot tell them apart).",
     "Proporción de la tierra del hexágono en pastizal: las sabanas de los Llanos y los potreros (WorldCover no los distingue)."),
    ("farmland", ["crop"], "Cropland", "Cultivos", "l-farmland", "🚜", ["#1d1405", "#45300f", "#76561d", "#a88433", "#d4b862", "#f8eec4"],
     "Share of the hex's land under crops (ESA WorldCover 2021). WorldCover misses many smallholder and tree crops "
     "(coffee, plantain, oil palm), which it often counts as tree cover.",
     "Proporción de la tierra del hexágono con cultivos (ESA WorldCover 2021). WorldCover no detecta bien muchos cultivos "
     "pequeños y arbóreos (café, plátano, palma), que a menudo cuenta como cobertura arbórea."),
    ("developed", ["developed"], "Built-up", "Construido", "l-developed", "🏙️", ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
     "Share of the hex's land that is built up (ESA WorldCover 2021).", "Proporción de la tierra del hexágono construida (ESA WorldCover 2021)."),
]


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("boundaries")
    popd = load_interim("dane_population")["municipios"]
    va = load_interim("dane_value_added")
    pov = load_interim("dane_poverty")
    divi = load_interim("divipola")["municipios"]
    snies = load_interim("snies")["municipios"]
    net = load_interim("internet")["municipios"]
    saber = load_interim("saber11")["municipios"]
    health = load_interim("health_regime")["municipios"]
    proj, grid = MapProjection(**world["projection"]), HexGrid(**world["grid"])
    owner, samples = world["owner"], world["county_samples"]
    geoids = world["counties"]
    hex_area = 1.5 * math.sqrt(3) * grid.radius ** 2
    va_year = str(va["year"])

    def p(code, y=YEAR, part="total"):
        return ((popd.get(code) or {}).get(part) or {}).get(str(y))

    muni = []
    for g in geoids:
        P = p(g)
        if not P:
            muni.append(None)
            continue
        vaa = (va["groups"].get(g) or {}).get("total")
        Pva = p(g, int(va_year)) or P
        muni.append({
            "geoid": g, "pop": P,
            "growth": round(P / p(g, 2018) - 1, 4) if p(g, 2018) else None,
            "urban": round((p(g, YEAR, "urban") or 0) / P, 4),
            "income": round(vaa / Pva) if vaa else None,
            "poverty": pov["ipm"].get(g), "nbi": pov["nbi"].get(g),
            "formality": (health.get(g) or {}).get("share"),
            "internet": round(net[g]["accesses"] / P, 4) if g in net else None,
            "students": round(1000 * snies.get(g, 0) / P, 1),
            "saber11": (saber.get(g) or {}).get("global"),
        })

    total_hits = Counter(k for s in samples for k in s if k >= 0)
    small_by_cell: dict[int, list[int]] = {}
    for k, m in enumerate(muni):
        if not m or total_hits[k]:
            continue
        d = divi.get(m["geoid"]) or {}
        if d.get("lon") is None:
            continue
        x, y = proj(d["lon"], d["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0 or not samples[cell]:
            best = None
            for j, s in enumerate(samples):
                if s:
                    cx, cy = grid.center(*grid.col_row(j))
                    dd = (cx - x) ** 2 + (cy - y) ** 2
                    if best is None or dd < best[0]:
                        best = (dd, j)
            cell = best[1] if best else -1
        if cell >= 0:
            small_by_cell.setdefault(cell, []).append(k)

    weights: list[list[tuple[int, float]]] = [[] for _ in range(grid.size)]
    density = [None] * grid.size
    for i, s in enumerate(samples):
        if not s:
            continue
        parts = [(k, muni[k]["pop"] * h / total_hits[k]) for k, h in Counter(x for x in s if x >= 0).items() if muni[k]]
        parts += [(k, muni[k]["pop"]) for k in small_by_cell.get(i, [])]
        weights[i] = parts
        if parts:
            land = sum(1 for x in s if x >= 0) or 1
            density[i] = round(sum(q for _, q in parts) / (hex_area * land / len(s)), 2)

    lenses = [{
        "id": "density", "group": "people", "name": "Population", "icon": "l-people", "emoji": "👥",
        "unit": "people / km²", "format": "int", "scale": "log",
        "ramp": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"], "higher_is": "neutral",
        "source": "dane_population",
        "description": f"Residents per km² of land ({YEAR}). Each municipality's population (DANE projections) is spread "
        "over its hexes in proportion to how much of the municipality each hex covers.",
        "i18n": {"es": {"name": "Población", "unit": "personas / km²",
                        "description": f"Habitantes por km² de tierra ({YEAR}). La población de cada municipio (proyecciones "
                        "del DANE) se reparte entre sus hexágonos según cuánto del municipio cubre cada uno."}},
        "values": density,
    }]
    for meta in LENSES:
        key = meta["id"]
        values = [None] * grid.size
        for i, parts in enumerate(weights):
            vals = [(muni[k][key], q) for k, q in parts if muni[k][key] is not None]
            wsum = sum(q for _, q in vals)
            if wsum:
                v = sum(v * q for v, q in vals) / wsum
                values[i] = round(v, 4) if meta["format"] == "pct" else round(v, 1) if v < 1000 else round(v)
        lenses.append({**meta, "values": values})
    pct, cover = world["pct"], world["cover"]
    for lid, keys, name, es, icon, emoji, ramp, desc, desc_es in LAND:
        values = [round(sum(pct[k][i] for k in keys) / 100, 2) if owner[i] >= 0 and cover[i] else None for i in range(grid.size)]
        lenses.append({"id": lid, "group": "land", "name": name, "icon": icon, "emoji": emoji, "unit": "share of land",
                       "format": "pct", "scale": "linear", "higher_is": "neutral", "ramp": ramp, "source": "landcover",
                       "description": desc, "values": values,
                       "i18n": {"es": {"name": es, "unit": "proporción de la tierra", "description": desc_es}}})
    for lens in lenses:
        if lens["id"] == "growth":  # diverging: centre on zero
            vals = sorted(abs(v) for v in lens["values"] if v is not None)
            m = nice(vals[int(0.96 * (len(vals) - 1))], True) if vals else 0.1
            lens["domain"] = [-m, m]
        else:
            lens["domain"] = percentile_domain(lens["values"], lens["scale"] == "log")
        lens["description"] += DOMAIN_NOTE
        lens["i18n"]["es"]["description"] += DOMAIN_NOTE_ES
    write_web("lenses.json", {"vintage": f"DANE {YEAR}", "groups": GROUPS, "lenses": lenses})

    # --- counties.json: one row per municipality ----------------------------------------------------------------
    names = {c["geoid"]: c["name"] for c in bounds["counties"]}
    abbr = {s["fips"]: s["abbr"] for s in bounds["states"]}
    cells_of: dict[int, list[int]] = {}
    for i, s in enumerate(samples):
        for k in s:
            if k >= 0:
                cells_of.setdefault(k, []).append(i)
    land_km2 = {}
    for k, g in enumerate(geoids):
        n = total_hits[k]
        land_km2[g] = round(hex_area * n / 7, 1) if n else None
    try:
        econ_cities = load_interim("_economy")["cities"]
    except FileNotFoundError:
        econ_cities = []
    from .economy import METRO_AREAS
    cbsa = {m: core for core, (_, ms) in METRO_AREAS.items() for m in ms}
    for c in econ_cities:
        cbsa.setdefault(c, c)
    fields = [
        ("geoid", "DIVIPOLA code", "Código DIVIPOLA", "text", None),
        ("name", "Municipality", "Municipio", "text", None),
        ("state", "Department", "Departamento", "text", None),
        ("population", "Population", "Población", "int", "dane_population"),
        ("land_km2", "Area (approx.)", "Área (aprox.)", "km2", "boundaries"),
        ("density", "Density", "Densidad", "float", "dane_population"),
        ("growth", "Growth", "Crecimiento", "pct", "dane_population"),
        ("urban", "Urban", "Urbano", "pct", "dane_population"),
        ("gdp", "Value added", "Valor agregado", "usd", "dane_value_added"),
        ("income", "Output per person", "Producción por persona", "usd", "dane_value_added"),
        ("poverty", "Poverty (IPM)", "Pobreza (IPM)", "pct", "dane_poverty"),
        ("nbi", "Unmet needs (NBI)", "NBI", "pct", "dane_poverty"),
        ("formality", "Formal work", "Trabajo formal", "pct", "health_regime"),
        ("internet", "Internet", "Internet", "pct", "internet"),
        ("students", "Students per 1,000", "Estudiantes por 1.000", "float", "snies"),
        ("saber11", "Saber 11", "Saber 11", "float", "saber11"),
        ("forest", "Forest", "Bosque", "pct", "landcover"),
        ("crop", "Cropland", "Cultivos", "pct", "landcover"),
        ("developed", "Built-up", "Construido", "pct", "landcover"),
        ("cbsa", "City", "Ciudad", "text", None),
        ("cell", "Hex", "Hexágono", "int", None),
    ]
    rows = []
    for k, g in enumerate(geoids):
        m = muni[k] or {}
        cs = cells_of.get(k, [])
        share = lambda key: round(sum(pct[key][i] for i in cs) / len(cs) / 100, 3) if cs else None  # noqa: E731
        cell = Counter(cs).most_common(1)[0][0] if cs else (next((c for c, ks in small_by_cell.items() if k in ks), None))
        lk = land_km2.get(g)
        P = m.get("pop")
        rows.append([g, names.get(g, g), abbr.get(g[:2], g[:2]), P, lk, round(P / lk, 1) if P and lk else None,
                     m.get("growth"), m.get("urban"), (va["groups"].get(g) or {}).get("total"), m.get("income"),
                     m.get("poverty"), m.get("nbi"), m.get("formality"), m.get("internet"), m.get("students"),
                     m.get("saber11"), share("forest"), share("crop"), share("developed"), cbsa.get(g), cell])
    write_web("counties.json", {
        "vintage": f"DANE {YEAR}",
        "fields": [{"key": k, "label": en, "format": f, "source": s, "unit": FIELD_META.get(k, ("", ""))[0],
                    "higher_is": FIELD_HIGHER.get(k, "neutral"), "description": FIELD_META.get(k, ("", en))[1] or en,
                    "i18n": {"es": {"label": es}}} for k, en, es, f, s in fields],
        "columns": [f[0] for f in fields],
        "rows": rows,
    })
    print(f"    {len(lenses)} lenses; {sum(1 for r in rows if r[3])} municipalities in counties.json")
