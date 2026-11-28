"""Headline figures per source, as colciv shows them: the left side of the data-truth audit.

`ours_figures(web_dir)` reads only web/data/*.json and returns one entry per figure:
{"id", "source" (a sources.json id), "label" (what exactly the number is), "value", "unit", "year"}.
Later audit steps compare each value with the publisher's own number, so the label says what
is counted, which year, and what is left out. `value` is None only where no web file holds the
figure (see NO_FIELD); nothing is invented.

Command: `uv run python -m pipeline audit` writes docs/audit/ours.json.
"""

from __future__ import annotations

import json
from pathlib import Path

from .core.paths import ROOT, WEB_DATA

OUT = ROOT / "docs" / "audit" / "ours.json"

# Figures whose source has no field in web/data: the id is kept, the value is null.
NO_FIELD = {
    "dane_gdp_dept_national": ("dane_gdp_dept", "no web file carries departmental GDP by activity"),
    "formal_work_national": ("health_regime", "the formality lens is per hex only; no national figure is written"),
    "saber11_national": ("saber11", "the Saber 11 lens is per hex only; no national figure is written"),
}


def _load(web_dir: Path, name: str):
    return json.loads((web_dir / name).read_text(encoding="utf-8"))


def _fig(id_, source, label, value, unit, year):
    return {"id": id_, "source": source, "label": label, "value": value, "unit": unit, "year": year}


