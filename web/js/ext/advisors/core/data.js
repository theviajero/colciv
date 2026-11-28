// The advisors' data model: three "levels" (departments, cities, municipalities; ids states / metros / counties) of rows with typed fields, plus the links
// between rows and the hex map (row → highlight, cell → row). Built once from app.data (counties.json optional).
//
//   level = {id, label, noun, rows: [row], fields: [field], field(key), value(row, key),
//            highlight(rows, opts) → app.state.highlight, rowAtCell(cell) → row | null, focus(row), byKey: Map}
//   row   = {key, name, sub, level, ref, v: {fieldKey: value}}
//   field = {key, label, format, unit, higher_is, source, description, lens?, group, derived?}
import { fin, ratio } from "./util.js";
import { frameBox } from "./frame.js";
import { t } from "../../../i18n.js";

// Municipal columns (counties.json) that have a map lens of the same meaning.
const COUNTY_LENS = {
  density: "density", growth: "growth", urban: "urban", income: "income", poverty: "poverty", nbi: "nbi",
  formality: "formality", internet: "internet", students: "students", saber11: "saber11",
  forest: "forest", crop: "farmland", developed: "developed",
};
// Municipal measures rolled up to departments and cities as population-weighted means (density is people ÷ area).
const ROLLUP = ["density", "formality", "saber11"];
// Rolled-up means that only approximate the area's own value (a mean of municipal averages).
const APPROX = new Set(["saber11"]);
const LAND_KEYS = ["forest", "crop", "grass", "shrub", "wetland", "developed"];
export const LAND_LABEL = new Proxy({
  forest: "Forest", crop: "Cropland", pasture: "Pasture", grass: "Savanna & pasture", shrub: "Scrub & páramo", wetland: "Wetland & mangrove", developed: "Built-up",
}, { get: (o, k) => (typeof k === "string" && o[k] ? t(o[k]) : o[k]) });
export const LAND_COLOR = {
  forest: "#3f7a3a", crop: "#d2c457", pasture: "#93b852", grass: "#b9b06a", shrub: "#c9a874", wetland: "#4f9a86", developed: "#9a8f9e",
};
export { LAND_KEYS };

