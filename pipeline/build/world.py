"""The map itself: hex grid, land/water, relief, land cover, departments, municipalities, rivers.

Also saves interim "_world" (grid + projection + per-cell state/county/water/cover)
so the other builders can drop their data onto the same hexes.
"""

from __future__ import annotations

import math
from collections import Counter

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["boundaries", "natural_earth", "etopo", "landcover"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = 10.0
MARGIN_KM = 150.0
# San Andrés, Providencia y Santa Catalina (88) lies 700 km off the coast: it is left off the hex map (see README).
EXCLUDE = {"88"}

# Cell owner codes (besides state index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanac read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
COAST_DEPTH_M = -200
WATER_TABLE = [
    {"id": LAND, "name": "Land", "rule": "At least 4 of the hex's 7 sample points (centre + 6) fall on DANE department or Natural Earth country outlines, unless the centre is sea and the ETOPO1 mean is at or below sea level, or at least half its ETOPO1 samples are (bays and ciénagas stay water).",
     "i18n": {"es": {"name": "Tierra", "rule": "Al menos 4 de los 7 puntos de muestra del hexágono (centro + 6) caen en los contornos de departamentos del DANE o de países de Natural Earth, salvo que el centro sea mar y la media de ETOPO1 esté al nivel del mar o por debajo, o lo esté al menos la mitad de sus muestras (bahías y ciénagas siguen siendo agua)."}}},
    {"id": OCEAN, "name": "Ocean", "color": "#1b4266", "rule": "Sea deeper than 200 m and not next to land.",
     "i18n": {"es": {"name": "Océano", "rule": "Mar de más de 200 m de profundidad y sin tierra al lado."}}},
    {"id": COAST, "name": "Coast", "color": "#2d6d97", "rule": "Sea next to a land hex, or shallower than 200 m (ETOPO1 mean).",
     "i18n": {"es": {"name": "Costa", "rule": "Mar junto a un hexágono de tierra, o de menos de 200 m de profundidad (media de ETOPO1)."}}},
    {"id": LAKE, "name": "Lake", "color": "#3a80b0", "rule": "Water hex (most of its 7 sample points off land) with Natural Earth 1:10m lake points that outnumber sea points, or above sea level.",
     "i18n": {"es": {"name": "Lago", "rule": "Hexágono de agua (la mayoría de sus 7 puntos fuera de tierra) con más puntos de lago de Natural Earth 1:10m que de mar, o sobre el nivel del mar."}}},
]

WATER_NOTE = (
    "DANE department outlines and Natural Earth 1:10m country and lake outlines don't meet exactly. A sea hex whose "
    "ETOPO1 mean is above sea level (and under half of its samples below it) becomes land when at least 4 of its 6 "
    "neighbours are land, or when it touches both Colombian and foreign land; it takes the neighbours' majority owner. "
    "A sea hex's elevation is the mean of its ETOPO1 samples below sea level (its water depth). San Andrés, Providencia "
    "and Santa Catalina lie 700 km offshore and are not on the hex map."
)
WATER_NOTE_ES = (
    "Los contornos de departamentos del DANE y los de países y lagos de Natural Earth 1:10m no coinciden exactamente. "
    "Un hexágono de mar cuya media de ETOPO1 está sobre el nivel del mar (y menos de la mitad de sus muestras por "
    "debajo) pasa a tierra si al menos 4 de sus 6 vecinos son tierra, o si toca tierra colombiana y extranjera; toma "
    "el dueño mayoritario de sus vecinos. La elevación de un hexágono de mar es la media de sus muestras de ETOPO1 bajo "
    "el nivel del mar (su profundidad). San Andrés, Providencia y Santa Catalina están a 700 km de la costa y no "
    "aparecen en el mapa de hexágonos."
)

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -100  # ETOPO samples below this inside a land hex are treated as sea floor
# Tuned for the tropical Andes: high plateaus (the Sabana de Bogotá at 2,600 m, the Altiplano Cundiboyacense) are
# flat ground where people farm and live, so height alone never makes a mountain below the páramo.
PEAK_MEAN_M, PEAK_MAX_M = 3600, 4600
MOUNTAIN_STD_M, HILL_STD_M = 220, 70
RELIEF_TABLE = [
    {"id": FLAT, "name": "Flat", "rule": f"Elevation standard deviation inside the hex under {HILL_STD_M} m.",
     "i18n": {"es": {"name": "Plano", "rule": f"Desviación estándar de la elevación dentro del hexágono menor de {HILL_STD_M} m."}}},
    {"id": HILLS, "name": "Hills", "rule": f"Elevation standard deviation ≥ {HILL_STD_M} m.",
     "i18n": {"es": {"name": "Colinas", "rule": f"Desviación estándar de la elevación ≥ {HILL_STD_M} m."}}},
    {"id": MOUNTAINS, "name": "Mountains", "rule": f"Elevation standard deviation ≥ {MOUNTAIN_STD_M} m.",
     "i18n": {"es": {"name": "Montañas", "rule": f"Desviación estándar de la elevación ≥ {MOUNTAIN_STD_M} m."}}},
    {"id": PEAKS, "name": "Peaks", "rule": f"Mean elevation ≥ {PEAK_MEAN_M:,} m (páramo and above), or a summit sample ≥ {PEAK_MAX_M:,} m in mountainous ground.",
     "i18n": {"es": {"name": "Cumbres", "rule": f"Elevación media ≥ {PEAK_MEAN_M:,} m (páramo y más arriba), o una muestra de cumbre ≥ {PEAK_MAX_M:,} m en terreno montañoso.".replace(f"{PEAK_MEAN_M:,}", f"{PEAK_MEAN_M:,}".replace(",", ".")).replace(f"{PEAK_MAX_M:,}", f"{PEAK_MAX_M:,}".replace(",", "."))}}},
]
RELIEF_NOTE = (
    "From ETOPO1 samples (~3.7 km apart, about 20 per hex) with altitude ≥ -100 m, so bays and sea floor don't "
    "count; all samples are used if none qualify. Water hexes are always flat. A hilly or mountainous hex whose lower "
    "60% of samples is flat lowland (spread < 60 m, under 400 m) is eased one class (valley floors such as the "
    "Magdalena and Cauca valleys)."
)
RELIEF_NOTE_ES = (
    "Con las muestras de ETOPO1 (~3,7 km de separación, unas 20 por hexágono) con altitud ≥ -100 m, para que bahías y "
    "fondo marino no cuenten. Los hexágonos de agua siempre son planos. Un hexágono de colinas o montañas cuyo 60 % "
    "inferior de muestras es llanura (variación < 60 m, bajo 400 m) baja una clase (fondos de valle como los del "
    "Magdalena y el Cauca)."
)

URBAN_MIN_PCT = 25
ANDEAN_FOREST_M = 1000  # tree cover at or above this mean elevation is Andean / cloud forest, below it rainforest
PARAMO_M = 3000  # grassland, shrubland and moss above this are páramo
# id, key, name, colour, WorldCover codes, rule, Spanish name, Spanish rule. Ids are fixed by docs/DATA_CONTRACTS.md (the
# art draws id 2 as tropical trees and palms, id 1 as round broadleaf crowns).
COVER = [
    (1, "forest_deciduous", "Andean & cloud forest", "#4a7a3a", [10], f"Tree cover (10) is the largest group and the hex's mean elevation is ≥ {ANDEAN_FOREST_M:,} m.",
     "Bosque andino y de niebla", f"La cobertura arbórea (10) es el grupo mayor y la elevación media del hexágono es ≥ {ANDEAN_FOREST_M:,} m.".replace("1,000", "1.000")),
    (2, "forest_evergreen", "Rainforest", "#1f5a2c", [10], f"Tree cover (10) is the largest group, below {ANDEAN_FOREST_M:,} m: the Amazon, the Pacific (Chocó) and the lowland forests.",
     "Selva húmeda", f"La cobertura arbórea (10) es el grupo mayor, bajo {ANDEAN_FOREST_M:,} m: la Amazonia, el Pacífico (Chocó) y los bosques de tierras bajas.".replace("1,000", "1.000")),
    (3, "forest_mixed", "Mixed forest", "#43703f", [], "Not used in Colombia.", "Bosque mixto", "No se usa en Colombia."),
    (4, "scrub", "Scrub & páramo", "#b9a76a", [20, 100], f"Shrubland (20) is the largest group (the Guajira and other dry scrub), or grassland, shrub or moss above {PARAMO_M:,} m (páramo).",
     "Matorral y páramo", f"El matorral (20) es el grupo mayor (La Guajira y otros matorrales secos), o pastizal, matorral o musgo sobre {PARAMO_M:,} m (páramo).".replace("3,000", "3.000")),
    (5, "grassland", "Savanna & pasture", "#a9b35a", [30], "Grassland (30) is the largest group: the Llanos savannas and the cattle pastures (WorldCover does not tell them apart).",
     "Sabana y potrero", "El pastizal (30) es el grupo mayor: las sabanas de los Llanos y los potreros ganaderos (WorldCover no los distingue)."),
    (6, "pasture", "Pasture", "#8fb04e", [], "Not used: WorldCover counts pasture as grassland.", "Potrero", "No se usa: WorldCover cuenta los potreros como pastizal."),
    (7, "cropland", "Cropland", "#c2b84e", [40], "Cropland (40) is the largest group.", "Cultivos", "Los cultivos (40) son el grupo mayor."),
    (8, "wetland", "Wetland & mangrove", "#4f8a6e", [90, 95], "Herbaceous wetland (90) plus mangroves (95) is the largest group.",
     "Humedal y manglar", "Los humedales herbáceos (90) y los manglares (95) son el grupo mayor."),
    (9, "urban", "Urban", "#8a8378", [50], f"Built-up land (50) is ≥ {URBAN_MIN_PCT}% of the hex's land, whatever else is there.",
     "Urbano", f"Lo construido (50) es ≥ {URBAN_MIN_PCT} % de la tierra del hexágono, haya lo que haya además."),
    (10, "barren", "Barren", "#bfae95", [60], "Bare or sparse vegetation (60) is the largest group.", "Árido", "El suelo desnudo o con vegetación escasa (60) es el grupo mayor."),
    (11, "ice", "Ice & snow", "#e8eef2", [70], "Snow and ice (70) is the largest group (the nevados).", "Hielo y nieve", "La nieve y el hielo (70) son el grupo mayor (los nevados)."),
]
COVER_NOTE = (
    "From ESA WorldCover 2021 (~1.1 km pixels), sampled on a 1.1 km lattice inside each Colombian hex (about 250 "
    "points). Open water (80) and no-data pixels are ignored; shares are of the remaining land points, rounded to whole "
    "percent. Neighbouring countries are drawn by elevation only (cover 0)."
)
COVER_NOTE_ES = (
    "Con ESA WorldCover 2021 (píxeles de ~1,1 km), muestreado en una retícula de 1,1 km dentro de cada hexágono "
    "colombiano (unos 250 puntos). Se ignoran el agua (80) y los píxeles sin dato; los porcentajes son de los puntos de "
    "tierra restantes, redondeados. Los países vecinos se dibujan solo por elevación (cobertura 0)."
)
PCT = {"forest": (10,), "crop": (40,), "pasture": (), "grass": (30,), "shrub": (20, 100), "wetland": (90, 95), "developed": (50,)}
LC_STEP_KM = 1.1


def dominant_cover(counts: Counter, land: int, elev: float) -> int:
    """Cover id for a hex from its WorldCover class counts (land = points that are not water or no-data)."""
    if not land:
        return 0
    if round(100 * counts[50] / land) >= URBAN_MIN_PCT:
        return 9
    high = elev >= PARAMO_M
    groups = {
        "forest": counts[10], "scrub": counts[20] + counts[100] + (counts[30] if high else 0),
        "grassland": 0 if high else counts[30], "cropland": counts[40], "wetland": counts[90] + counts[95],
        "barren": counts[60], "ice": counts[70],
    }
    best = max(groups, key=lambda g: groups[g])  # dict order breaks ties
    if not groups[best]:
        return 0
    if best == "forest":
        return 1 if elev >= ANDEAN_FOREST_M else 2
    return {"scrub": 4, "grassland": 5, "cropland": 7, "wetland": 8, "barren": 10, "ice": 11}[best]


def classify_relief(mean: float, std: float, top: float | None = None) -> int:
    if mean >= PEAK_MEAN_M or (top is not None and top >= PEAK_MAX_M and std >= MOUNTAIN_STD_M):
        return PEAKS
    if std >= MOUNTAIN_STD_M:
        return MOUNTAINS
    if std >= HILL_STD_M:
        return HILLS
    return FLAT


def is_valley_floor(samples: list) -> bool:
    """True when the lower 60% of a hex's land samples is flat lowland (within 60 m, under 400 m): the hex is mostly
    valley floor even if a range at its edge makes the whole hex's spread look hilly or mountainous."""
    if len(samples) < 6:
        return False
    v = sorted(samples)
    lo = v[: max(3, int(len(v) * 0.6))]
    return lo[-1] < 400 and lo[-1] - lo[0] < 60


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 2.0) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.5) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        for a in range(len(lines)):
            for b in range(len(lines)):
                if a == b or not lines[a] or not lines[b]:
                    continue
                la, lb = lines[a], lines[b]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def hex_lattice(radius: float, step: float) -> list[tuple[float, float]]:
    """Offsets of a square lattice (spacing `step`) that fall inside a pointy-top hex."""
    half_w = SQRT3 / 2 * radius
    n = int(radius // step) + 1
    out = []
    for iy in range(-n, n + 1):
        for ix in range(-n, n + 1):
            x, y = (ix + 0.5) * step, (iy + 0.5) * step
            if abs(x) <= half_w and abs(y) <= radius - abs(x) / SQRT3:
                out.append((x, y))
    return out


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]


