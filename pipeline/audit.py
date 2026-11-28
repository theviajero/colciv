"""Headline figures per source, as colciv shows them: the left side of the data-truth audit.

`ours_figures(web_dir)` reads only web/data/*.json and returns one entry per figure:
{"id", "source" (a sources.json id), "label" (what exactly the number is), "value", "unit", "year"}.
Later audit steps compare each value with the publisher's own number, so the label says what
is counted, which year, and what is left out. Counts and years in labels come from the data.
`value` is None only where no web file holds the figure (NO_FIELD); nothing is invented.

Command: `uv run python -m pipeline audit` writes docs/audit/ours.json.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .core.paths import ROOT, WEB_DATA

OUT = ROOT / "docs" / "audit" / "ours.json"

# Figures whose source has no field in web/data: the id is kept, the value is null.
NO_FIELD = {
    "dane_gdp_dept_national": ("dane_gdp_dept", "no web file carries departmental GDP by activity"),
    "formal_work_national": ("health_regime", "the formality lens is per hex only; no national figure is written"),
    "saber11_national": ("saber11", "the Saber 11 lens is per hex only; no national figure is written"),
}

FOREST_COVER_IDS = {1, 2, 3}  # forest_deciduous, forest_evergreen, forest_mixed (world.json tables.cover)


def _load(web_dir: Path, name: str):
    return json.loads((web_dir / name).read_text(encoding="utf-8"))


def _fig(id_, source, label, value, unit, year):
    return {"id": id_, "source": source, "label": label, "value": value, "unit": unit, "year": year}


def _single(values):
    """The one value all items share, else None (mixed or missing)."""
    distinct = {v for v in values if v is not None}
    return distinct.pop() if len(distinct) == 1 else None


def _vintage_year(vintages: dict, sid: str) -> int | None:
    """The one year named in a sources.json vintage string ("ANM 2025" -> 2025), else None."""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", vintages.get(sid) or ""))
    return int(years.pop()) if len(years) == 1 else None


def ours_figures(web_dir: Path = WEB_DATA) -> list[dict]:
    web_dir = Path(web_dir)
    vintages = {s["id"]: s.get("vintage") for s in _load(web_dir, "sources.json")}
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
    wonders = _load(web_dir, "wonders.json")["wonders"]
    summary = resources["summary"]["national"]
    land = [i for i, owner in enumerate(world["owner"]) if owner >= 0]

    bogota = cities["11001"]
    all_ages = citizens["national"]["age"]
    mw_types = [k for k, v in summary.items() if v.get("unit") == "MW"]
    mw_total = round(sum(summary[k]["value"] for k in mw_types), 1)
    mw_sites = sum(summary[k]["count"] for k in mw_types)
    forest_hexes = sum(1 for i in land if world["cover"][i] in FOREST_COVER_IDS)
    airports = infra["airports"]
    eldorado = next(a for a in airports if a["id"] == "BOG")
    ports = {p["id"]: p for p in infra["ports"]}
    cartagena = ports["CARTAGENA"]
    oil, coal, gold = summary["oil"], summary["coal_mine"], summary["gold"]
    parks = [w for w in wonders if w["rule"] == "national_park"]
    unesco = [w for w in wonders if w["rule"] == "unesco"]
    ports_year = _single(p["year"] for p in infra["ports"])
    poverty_year = _vintage_year(vintages, "dane_poverty")
    snies_year = _vintage_year(vintages, "snies")
    landcover_year = _vintage_year(vintages, "landcover")
    airports_year = _single(a["year"] for a in airports)

    figs = [
        # Population: citizens.json carries the all-municipality total (dane_ages, includes 88); nation.json excludes 88.
        _fig("pop_national_2025", "dane_ages",
             f"Population {citizens['year']}, DANE projections, all municipalities incl. San Andrés (code 88)",
             all_ages["total"], "people", citizens["year"]),
        _fig("pop_national_nation_json_2025", "dane_population",
             f"Population {nation_year} as totalled in nation.json (national scope): DANE projections, EXCLUDING "
             "San Andrés (code 88)",
             nation["population"], "people", nation_year),
        _fig("pop_bogota_2025", "dane_population",
             f"Population {nation_year}, DANE projections, {bogota['name']} (municipality 11001; cities.json)",
             bogota["population"], "people", nation_year),
        _fig("municipalities_count", "divipola",
             f"Municipalities drawn on the map: {len(counties['rows'])} DIVIPOLA codes in counties.json "
             "(San Andrés, code 88, is not on the map)",
             len(counties["rows"]), "count", _vintage_year(vintages, "divipola")),
        _fig("departments_count", "boundaries",
             f"Departments drawn on the map: {len(states)} entries in states.json, incl. Bogotá D.C., "
             "excl. San Andrés (code 88)",
             len(states), "count", _vintage_year(vintages, "boundaries")),
        _fig("va_national_2024", "dane_value_added",
             f"Municipal value added {nation['gdp_year']} (provisional), national scope: all municipalities excl. San Andrés, "
             "current COP",
             nation["gdp"], "COP", nation["gdp_year"]),
        _fig("va_bogota_2024", "dane_value_added",
             f"Municipal value added {bogota['gdp_year']} (provisional), {bogota['name']}, current COP",
             bogota["gdp"], "COP", bogota["gdp_year"]),
        _fig("ipm_bogota_2018", "dane_poverty",
             f"Multidimensional poverty index (IPM), {bogota['name']}, Censo {poverty_year}, share of population (0-1)",
             bogota["ipm"], "share 0-1", _vintage_year(vintages, "dane_poverty")),
        _fig("ipm_national_2018", "dane_poverty",
             f"Multidimensional poverty index (IPM), national scope excl. San Andrés, Censo {poverty_year}, "
             "share of population (0-1)",
             nation["ipm"], "share 0-1", _vintage_year(vintages, "dane_poverty")),
        _fig("crude_bpd_national", "oil_fields",
             f"Crude oil production {_vintage_year(vintages, 'oil_fields')}, ANH fiscalised: sum over the "
             f"{oil['count']} mapped fields (a mapped subset, not a national total), barrels per day",
             oil["value"], "bpd", _vintage_year(vintages, "oil_fields")),
        # Power: MW of mapped sites only; the vintage mixes WRI 2021 with UPME renewables, so no single year.
        _fig("plants_mw_total", "power_plants",
             f"Capacity of the {mw_sites} power sites on the map: sum of MW (hydro, gas, coal, solar, wind; only "
             f"sites above each type's threshold; no nuclear or battery; mixed vintage: {vintages['power_plants']})",
             mw_total, "MW", None),
        _fig("airport_pax_eldorado", "airports",
             f"Boarding passengers {eldorado['year']} at El Dorado (BOG), Bogotá, Aerocivil origin-destination data",
             eldorado["enplanements"], "passengers", eldorado["year"]),
        _fig("airports_mapped_total", "airports",
             f"Boarding passengers, sum over the {len(airports)} mapped airports (at least 50,000 each; "
             "a mapped subset, not a national total)",
             sum(a["enplanements"] for a in airports), "passengers", airports_year),
        _fig("ports_tonnes_total", "ports",
             f"Tonnes moved {ports_year}, sum over the {len(infra['ports'])} port zones on the map "
             "(the San Andrés zone is not on the map)",
             sum(p["tons"] for p in infra["ports"]), "tonnes", ports_year),
        _fig("ports_cartagena_tonnes", "ports",
             f"Tonnes moved {cartagena['year']}, Cartagena port zone (rank 1 of the {len(infra['ports'])} on the map)",
             cartagena["tons"], "tonnes", cartagena["year"]),
        _fig("runap_pnn_count", "runap",
             f"National natural parks drawn on the map: {len(parks)} (the largest by area, per wonders.json "
             "rules; a subset, not the RUNAP registry total)",
             len(parks), "count", None),
        _fig("unesco_count", "wonders",
             f"UNESCO World Heritage sites drawn on the map: {len(unesco)} (wonders.json rule unesco). "
             "Cited as 'wonders' because no UNESCO entry exists in sources.json",
             len(unesco), "count", None),
        _fig("highest_hex_m", "etopo",
             "Highest hex: maximum of the mean land elevation per hex (world.json elev), metres",
             max(world["elev"][i] for i in land), "m", None),
        _fig("highest_sample_m", "etopo",
             "Highest land sample in any hex (world.json elev_max), metres",
             max(world["elev_max"][i] for i in land), "m", None),
        _fig("median_age_2025", "dane_ages",
             f"Median age {citizens['year']}, DANE projections, all municipalities incl. San Andrés",
             all_ages["median"], "years", citizens["year"]),
        _fig("internet_national", "internet",
             "Fixed internet accesses per resident, national scope excl. San Andrés (MinTIC, latest quarter); "
             "accesses, not households",
             nation["internet"], "accesses per resident", _vintage_year(vintages, "internet")),
        _fig("students_national_2021", "snies",
             f"Higher-education students {snies_year} (SNIES enrolment), national scope excl. San Andrés; "
             "the nation's science yield",
             nation["yields"]["science"], "students", _vintage_year(vintages, "snies")),
        _fig("students_bogota_2021", "snies",
             f"Higher-education students {snies_year} (SNIES enrolment), {bogota['name']}; the city's science yield",
             bogota["yields"]["science"], "students", _vintage_year(vintages, "snies")),
        _fig("coal_mines_tonnes", "mining",
             f"Coal production of the {coal['count']} mapped mines, sum, tonnes per year (ANM royalties; "
             "a mapped subset, not a national total)",
             coal["value"], "tonnes/year", _vintage_year(vintages, "mining")),
        _fig("gold_mines_kg", "mining",
             f"Gold production of the {gold['count']} mapped sites, sum, kg per year (ANM royalties; "
             "a mapped subset, not a national total)",
             gold["value"], "kg/year", _vintage_year(vintages, "mining")),
        _fig("forest_share_hexes", "landcover",
             f"Share of land hexes whose dominant land cover is forest (hex count, not area; ESA WorldCover {landcover_year})",
             round(forest_hexes / len(land), 4), "share 0-1", _vintage_year(vintages, "landcover")),
        _fig("rivers_count", "natural_earth",
             "Rivers drawn on the map (Natural Earth 1:10m, clipped to the map)",
             len(world["rivers"]), "count", None),
        _fig("roads_segments", "natural_earth_roads",
             "Road segments drawn on the map (trunk roads, Natural Earth 1:10m; segments, not kilometres)",
             len(infra["roads"]), "count", None),
        _fig("rail_segments", "natural_earth_roads",
             "Rail segments drawn on the map (Natural Earth 1:10m; segments, not kilometres)",
             len(infra["rail"]), "count", None),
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