export function buildData(app) {
  const { cities = [], states = [], nation = {}, counties, resources, sources = [] } = app.data;
  const w = app.w;
  const grid = w.grid;
  const owner = w.raw.owner;
  const countyOf = w.raw.county || [];
  const n = grid.size;

  // --- cell indexes ---------------------------------------------------------------------------------------------
  const stateCells = new Map();
  const countyCells = new Map();
  for (let i = 0; i < n; i++) {
    const o = owner[i];
    if (!(o >= 0)) continue;
    if (!stateCells.has(o)) stateCells.set(o, []);
    stateCells.get(o).push(i);
    const c = countyOf[i];
    if (c >= 0) {
      if (!countyCells.has(c)) countyCells.set(c, []);
      countyCells.get(c).push(i);
    }
  }
  // cell → metro: footprints, smaller metros first so a bigger metro's majority wins; then every city's own cell.
  const cellMetro = new Map();
  for (let k = cities.length - 1; k >= 0; k--) for (const cell of cities[k].footprint || []) cellMetro.set(cell, cities[k]);
  for (const c of cities) if (c.cell != null) cellMetro.set(c.cell, c);

  const srcTitle = new Map(sources.map((s) => [s.id, s]));
  const nat = nation.nation || {};
  const vintage = nation.vintage || "DANE";
  const countyVintage = counties?.vintage || vintage;
  const gy = nat.gdp_year || "";

  // --- fields ---------------------------------------------------------------------------------------------------
  const F = (key, label, format, o = {}) => ({ key, label, format, unit: o.unit || null, higher_is: o.higher_is || "neutral", source: o.source || "", description: o.description || "", lens: o.lens || null, group: o.group || t("Economy"), derived: !!o.derived });
  const G = { people: t("People"), prosperity: t("Prosperity"), knowledge: t("Knowledge"), economy: t("Economy"), land: t("Land"), name: t("Name"), energy: t("Energy") };
  const econFields = () => [
    F("population", t("Population"), "int", { unit: t("people"), source: "dane_population", group: G.people, description: t("Residents ({v}, DANE projections).", { v: vintage }), lens: "density" }),
    F("growth", t("Growth"), "signed", { unit: t("population change"), source: "dane_population", group: G.people, description: t("Population change {y} (DANE projections, same borders both years).", { y: (nat.growth_years || []).join("–") }), lens: "growth" }),
    F("urban", t("Urban"), "pct", { unit: t("share in the municipal seat"), source: "dane_population", group: G.people, description: t("Share of residents living in the municipal seat (cabecera)."), lens: "urban" }),
    F("gdp", t("Value added"), "money", { unit: t("pesos per year"), source: "dane_value_added", description: t("Gross value added {y}, current pesos (DANE municipal value added, summed).", { y: gy }) }),
    F("income", t("Output per person"), "usd", { unit: t("pesos per resident"), higher_is: "good", source: "dane_value_added", group: G.prosperity, description: t("Value added ÷ residents. Output where it is produced, not residents' income."), lens: "income" }),
    F("va_primary", t("Primary value added"), "money", { unit: t("pesos per year"), source: "dane_value_added", description: t("Agriculture, livestock, forestry, fishing and mining (incl. oil).") }),
    F("va_secondary", t("Secondary value added"), "money", { unit: t("pesos per year"), source: "dane_value_added", description: t("Manufacturing, construction, electricity, gas and water.") }),
    F("va_tertiary", t("Tertiary value added"), "money", { unit: t("pesos per year"), source: "dane_value_added", description: t("Commerce, transport, finance, public administration and other services.") }),
    F("primary_share", t("Primary share"), "pct", { unit: t("of value added"), source: "dane_value_added", description: t("Share of value added from primary activities (farming and mining)."), derived: true }),
    F("poverty", t("Poverty (IPM)"), "pct", { unit: t("people in multidimensional poverty"), higher_is: "bad", source: "dane_poverty", group: G.prosperity, description: t("Multidimensional poverty, Censo 2018; for cities and departments the population-weighted mean of their municipalities."), lens: "poverty" }),
    F("nbi", t("Unmet needs (NBI)"), "pct", { unit: t("people with unmet basic needs"), higher_is: "bad", source: "dane_poverty", group: G.prosperity, description: t("Unmet basic needs, Censo 2018 (population-weighted mean of municipalities)."), lens: "nbi" }),
    F("internet", t("Internet"), "pct", { unit: t("fixed accesses per resident"), higher_is: "good", source: "internet", group: G.knowledge, description: t("Fixed internet accesses ÷ residents (MinTIC, latest quarter); ~30 per 100 ≈ every home connected."), lens: "internet" }),
    F("students_n", t("Students"), "int", { unit: t("higher-education students"), source: "snies", group: G.knowledge, description: t("Higher-education students enrolled where the programme is taught (SNIES 2021).") }),
    F("students", t("Students per 1,000"), "float", { unit: t("per 1,000 residents"), higher_is: "good", source: "snies", group: G.knowledge, description: t("Higher-education students per 1,000 residents (SNIES 2021)."), lens: "students", derived: true }),
  ];
  const rollupFields = () => counties ? ROLLUP.map((k) => {
    const f = counties.fields.find((x) => x.key === k);
    if (!f) return null;
    const approx = APPROX.has(k);
    return F(k, f.label + (approx ? " ≈" : ""), f.format, {
      unit: f.unit, higher_is: k === "density" ? "neutral" : "good", source: f.source, group: groupOf(k), lens: COUNTY_LENS[k],
      description: k === "density" ? t("Residents ÷ area, summed over member municipalities ({v}).", { v: countyVintage })
        : t("Rolled up from municipalities as a population-weighted mean{a}.", { a: approx ? t(" (an approximation)") : "" }),
      derived: true,
    });
  }).filter(Boolean) : [];

  // --- roll-ups from municipalities ---------------------------------------------------------------------------------
  const roll = { states: new Map(), metros: new Map() };
  const cRows = [];
  if (counties) {
    const col = Object.fromEntries(counties.columns.map((k, j) => [k, j]));
    counties.rows.forEach((r, i) => cRows.push({ r, i }));
    const add = (map, key, r) => {
      if (key == null) return;
      let a = map.get(key);
      if (!a) map.set(key, (a = { pop: 0, land: 0, s: {}, wt: {} }));
      const pop = r[col.population];
      if (fin(pop)) a.pop += pop;
      if (fin(r[col.land_km2])) a.land += r[col.land_km2];
      for (const k of ROLLUP) {
        if (k === "density" || col[k] == null) continue;
        const v = r[col[k]];
        if (fin(v) && fin(pop) && pop > 0) {
          a.s[k] = (a.s[k] || 0) + v * pop;
          a.wt[k] = (a.wt[k] || 0) + pop;
        }
      }
    };
    for (const { r } of cRows) {
      add(roll.states, r[col.state], r);
      add(roll.metros, r[col.cbsa], r);
    }
  }
  const rolled = (map, key) => {
    const a = map.get(key);
    const out = {};
    if (!a) return out;
    out.density = a.land > 0 ? a.pop / a.land : null;
    out.land_km2 = a.land || null;
    for (const k of ROLLUP) if (k !== "density") out[k] = a.wt[k] ? a.s[k] / a.wt[k] : null;
    return out;
  };

  const econValues = (o) => {
    const g = o.gdp_by_sector || {};
    const gdp = o.gdp ?? o.yields?.gold ?? null;
    const stud = o.yields?.science ?? null;
    return {
      population: o.population ?? null,
      growth: o.growth ?? null,
      urban: o.urban_share ?? null,
      gdp,
      income: o.gdp_per_capita ?? ratio(gdp, o.population),
      va_primary: g.primary ?? null, va_secondary: g.secondary ?? null, va_tertiary: g.tertiary ?? null,
      primary_share: ratio(g.primary, gdp),
      poverty: o.ipm ?? null, nbi: o.nbi ?? null, internet: o.internet ?? null,
      students_n: stud, students: fin(stud) && o.population ? (1000 * stud) / o.population : null,
    };
  };

  // --- resources by place ---------------------------------------------------------------------------------------
  const items = resources?.items || [];
  const typeById = new Map((resources?.types || []).map((t) => [t.id, t]));
  const mwByMetro = new Map(), mwByState = new Map();
  items.forEach((it) => {
    if (typeById.get(it.type)?.unit !== "MW" || !fin(it.value)) return;
    if (it.cbsa) mwByMetro.set(it.cbsa, (mwByMetro.get(it.cbsa) || 0) + it.value);
    if (it.state) mwByState.set(it.state, (mwByState.get(it.state) || 0) + it.value);
  });

  // --- states ---------------------------------------------------------------------------------------------------
  const stateRows = (Array.isArray(states) ? states : []).map((s, idx) => ({
    key: s.abbr, name: s.name, sub: s.abbr, level: "states", ref: idx,
    v: {
      name: s.name, abbr: s.abbr, ...econValues(s), ...rolled(roll.states, s.abbr),
      ...Object.fromEntries(LAND_KEYS.map((k) => [`land_${k}`, s.land?.[k] ?? null])),
      energy_mw: mwByState.get(s.abbr) ?? 0,
    },
  }));
  const landFields = LAND_KEYS.map((k) => F(`land_${k}`, LAND_LABEL[k], "pct", { unit: t("share of land"), source: "landcover", group: G.land, description: t("Share of the land in {what} (ESA WorldCover, mean over the area's hexes).", { what: LAND_LABEL[k].toLowerCase() }), lens: k === "forest" ? "forest" : k === "developed" ? "developed" : k === "crop" ? "farmland" : k === "grass" ? "grassland" : null }));
  const energyField = F("energy_mw", t("Mapped power"), "mw", { unit: t("MW of mapped sites"), source: "power_plants", group: G.energy, description: t("Capacity of the power sites mapped as resources (each type above its size threshold): not the total generating capacity.") });
  const states_ = makeLevel({
    id: "states", label: t("Departments"), noun: t("department"),
    rows: stateRows,
    fields: [F("name", t("Department"), "text", { group: G.name }), ...econFields(), ...rollupFields(), F("land_km2", t("Area"), "km2", { unit: "km²", source: "boundaries", group: G.land, derived: true }), ...landFields, energyField],
    highlight: (rows) => ({ states: new Set(rows.map((r) => r.ref)) }),
    rowAtCell: (cell, byKey) => (owner[cell] >= 0 ? stateRows[owner[cell]] || null : null),
    focus: (row) => app.selectState(row.ref, { fly: true }),
    cellsOf: (row) => stateCells.get(row.ref) || [],
  });

  // --- metros ---------------------------------------------------------------------------------------------------
  const metroRows = cities.map((c) => ({
    key: c.id, name: c.name, sub: (c.states || []).join("–"), level: "metros", ref: c,
    v: {
      name: c.name, states: (c.states || []).join("–"), kind: c.metro ? t("Metropolitan area") : t("Municipality"),
      ...econValues(c), ...rolled(roll.metros, c.id), energy_mw: mwByMetro.get(c.id) ?? 0,
    },
  }));
  const metroByCity = new Map(metroRows.map((r) => [r.ref, r]));
  const metros = makeLevel({
    id: "metros", label: t("Cities"), noun: t("city"),
    rows: metroRows,
    fields: [F("name", t("City"), "text", { group: G.name }), F("states", t("Department"), "text", { group: G.name }), F("kind", t("Type"), "text", { group: G.name, description: t("A legally constituted metropolitan area, or a single municipality with 30,000+ urban residents.") }), ...econFields(), ...rollupFields(), F("land_km2", t("Area"), "km2", { unit: "km²", source: "boundaries", group: G.land, derived: true }), energyField],
    highlight: (rows, o = {}) => {
      const cells = new Set();
      for (const r of rows) for (const c of r.ref.footprint || [r.ref.cell]) cells.add(c);
      return { cells, cities: rows.length <= (o.ringMax ?? 30) ? new Set(rows.map((r) => r.key)) : undefined };
    },
    rowAtCell: (cell) => { const c = cellMetro.get(cell); return c ? metroByCity.get(c) : null; },
    focus: (row) => app.selectCity(row.ref, { fly: true }),
    cellsOf: (row) => row.ref.footprint || [row.ref.cell],
  });

  // --- counties ---------------------------------------------------------------------------------------------------
  let counties_ = null;
  if (counties) {
    const cols = counties.columns;
    const cityName = new Map(cities.map((c) => [c.id, c.name]));
    const countyRows = cRows.map(({ r, i }) => {
      const v = {};
      cols.forEach((k, j) => (v[k] = r[j]));
      v.metro = v.cbsa ? cityName.get(v.cbsa) || null : null;
      return { key: v.geoid, name: shortCounty(v.name), full: v.name, sub: v.state, level: "counties", ref: i, v };
    });
    // counties.json rows follow world.json counties; map by geoid anyway in case they ever diverge.
    const worldIdx = new Map((w.raw.counties || []).map((c, k) => [c.geoid, k]));
    for (const row of countyRows) row.ref = worldIdx.get(row.key) ?? row.ref;
    const rowByWorld = new Map(countyRows.map((r) => [r.ref, r]));
    // Counties smaller than a hex own no cell: counties.json `cell` (the hex nearest the county's centre) stands in.
    const cellsOfRow = (r) => countyCells.get(r.ref) || (Number.isInteger(r.v.cell) ? [r.v.cell] : []);
    const fieldMeta = Object.fromEntries(econFields().map((f) => [f.key, f]));
    const fields = counties.fields.filter((f) => f.key !== "cbsa" && f.key !== "geoid" && f.key !== "cell").map((f) => {
      const m = fieldMeta[f.key];
      const fmt = f.key === "density" || f.key === "saber11" || f.key === "students" ? "float" : f.format === "usd" && f.key === "gdp" ? "money" : f.format;
      return F(f.key, f.key === "name" ? t("Municipality") : f.label, fmt, {
        unit: m?.unit || (f.key === "density" ? t("people / km²") : f.key === "saber11" ? t("average score (0–500)") : null),
        higher_is: m?.higher_is || (["formality", "saber11"].includes(f.key) ? "good" : "neutral"), source: f.source,
        description: f.key === "income" ? t("Value added ÷ residents (DANE). Output where it is produced, not residents' income.")
          : f.key === "formality" ? t("Share of health affiliates in the contributory regime (April 2022): a proxy for formal work.")
            : f.key === "saber11" ? t("Average Saber 11 global score of the municipality's schools (ICFES, 2020-2).")
              : m?.description || "",
        lens: COUNTY_LENS[f.key], group: groupOf(f.key),
      });
    });
    fields.splice(2, 0, F("metro", t("City"), "text", { group: G.name, description: t("The city or metropolitan area the municipality belongs to, if it is one.") }));
    counties_ = makeLevel({
      id: "counties", label: t("Municipalities"), noun: t("municipality"),
      rows: countyRows, fields,
      highlight: (rows) => {
        const cells = new Set();
        for (const r of rows) for (const c of cellsOfRow(r)) cells.add(c);
        return { cells };
      },
      rowAtCell: (cell) => (countyOf[cell] >= 0 ? rowByWorld.get(countyOf[cell]) || null : null),
      focus: (row) => {
        let cells = cellsOfRow(row);
        // A municipality smaller than a hex owns no cell: frame its city instead, or open its department.
        if (!cells.length && row.v.cbsa) cells = cities.find((c) => c.id === row.v.cbsa)?.footprint || [];
        if (!cells.length) {
          const si = (w.raw.states || []).findIndex((s) => s.abbr === row.v.state);
          return si >= 0 ? app.selectState(si, { fly: true }) : null;
        }
        let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
        for (const c of cells) {
          const x = grid.cx(c), y = grid.cy(c);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        const R = grid.R * 6;
        frameBox(app, { x0: x0 - R, y0: y0 - R, x1: x1 + R, y1: y1 + R }, { pad: 24, maxScale: 2.4 });
      },
      cellsOf: (row) => cellsOfRow(row),
    });
  }

  const countiesOffMap = counties_ ? counties_.rows.filter((r) => !counties_.cellsOf(r).length).length : 0; // no hex, not even a stand-in
  return {
    app, nation, nat, vintage, countyVintage, countiesOffMap,
    levels: { states: states_, metros, counties: counties_ },
    stateCells, countyCells, cellMetro, metroByCity,
    items, typeById,
    source: (id) => srcTitle.get(id) || null,
  };
}

/** Municipality names are short already; kept as a hook for tables and chart labels. */
export function shortCounty(name) {
  return String(name || "");
}

function groupOf(k) {
  if (["population", "density", "growth", "urban"].includes(k)) return t("People");
  if (["income", "poverty", "nbi", "formality"].includes(k)) return t("Prosperity");
  if (["internet", "students", "students_n", "saber11"].includes(k)) return t("Knowledge");
  if (["forest", "crop", "developed", "land_km2"].includes(k)) return t("Land");
  if (["name", "state", "metro"].includes(k)) return t("Name");
  if (["gdp"].includes(k)) return t("Economy");
  return t("Other");
}

function makeLevel(def) {
  const fieldByKey = new Map(def.fields.map((f) => [f.key, f]));
  const byKey = new Map(def.rows.map((r) => [r.key, r]));
  return {
    ...def,
    byKey,
    field: (k) => fieldByKey.get(k) || null,
    value: (row, k) => row.v[k] ?? null,
    numericFields: () => def.fields.filter((f) => f.format !== "text"),
    /** Add fields after the fact (optional files that load on demand); a key already present is skipped. */
    addFields(list) {
      for (const f of list) {
        if (fieldByKey.has(f.key)) continue;
        def.fields.push(f);
        fieldByKey.set(f.key, f);
      }
    },
  };
}

// --- fields from files that load on demand ------------------------------------------------------------------------
// The US build added military, districts and citizens columns here. Colombia has none of those files yet, so this
// only loads what it is asked for (missing files are null) and adds no columns.
export async function extendData(data, names) {
  const app = data.app;
  return Object.fromEntries(await Promise.all(names.map(async (n) => [n, await app.loadData(n).catch(() => null)])));
}

/** The highlight for a set of rows of one level, with defaults (gold outline, other land dimmed when asked). */
export function rowsHighlight(level, rows, opts = {}) {
  if (!level || !rows || !rows.length) return null;
  const one = rows.length === 1 ? rows[0] : null;
  const label = opts.label ?? (one ? (one.level === "states" ? one.name : `${one.full || one.name}${one.sub ? `, ${one.sub}` : ""}`) : "");
  return { ...level.highlight(rows, opts), dimOthers: !!opts.dim, color: opts.color, label };
}