def build() -> None:
    bounds = load_interim("boundaries")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    lc = load_interim("landcover")

    states = [s for s in bounds["states"] if s["fips"] not in EXCLUDE]
    states.sort(key=lambda s: s["name"])
    counties = [c for c in bounds["counties"] if c["state_fips"] not in EXCLUDE]
    counties.sort(key=lambda c: c["geoid"])

    # Projection: fit continental Colombia with a margin.
    probe = MapProjection(0, 0, 0)
    xs, ys = [], []
    for s in states:
        for ring in s["rings"]:
            for lon, lat in ring:
                x, y = probe._albers(lon, lat)
                xs.append(x)
                ys.append(y)
    proj = MapProjection(min(xs), max(ys), MARGIN_KM)
    width = max(xs) - min(xs) + 2 * MARGIN_KM
    height = max(ys) - min(ys) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    grid {grid.cols}×{grid.rows} = {grid.size} hexes of {HEX_RADIUS_KM:g} km")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states])
    county_idx = ShapeIndex([shape(c["rings"]) for c in counties], cell_km=60)
    foreign_idx = ShapeIndex([shape(c["rings"]) for c in ne["countries"]], cell_km=200)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]])

    # --- elevation statistics per hex (land samples and all samples) -----------------------------
    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    samples_land = [[] for _ in range(grid.size)]  # land altitudes, for the peak height and the valley-floor test
    below_sea = [0] * grid.size  # ETOPO samples below 0 m ...
    below_sum = [0.0] * grid.size  # ... and their altitude sum
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M:
            samples_land[i].append(alt)

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    # --- ownership: majority of 7 sample points --------------------------------------------------
    # The centre plus six points 60% of the way to each corner. Each point is lake, a state, foreign
    # land or other water; the majority decides (the centre breaks ties). All seven also give an
    # area-weighted county mix for lenses.
    offsets = [(0.0, 0.0)] + [
        (0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)), 0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        # Tidal bays (Chesapeake, Mobile, Biscayne, Puget Sound) are narrower than half a hex; keep them
        # water when the centre is sea and the hex is mostly at or below sea level in ETOPO1.
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            us = [k for k in land if k >= 0]
            n_foreign = len(land) - len(us)
            if len(us) > n_foreign or (len(us) == n_foreign and kinds[0] != FOREIGN):
                owner[i] = majority(us, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            # Points in neither the lake nor the land outlines are usually sea, but next to a lake they are
            # mostly gaps between the two datasets' shorelines, so a lake hex needs only to be above sea level.
            above_sea = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above_sea or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN

    # Sliver fix: Census (1:20M) and Natural Earth (1:50m) outlines don't meet exactly, leaving water hexes
    # on land along the 49th parallel and the Rio Grande. A non-lake water hex whose ETOPO mean is above sea
    # level becomes land if at least 4 of its neighbours are land, or if it touches both US and foreign land.
    # It takes its land neighbours' majority owner.
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} sliver water hexes turned into land: {[i for i, _ in slivers]}")

    # --- counties for US cells -------------------------------------------------------------------
    county = [-1] * grid.size
    county_samples: list[list[int]] = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            cx, cy = grid.center(*grid.col_row(i))
            county_samples[i] = [county_idx.locate(cx + dx, cy + dy) for dx, dy in offsets]
    # Hexes whose seven points all miss the county polygons (e.g. reclaimed slivers) borrow the most
    # common county of their same-state neighbours for the centre sample.
    borrowed = 0
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
                borrowed += 1
    # The hex's county must lie in its owner state (majority ownership can differ from the centre point):
    # the centre if it does, else the most common in-state sample, else any sample. county_samples keep
    # every point, so lenses still area-weight across state lines.
    county_state = [c["state_fips"] for c in counties]
    off_state = 0
    for i, smp in enumerate(county_samples):
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if county_state[k] == states[owner[i]]["fips"]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]
        off_state += not same
    print(f"    {borrowed} US hexes borrowed a neighbour's county; {off_state} have no county in their own state")

    # --- elevation, water depth classes and relief -------------------------------------------------
    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size  # highest land sample (m): snow on high ranges whose mean is held down by valleys
    valley_floor = 0
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = mean_std(stats_land[i])
            if m is None:
                m, sd = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue  # elev 0, flat
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd, max(samples_land[i]) if samples_land[i] else None)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i]):
                relief[i] -= 1  # mostly flat lowland with a range at one edge (the Central Valley's rim)
                valley_floor += 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000  # outside the elevation window: assume deep ocean
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])  # sea: mean depth of the samples under water
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > COAST_DEPTH_M else OCEAN
    print(f"    {no_elev} hexes without elevation samples; {valley_floor} valley-floor hexes eased one relief class")

    # --- land cover from ESA WorldCover ----------------------------------------------------------
    rows, legend = lc["rows"], lc["legend"]
    x0, dx, y0, dy = lc["x0"], lc["dx"], lc["y0"], lc["dy"]
    ncols, nrows = lc["cols"], len(rows)
    lattice = hex_lattice(HEX_RADIUS_KM, LC_STEP_KM)
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in PCT}
    no_cover = 0
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        counts: Counter = Counter()
        for ox, oy in lattice:
            lon, lat = proj.inverse(cx + ox, cy + oy)
            c, r = round((lon - x0) / dx), round((lat - y0) / dy)
            if 0 <= c < ncols and 0 <= r < nrows:
                counts[rows[r][c]] += 1
        counts = Counter({legend[ch]: n for ch, n in counts.items()})
        land = sum(n for code, n in counts.items() if code not in (0, 80))
        cover[i] = dominant_cover(counts, land, elev[i])
        if not land:
            no_cover += 1
            continue
        for k, codes in PCT.items():
            pct[k][i] = round(100 * sum(counts[c] for c in codes) / land)
    print(f"    {len(lattice)} WorldCover points per hex; {no_cover} Colombian hexes without land-cover samples")

    # --- rivers ----------------------------------------------------------------------------------
    # Lake centerlines are kept only where they cross land hexes (reservoirs narrower than half a hex,
    # e.g. Lake Sakakawea or Lake Mead), so rivers don't stop in the middle of land; over water hexes they go.
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river: dict[tuple, list] = {}
    for r in ne["rivers"]:
        if r["rank"] > 9:  # rank 9 keeps the Cauca
            continue
        line = [proj(lon, lat) for lon, lat in r["line"]]
        if (r.get("featurecla") or "").startswith("Lake Centerline"):
            parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        else:
            parts = clip_polyline(line, width, height)
        by_river.setdefault((r["name"], r["rank"]), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue  # a corner clipped down to nothing
            pts = simplify(piece, 4.0)
            if len(pts) >= 2:
                rivers.append({"name": name or "", "rank": int(rank), "pts": [round(v, 1) for p in pts for v in p]})

    cover_table = [{"id": 0, "key": "none", "name": "None", "rule": "Water, foreign land, or no WorldCover land pixels.",
                    "i18n": {"es": {"name": "Ninguna", "rule": "Agua, tierra extranjera o sin píxeles de tierra de WorldCover."}}}] + [
        {"id": cid, "key": key, "name": name, "color": color, "worldcover": codes, "rule": rule,
         "i18n": {"es": {"name": name_es, "rule": rule_es}}}
        for cid, key, name, color, codes, rule, name_es, rule_es in COVER
    ]
    tables = {
        "water": WATER_TABLE,
        "relief": RELIEF_TABLE,
        "cover": cover_table,
        "notes": {"water": WATER_NOTE, "relief": RELIEF_NOTE, "cover": COVER_NOTE,
                  "i18n": {"es": {"water": WATER_NOTE_ES, "relief": RELIEF_NOTE_ES, "cover": COVER_NOTE_ES}}},
    }
    states_out = [{"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]} for s in states]
    write_web(
        "world.json",
        {
            "version": 2,
            "grid": grid.to_dict(),
            "width": round(width, 1),
            "height": round(height, 1),
            "margin": MARGIN_KM,
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "elev": elev,
            "elev_max": elev_max,
            "water": water,
            "relief": relief,
            "cover": cover,
            "pct": pct,
            "tables": tables,
            "states": states_out,
            "counties": [{"geoid": c["geoid"], "name": c["name"]} for c in counties],
            "rivers": rivers,
        },
    )
    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "county_samples": county_samples,
            "states": [s["fips"] for s in states],
            "counties": [c["geoid"] for c in counties],
            "water": water,
            "cover": cover,
            "pct": pct,
        },
    )