def ours_figures(web_dir: Path = WEB_DATA) -> list[dict]:
    web_dir = Path(web_dir)
    nation_doc = _load(web_dir, "nation.json")
    nation = nation_doc["nation"]
    nation_year = nation_doc["year"]
    cities = {c["id"]: c for c in _load(web_dir, "cities.json")}
    states = _load(web_dir, "states.json")
    counties = _load(web_dir, "counties.json")
    world = _load(web_dir, "world.json")
    citizens = _load(web_dir, "citizens.json")
    resources = _load(web_dir, "resources.json")
    infra = _load(web_dir, "infrastructure.json")
    wonders = _load(web_dir, "wonders.json")
    summary_national = resources["summary"]["national"]
    land = [i for i, owner in enumerate(world["owner"]) if owner >= 0]

    bogota = cities["11001"]
    mw_types = [k for k, v in summary_national.items() if v.get("unit") == "MW"]
    mw_total = round(sum(summary_national[k]["value"] for k in mw_types), 1)
    forest_ids = {1, 2, 3}  # deciduous, evergreen, mixed (world.json tables.cover)
    forest_hexes = sum(1 for i in land if world["cover"][i] in forest_ids)
    all_ages = citizens["national"]["age"]
    eldorado = next(a for a in infra["airports"] if a["id"] == "BOG")
    coal = summary_national["coal_mine"]

    figs = [
        _fig("pop_national_2025", "dane_ages",
             "Population 2025, DANE projections, all municipalities incl. San Andrés (codes 88001, 88564)",
             all_ages["total"], "people", citizens["year"]),
        _fig("pop_national_nation_json_2025", "dane_population",
             "Population 2025 as totalled in nation.json: DANE projections, EXCLUDING San Andrés (88), "
             "although nation.json's note says it is included",
             nation["population"], "people", nation_year),
        _fig("pop_bogota_2025", "dane_population",
             "Population 2025, DANE projections, Bogotá D.C. (municipality 11001)",
             bogota["population"], "people", nation_year),
        _fig("municipalities_count", "divipola",
             "Municipalities drawn on the hex map (DIVIPOLA codes in counties.json); excludes San Andrés' 2 "
             "and municipality 27493, which DANE has but the map does not",
             len(counties["rows"]), "municipalities", None),
        _fig("departments_count", "boundaries",
             "Departments on the hex map incl. Bogotá D.C., excl. San Andrés (states.json)",
             len(states), "departments", None),
        _fig("va_national_2024", "dane_value_added",
             "Municipal value added 2024 (provisional), all municipalities excl. San Andrés, current COP",
             nation["gdp"], "COP", nation["gdp_year"]),
        _fig("ipm_bogota_2018", "dane_poverty",
             "Multidimensional poverty index (IPM), Bogotá D.C., Censo 2018, share of population (0-1)",
             bogota["ipm"], "share 0-1", 2018),
        _fig("ipm_national_2018", "dane_poverty",
             "Multidimensional poverty index (IPM), nation excl. San Andrés, Censo 2018, share of population (0-1)",
             nation["ipm"], "share 0-1", 2018),
        _fig("crude_bpd_national", "oil_fields",
             "Crude oil production 2025, ANH fiscalised, sum of the mapped fields (63 on the map), barrels per day",
             summary_national["oil"]["value"], "barrels/day", 2025),
        _fig("plants_mw_total", "power_plants",
             "Capacity of the power plants on the map, sum of MW (hydro, gas, coal, solar, wind; only sites "
             "above each type's threshold; no nuclear or battery; WRI 2021 + UPME renewables)",
             mw_total, "MW", None),
        _fig("airport_pax_eldorado", "airports",
             "Boarding passengers 2025 at El Dorado (BOG), Bogotá, Aerocivil origin-destination data",
             eldorado["enplanements"], "passengers", eldorado["year"]),
        _fig("ports_tonnes_total", "ports",
             "Tonnes moved 2025, sum of the 11 port zones on the map (the San Andrés zone is not on the map)",
             sum(p["tons"] for p in infra["ports"]), "tonnes", 2025),
        _fig("runap_pnn_count", "runap",
             "National natural parks drawn on the map: the 10 largest by area from RUNAP, not the registry total",
             sum(1 for w in wonders["wonders"] if w["rule"] == "national_park"), "parks", None),
        _fig("unesco_count", "wonders",
             "UNESCO World Heritage sites drawn on the map (wonders.json rule unesco; no UNESCO entry in sources.json)",
             sum(1 for w in wonders["wonders"] if w["rule"] == "unesco"), "sites", None),
        _fig("highest_hex_m", "etopo",
             "Highest hex: maximum of the mean land elevation per hex (world.json elev), metres",
             max(world["elev"][i] for i in land), "m", None),
        _fig("highest_sample_m", "etopo",
             "Highest land sample in any hex (world.json elev_max), metres",
             max(world["elev_max"][i] for i in land), "m", None),
        _fig("median_age_2025", "dane_ages",
             "Median age 2025, DANE projections, all municipalities incl. San Andrés",
             all_ages["median"], "years", citizens["year"]),
        _fig("internet_national", "internet",
             "Fixed internet accesses per resident, nation excl. San Andrés (MinTIC 2026 Q2); accesses, not households",
             nation["internet"], "accesses per resident", 2026),
        _fig("students_national_2021", "snies",
             "Higher-education students 2021 (SNIES enrolment), nation excl. San Andrés; the nation's science yield",
             nation["yields"]["science"], "students", 2021),
        _fig("coal_mines_tonnes", "mining",
             "Coal production of the 35 mapped mines, sum, tonnes per year (ANM 2025 royalties)",
             coal["value"], "tonnes/year", 2025),
        _fig("forest_share_hexes", "landcover",
             "Share of land hexes whose dominant land cover is forest (hex count, not area; ESA WorldCover 2021)",
             round(forest_hexes / len(land), 4), "share 0-1", 2021),
        _fig("rivers_count", "natural_earth",
             "Rivers drawn on the map (Natural Earth 1:10m, clipped to the map)",
             len(world["rivers"]), "rivers", None),
        _fig("roads_segments", "natural_earth_roads",
             "Road segments drawn on the map (trunk roads, Natural Earth 1:10m; not kilometres)",
             len(infra["roads"]), "segments", None),
        _fig("rail_segments", "natural_earth_roads",
             "Rail segments drawn on the map (Natural Earth 1:10m; not kilometres)",
             len(infra["rail"]), "segments", None),
    ]
    for id_, (source, reason) in NO_FIELD.items():
        figs.append(_fig(id_, source, f"No value: {reason}", None, "", None))
    return figs


def cmd_audit(out: Path = OUT) -> list[dict]:
    figs = ours_figures(WEB_DATA)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(figs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[audit] {len(figs)} figures -> {out}")
    return figs
