"""San Andrés, Providencia y Santa Catalina (department 88) as an inset over the Caribbean sea.

The archipelago lies ~700 km off the coast and is left off the hex map (world.py EXCLUDE = {"88"}). This builder
redraws the two municipalities' MGN polygons around their centroid at SCALE× their size, inside a box of open sea at
the north-west of the map (the first all-sea box of the needed size, top-left first, like the AK/HI insets on US
maps), and gives the box the DANE figures a department would have: population projections 2025, value added 2024p
and IPM/NBI 2018 summed over 88001 and 88564 — the same interim data and code as cities/states/nation
(economy.econ_profile).

Contract: docs/DATA_CONTRACTS.md "insets.json". The web layer (web/js/ext/layers/inset.js) draws the box with the
same world transform; no existing data contract changes.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid, SQRT3
from ..core.store import load_interim, write_web
from .economy import econ_profile
from .world import LAND, OCEAN, simplify

REQUIRES = ["_world", "boundaries", "dane_population", "dane_value_added", "dane_poverty", "divipola"]
PRODUCES = ["insets.json"]

ARCHIP = ["88001", "88564"]   # San Andrés, Providencia (DIVIPOLA order)
SCALE = 3.0                   # the archipelago grown around its centroid (4× would not fit the Caribbean strip)
PAD_KM = 22.0                 # sea margin between the islands and the box frame
EDGE_KM = 105.0               # the box stays this far from the map top so it (and Providencia's label) clear the 40 px
                              # top bar at the home fit; the title lives inside the box, not above it
STEP_KM = 5.0                 # placement-search lattice (≤ half a hex, so no column class is skipped)
SIMPLIFY_KM = 2.0             # ring simplification in scaled km (~½ km on the real islands)

NAME = "San Andrés y Providencia"
OFFICIAL = "San Andrés, Providencia y Santa Catalina"


def _sea_cells(world: dict, grid: HexGrid) -> list[bool]:
    """True per cell: open ocean, at least one cell away from any land.

    Owner -1 and water OCEAN (no foreign land, no lakes), and none of the six neighbours is land — so a box of
    these cells never touches the coast, a city banner or another land hex, and its islands read at sea.
    """
    owner, water = world["owner"], world["water"]
    sea = [owner[i] == -1 and water[i] == OCEAN for i in range(grid.size)]
    return [sea[i] and all(water[j] != LAND for j in grid.neighbours(i)) for i in range(grid.size)]


def _box_is_all_sea(grid: HexGrid, sea: list[bool], x: float, y: float, w: float, h: float) -> bool:
    """True when every cell whose centre falls inside the km rectangle is `sea`."""
    W, H = SQRT3 * grid.radius, 1.5 * grid.radius
    r0 = max(0, math.ceil(y / H))
    r1 = min(grid.rows - 1, math.floor((y + h) / H))
    if r0 > r1:
        return False
    for r in range(r0, r1 + 1):
        p = r & 1  # odd-r rows shift half a hex, so each row parity has its own column range
        c0 = max(0, math.ceil(x / W - p * 0.5))
        c1 = min(grid.cols - 1, math.floor((x + w) / W - p * 0.5))
        if c0 > c1 or any(not sea[grid.index(c, r)] for c in range(c0, c1 + 1)):
            return False
    return True


def _first_sea_box(grid: HexGrid, sea: list[bool], w: float, h: float) -> tuple[float, float]:
    """The top-left-most position (km, row-major scan) where a w×h box lies entirely over open sea."""
    W, H = SQRT3 * grid.radius, 1.5 * grid.radius
    # Per-row prefix sums of sea cells: each candidate box is checked in O(rows under it).
    rowpref = []
    for r in range(grid.rows):
        acc = [0]
        for c in range(grid.cols):
            acc.append(acc[-1] + (1 if sea[grid.index(c, r)] else 0))
        rowpref.append(acc)
    x_max = max(0.0, grid.cols * W - w - EDGE_KM)
    y_max = max(0.0, grid.rows * H - h - EDGE_KM)
    y = EDGE_KM
    while y <= y_max:
        r0 = max(0, math.ceil(y / H))
        r1 = min(grid.rows - 1, math.floor((y + h) / H))
        x = EDGE_KM
        while x <= x_max:
            ok = True
            for r in range(r0, r1 + 1):
                p = r & 1
                c0 = math.ceil(x / W - p * 0.5)
                c1 = math.floor((x + w) / W - p * 0.5)
                if c0 < 0:
                    c0 = 0
                if c1 >= grid.cols:
                    c1 = grid.cols - 1
                if c0 > c1 or rowpref[r][c1 + 1] - rowpref[r][c0] != c1 - c0 + 1:
                    ok = False
                    break
            if ok:
                return x, y
            x += STEP_KM
        y += STEP_KM
    raise ValueError(f"no {w:.0f}×{h:.0f} km box of open sea on the map (north-west sea too small for the inset)")


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("boundaries")
    popd = load_interim("dane_population")
    va = load_interim("dane_value_added")
    pov = load_interim("dane_poverty")
    divi = load_interim("divipola")["municipios"]
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])

    names = {c["geoid"]: c["name"] for c in bounds["counties"]}
    rings = []
    for c in bounds["counties"]:
        if c["geoid"] not in ARCHIP:
            continue
        for r in c["rings"]:
            pts = [proj(lon, lat) for lon, lat in r]
            if len(pts) >= 3:
                rings.append(pts)
    if not rings:
        raise ValueError("boundaries interim has no polygons for 88001/88564")

    # Scale around the centroid, then translate into the box found below.
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    scaled = [[(p[0] - cx) * SCALE + cx, (p[1] - cy) * SCALE + cy] for r in rings for p in r]
    min_sx = min(p[0] for p in scaled)
    max_sx = max(p[0] for p in scaled)
    min_sy = min(p[1] for p in scaled)
    max_sy = max(p[1] for p in scaled)
    w = max_sx - min_sx + 2 * PAD_KM
    h = max_sy - min_sy + 2 * PAD_KM
    bx, by = _first_sea_box(grid, _sea_cells(world, grid), w, h)
    dx, dy = bx + PAD_KM - min_sx, by + PAD_KM - min_sy

    polygons = []
    for r in rings:
        ring = [[(p[0] - cx) * SCALE + cx + dx, (p[1] - cy) * SCALE + cy + dy] for p in r]
        ring = simplify(ring, SIMPLIFY_KM)
        if len(ring) >= 3:
            polygons.append([[round(px, 1), round(py, 1)] for px, py in ring])

    municipalities = []
    for code in ARCHIP:
        d = divi.get(code) or {}
        label = None
        if d.get("lon") is not None:
            lx, ly = proj(d["lon"], d["lat"])
            label = {"x": round((lx - cx) * SCALE + cx + dx, 1), "y": round((ly - cy) * SCALE + cy + dy, 1)}
        municipalities.append({
            "geoid": code, "name": names.get(code, code),
            "population": (popd["municipios"].get(code, {}).get("total") or {}).get("2025"),
            "label": label,
        })

    py0, py1 = popd["years"]
    year = min(py1, 2025)  # the "turn", as in economy.py
    e = econ_profile(ARCHIP, pops=popd["municipios"], y0=py0, y1=py1, year=year,
                     va=va, va_year=va["year"], pov=pov)
    write_web("insets.json", {
        "vintage": f"DANE {year} · value added {va['year']}p",
        "insets": [{
            "id": "88",
            "name": NAME,
            "official": OFFICIAL,
            "i18n": {"es": {"name": NAME, "official": OFFICIAL}},
            "box": {"x": round(bx, 1), "y": round(by, 1), "w": round(w, 1), "h": round(h, 1)},
            "polygons": polygons,
            "population": e["population"],
            "gdp": e["gdp"],
            "gdp_year": e["gdp_year"],
            "gdp_per_capita": e["gdp_per_capita"],
            "ipm": e["ipm"],
            "nbi": e["nbi"],
            "municipalities": municipalities,
        }],
    })
    print(f"    inset box {w:.0f}×{h:.0f} km at ({bx:.0f}, {by:.0f}), {len(polygons)} island rings; "
          f"population {e['population']:,}")


# ---------------------------------------------------------------- check (pipeline check, part 3) -----------------


def check(web_dir: Path, world: dict | None = None) -> list[tuple[str, str]]:
    """Validate insets.json against docs/DATA_CONTRACTS.md: shape, box geometry over the real map, figures.

    A missing file is a NOTE (the inset layer stays off); a malformed entry or a box that is not open sea is a FAIL.
    `world` (world.json) is read from `web_dir` when not given — injected by the tests.
    """
    out: list[tuple[str, str]] = []
    path = Path(web_dir) / "insets.json"
    if not path.exists():
        return [("NOTE", "insets.json missing (optional; the San Andrés inset stays off)")]

    def num(v) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [("FAIL", f"insets.json: invalid JSON ({exc})")]
    if not isinstance(doc, dict) or not isinstance(doc.get("insets"), list) or len(doc["insets"]) != 1:
        return [("FAIL", "insets.json: needs an `insets` list of exactly one entry")]
    ins = doc["insets"][0]
    if not isinstance(ins, dict):
        return [("FAIL", "insets.json insets[0]: not an object")]

    required = ("id", "name", "official", "i18n", "box", "polygons", "population", "gdp", "gdp_year",
                "gdp_per_capita", "ipm", "nbi", "municipalities")
    missing = [k for k in required if k not in ins]
    if missing:
        return [("FAIL", f"insets.json insets[0]: missing {', '.join(missing)}")]

    box = ins["box"]
    if not isinstance(box, dict) or not all(num(box.get(k)) for k in ("x", "y", "w", "h")) or box["w"] <= 0 or box["h"] <= 0:
        return [("FAIL", "insets.json insets[0].box: needs numeric x, y and positive w, h")]

    if world is None:
        try:
            world = json.loads((Path(web_dir) / "world.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            world = {}
    if isinstance(world, dict) and "grid" in world:
        try:
            grid = HexGrid(**world["grid"])
        except TypeError:
            out.append(("FAIL", "insets.json: world.json grid is unusable"))
            grid = None
        if grid is not None:
            W, H = SQRT3 * grid.radius, 1.5 * grid.radius
            x0, y0, x1, y1 = box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"]
            if x0 < EDGE_KM or y0 < EDGE_KM or x1 > grid.cols * W - EDGE_KM or y1 > grid.rows * H - EDGE_KM:
                out.append(("FAIL", f"insets.json insets[0].box: not fully inside the map ({x0:.0f},{y0:.0f}"
                                    f"–{x1:.0f},{y1:.0f} vs {grid.cols * W:.0f}×{grid.rows * H:.0f})"))
            if isinstance(world.get("owner"), list) and isinstance(world.get("water"), list) and len(world["owner"]) == grid.size:
                if not _box_is_all_sea(grid, _sea_cells(world, grid), *[box[k] for k in ("x", "y", "w", "h")]):
                    out.append(("FAIL", "insets.json insets[0].box: sits over land or within a cell of the coast"))

    if not isinstance(ins["polygons"], list):
        out.append(("FAIL", "insets.json insets[0].polygons: not a list"))
    else:
        outside = 0
        for ring in ins["polygons"]:
            if not isinstance(ring, list) or len(ring) < 3:
                outside += 1
                continue
            for pt in ring:
                if not (isinstance(pt, list) and len(pt) == 2 and num(pt[0]) and num(pt[1])):
                    outside += 1
                    continue
                if not (box["x"] - 1 <= pt[0] <= box["x"] + box["w"] + 1 and box["y"] - 1 <= pt[1] <= box["y"] + box["h"] + 1):
                    outside += 1
        if outside:
            out.append(("FAIL", f"insets.json insets[0].polygons: {outside} bad points (rings need ≥ 3 points, "
                                "all inside the box)"))

    for key in ("population", "gdp", "gdp_per_capita", "ipm", "nbi"):
        if ins[key] is not None and not num(ins[key]):
            out.append(("FAIL", f"insets.json insets[0].{key}: not a number"))
    if ins["gdp_year"] is not None and not isinstance(ins["gdp_year"], int):
        out.append(("FAIL", "insets.json insets[0].gdp_year: not an integer"))

    municipalities = ins["municipalities"]
    if not isinstance(municipalities, list) or not municipalities:
        out.append(("FAIL", "insets.json insets[0].municipalities: needs the two island municipalities"))
    else:
        for m in municipalities:
            if not isinstance(m, dict) or not (isinstance(m.get("geoid"), str) and m.get("name")):
                out.append(("FAIL", f"insets.json insets[0].municipalities: bad entry {m!r}"))
            elif not (isinstance(m.get("population"), int) and isinstance(m.get("label"), dict)):
                out.append(("FAIL", f"insets.json insets[0].municipalities: {m.get('geoid')} needs int population and a label"))

    if not out:
        out.append(("PASS", "insets.json: box over open sea, polygons inside, figures present"))
    return out
