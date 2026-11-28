// The city screen: a docked dashboard (a bottom sheet on phones) with the header, Citizens (residents by age from
// citizens.json, living conditions, member municipalities), Economy (value added and its three activity groups),
// Resources and Compare. Plain HTML strings + inline SVG charts; render(el, model, handlers) fills `el`. The
// citizens file loads on demand (h.loadData) and fills its section when it arrives. Colombia publishes no
// municipal occupation or establishment-jobs tables, so the US version's Workforce and Districts sections are gone.
import { esc, int, pct } from "../../format.js";
import { t } from "../../i18n.js";
import { compact, money, popShort, yieldValue } from "./fmt.js";
import { icon, glyph } from "../../ui/icon.js";
import { css } from "../../color.js";
import { isCapital } from "../../world.js";
import { sparkline, meter, bar } from "./charts.js";
import { popSeries, rankCount, resourceValue, LAND } from "./model.js";
import { citizensHtml, mountCitizens } from "./citizens.js";

const TABS = [
  ["citizens", "Citizens", "pop"],
  ["economy", "Economy", "y-gold"],
  ["resources", "Resources", "resources"],
  ["compare", "Compare", "layers"],
];

const signed = (g, d = 1) => (g == null ? "–" : `${g >= 0 ? "+" : "−"}${pct(Math.abs(g), d)}`);
const rankCache = new WeakMap();
function countOf(cities, key) {
  let m = rankCache.get(cities);
  if (!m) rankCache.set(cities, (m = new Map()));
  if (!m.has(key)) m.set(key, rankCount(cities, key));
  return m.get(key);
}

function rankBadge(rank, of, label, tip) {
  if (rank == null) return "";
  const tier = rank <= 10 ? "gold" : rank <= 50 ? "silver" : "bronze";
  return `<div class="cv-rank ${tier}" title="${esc(tip || t("{label}: #{rank} of {of} cities (1 = highest)", { label, rank, of }))}">
    <span class="cv-medal">#${rank}</span><span class="cv-rank-l">${esc(label)}</span></div>`;
}

function lqBadge(lq) {
  if (lq == null) return "";
  const tip = t("This share is {x}× the national share", { x: lq.toFixed(2) });
  const cls = lq >= 1.25 ? "hi" : lq <= 0.75 ? "lo" : "mid";
  return `<span class="cv-lq ${cls}" title="${esc(tip)}">×${lq.toFixed(1)}</span>`;
}

function medallion(id, fallback, bg, size = 18) {
  return `<span class="cv-med" style="--bg:${esc(bg)}">${icon(id, fallback, { size })}</span>`;
}

// --- header --------------------------------------------------------------------------------------------------------
function header(m) {
  const c = m.city, n = m.nation.nation;
  const cities = m.cityList;
  const col = css(m.stateRGB);
  const chips = m.states.map((s) => (s.index >= 0
    ? `<button class="chip" data-state="${s.index}" title="${esc(t("Open {name}", { name: s.name }))}">${esc(s.name)}</button>`
    : `<span class="chip">${esc(s.abbr)}</span>`)).join("");
  const g = Number.isFinite(c.growth) ? c.growth : null;
  const yrs = Array.isArray(c.growth_years) ? c.growth_years : null;
  const growth = g == null ? "" : `<span class="cv-growth ${g >= 0 ? "good" : "bad"}" title="${esc(t("Population change {period}, DANE projections. Colombia: {g}", { period: yrs ? `${yrs[0]}–${yrs[1]}` : "", g: signed(n.growth) }))}">${g >= 0 ? "▲" : "▼"} ${pct(Math.abs(g))}${yrs ? ` <small>${esc(t("since {y}", { y: yrs[0] }))}</small>` : ""}</span>`;
  const perCap = c.gdp != null && c.population ? c.gdp / c.population : null;
  const r = c.ranks || {};
  const N = (k) => countOf(cities, k);
  return `
  <div class="sheet-grip cv-grip" aria-hidden="true"></div>
  <header class="cv-head" style="--sc:${col}">
    <div class="cv-ribbon" aria-hidden="true"></div>
    <button class="icon-btn cv-close" data-close aria-label="${esc(t("Close the City View (Esc)"))}" title="${esc(t("Back to the map (Esc)"))}">${icon("close", "✕", { size: 13 })}</button>
    <div class="cv-kind">${esc(t("City View"))} · ${esc(c.metro ? t("Metropolitan area") : t("Municipality"))}</div>
    <div class="cv-title">
      <div class="cv-crest" aria-hidden="true"><span>${esc(popShort(c.population))}</span></div>
      <div class="cv-tt">
        <h2 class="cv-name" tabindex="-1">${isCapital(c) ? `<span class="cv-cap" title="${esc(t("National capital"))}">★</span> ` : ""}${esc(c.name)}</h2>
        <div class="cv-full">${esc(c.full || "")}</div>
        <div class="cv-typeslot" data-ctype></div>
        ${chips ? `<div class="chips">${chips}</div>` : ""}
      </div>
    </div>
    <div class="cv-headline">
      <div class="cv-big"><span class="lbl">${icon("pop", "👥", { size: 13 })} ${esc(t("Population"))}</span><b>${int(c.population)}</b>${growth}</div>
      <div class="cv-big"><span class="lbl">${icon("y-gold", "💰", { size: 13 })} ${esc(t("Value added"))}${c.gdp_year ? ` ${c.gdp_year}` : ""}</span><b>${money(c.gdp)}</b>${
        perCap != null ? `<span class="cv-sub">${esc(t("{v} per person", { v: money(perCap) }))}</span>` : ""}</div>
    </div>
    <div class="cv-ranks" aria-label="${esc(t("Ranks among {n} cities", { n: cities.length }))}">
      ${rankBadge(r.population, N("population"), t("Population"))}
      ${rankBadge(r.gdp, N("gdp"), t("Value added"))}
      ${rankBadge(r.gdp_per_capita, N("gdp_per_capita"), t("Per person"))}
      ${rankBadge(r.growth, N("growth"), t("Growth"), r.growth != null ? t("Growth: #{r} of {n} (1 = fastest growing)", { r: r.growth, n: N("growth") }) : "")}
    </div>
  </header>
  <nav class="cv-tabs" aria-label="${esc(t("City View sections"))}">
    ${TABS.map(([id, label, ic]) => `<button type="button" data-tab="${id}">${icon(ic, "•", { size: 14 })}<span>${esc(t(label))}</span></button>`).join("")}
  </nav>`;
}

// --- citizens ------------------------------------------------------------------------------------------------------
function citizens(m) {
  const c = m.city, n = m.nation.nation;
  const series = popSeries(c);
  const ch = series.length >= 2 ? series.at(-1).value / series[0].value - 1 : null;
  // sub: the small line beside the value; by default the national value, left out when there is none.
  const row = (ic, fb, label, v, nat, fmt, better, max, sub = nat != null ? `COL ${fmt(nat)}` : "", tick = nat) => `
    <div class="cv-stat">
      <div class="cv-stat-top"><span class="sl">${icon(ic, fb, { size: 14 })}${esc(label)}</span>
        <span class="sv"><b>${v == null ? "–" : fmt(v)}</b>${sub ? `<small>${sub}</small>` : ""}</span></div>
      ${meter(v, tick, max ?? Math.max(v || 0, nat || 0) * 1.35, better)}
    </div>`;
  const per100 = (x) => (x == null ? "–" : (x * 100).toFixed(1).replace(".", t(".")));
  const studentsPer1000 = (o) => (o?.yields?.science != null && o.population ? (o.yields.science / o.population) * 1000 : null);
  const s1000 = (x) => (x == null ? "–" : Math.round(x).toString());
  const multi = m.tiles.length > 1;
  const tilesNote = multi
    ? t("On the map each hex of the city shows <b>≈ residents</b> (municipal population density × hex area, an estimate) and its <b>main land use</b> (share of the hex's land)") +
      (m.residentsSum > 0 ? t(". Together the {n} hexes hold about {p} people by that estimate", { n: m.tiles.length, p: compact(m.residentsSum) }) : "") + "."
    : t("This city fits inside one map hex (about {a} km²), shown with its city.", { a: compact(m.hexArea) });
  const nMembers = (c.counties || []).length;
  return `
  <section class="cv-sec" id="cv-citizens" data-sec="citizens" aria-labelledby="cv-h-citizens">
    <h3 id="cv-h-citizens">${icon("pop", "👥", { size: 15 })}${esc(t("Citizens"))}</h3>
    <div class="cv-citizens" data-citizens>${citizensHtml(m, undefined)}</div>
    <h4 class="cv-h4">${esc(t("Population"))}</h4>
    <div class="cv-card">
      <div class="cv-card-h"><span>${esc(t("Population"))} ${series.length ? `${series[0].year}–${series.at(-1).year}` : ""}</span>${
        ch != null ? `<span class="${ch >= 0 ? "good" : "bad"}">${signed(ch)}</span>` : ""}</div>
      ${sparkline(series, { fmt: (v) => popShort(v), title: t("Population of {name} by year", { name: c.name }) })}
      <p class="cv-note">${esc(t("DANE population projections (CNPV 2018 base), on today's municipal borders; 2026 is a projection."))}</p>
    </div>
    <h4 class="cv-h4">${esc(t("Living conditions"))} <span class="muted">${esc(t("bar tick = Colombia"))}</span></h4>
    <div class="cv-stats">
      ${row("l-developed", "🏙️", t("Lives in the urban seat"), c.urban_share, n.urban_share, (x) => pct(x), null, 1)}
      ${row("l-income", "💵", t("Value added per person"), c.gdp_per_capita, n.gdp_per_capita, money, "high")}
      ${row("l-poverty", "🥣", t("Multidimensional poverty (IPM 2018)"), c.ipm, n.ipm, (x) => pct(x), "low", 1)}
      ${row("l-home", "🏚️", t("Unmet basic needs (NBI 2018)"), c.nbi, n.nbi, (x) => pct(x), "low")}
      ${row("l-broadband", "📡", t("Fixed internet per 100 people"), c.internet, n.internet, per100, "high")}
      ${row("l-degrees", "🎓", t("Higher-education students per 1,000"), studentsPer1000(c), studentsPer1000(n), s1000, "high")}
    </div>
    <p class="cv-note">${esc(t("COL = Colombia: the population-weighted average of its municipalities. Poverty figures are from the 2018 census, the latest municipal ones."))}</p>
    <div class="cv-legend-tiles">${tileLegend(m)}<p>${tilesNote}</p></div>
    <h4 class="cv-h4">${esc(t("Municipalities"))} <span class="muted">(${nMembers})</span></h4>
    <div class="cv-counties" data-counties><p class="muted cv-note">${esc(t("Loading municipalities…"))}</p></div>
  </section>`;
}

function tileLegend(m) {
  const counts = new Map();
  for (const t of m.tiles) if (t.land) counts.set(t.land.key, (counts.get(t.land.key) || 0) + 1);
  return `<div class="cv-tl">${LAND.filter((g) => counts.has(g.key)).map((g) =>
    `<span class="cv-tl-i"><i style="background:${esc(m.landColor(g.key))}"></i>${esc(t(g.label))} <small>${counts.get(g.key)}</small></span>`).join("")}</div>`;
}

export function countiesTable(m, data) {
  const c = m.city;
  if (!data || !Array.isArray(data.rows)) return `<p class="muted cv-note">${esc(t("Municipality table not available."))}</p>`;
  const col = Object.fromEntries(data.columns.map((k, j) => [k, j]));
  const want = new Set(c.counties || []);
  const rows = data.rows.filter((r) => want.has(r[col.geoid])).sort((a, b) => (b[col.population] || 0) - (a[col.population] || 0));
  if (!rows.length) return `<p class="muted cv-note">${esc(t("No municipality rows for this city."))}</p>`;
  const maxPop = rows[0][col.population] || 1;
  const show = rows.slice(0, 10);
  const v = (r, k, f) => (col[k] != null && r[col[k]] != null ? f(r[col[k]]) : "–");
  return `<div class="cv-ctable cv-mtable" role="table" aria-label="${esc(t("Municipalities"))}">
    <div class="cv-cr cv-cr-h" role="row"><span role="columnheader">${esc(t("Municipality"))}</span><span role="columnheader">${esc(t("People"))}</span><span role="columnheader" title="${esc(t("Multidimensional poverty (IPM 2018)"))}">IPM</span><span role="columnheader" title="${esc(t("Fixed internet per 100 people"))}">${esc(t("Internet"))}</span><span role="columnheader" title="${esc(t("Saber 11: average global score (0–500)"))}">Saber 11</span></div>
    ${show.map((r) => `<div class="cv-cr" role="row">
      <span role="cell" class="cv-cn">${esc(r[col.name])}${bar(r[col.population] / maxPop, "var(--sc, #c9a45c)")}</span>
      <span role="cell">${compact(r[col.population])}</span>
      <span role="cell">${v(r, "poverty", (x) => pct(x, 0))}</span>
      <span role="cell">${v(r, "internet", (x) => (x * 100).toFixed(0))}</span>
      <span role="cell">${v(r, "saber11", (x) => Math.round(x))}</span></div>`).join("")}
    ${rows.length > show.length ? `<p class="muted cv-note">${esc(t("and {n} more.", { n: rows.length - show.length }))}</p>` : ""}
    <p class="cv-note">${esc(t("DANE projections ({v}); IPM: Censo 2018; internet: MinTIC accesses per 100 residents; Saber 11: ICFES 2020-2, by school.", { v: data.vintage || "" }))}</p>
  </div>`;
}

// --- economy -------------------------------------------------------------------------------------------------------
function economy(m) {
  const c = m.city, nat = m.nation, n = nat.nation;
  const r = c.ranks || {};
  const cities = m.cityList;
  const perCap = c.gdp != null && c.population ? c.gdp / c.population : null;
  const natPerCap = n.gdp && n.population ? n.gdp / n.population : null;
  const yields = nat.yields.map((y) => {
    const v = c.yields?.[y.key];
    const rk = r[y.key];
    return `<div class="cv-yield" style="--yc:${esc(y.color)}" title="${esc(y.label)}: ${esc(y.description || "")}">
      <div class="ico">${glyph(y, 20)}</div><div class="val">${yieldValue(y, v)}</div>
      <div class="lbl">${esc(y.label)}</div>
      ${rk != null ? `<div class="rk">#${rk} <small>${esc(t("of {n}", { n: countOf(cities, y.key) }))}</small></div>` : ""}</div>`;
  }).join("");
  const gi = m.gdpInds;
  const maxShare = gi.length ? Math.max(...gi.map((d) => Math.max(d.share, d.natShare))) : 1;
  const gdpRow = (d) => `<div class="cv-ind" title="${esc(t("{label}: {v} ({s} of the city's value added; Colombia {ns})", { label: d.label, v: money(d.value), s: pct(d.share), ns: pct(d.natShare) }))}">
      <span class="cv-ind-ic" style="--bg:${esc(d.color)}">${icon(d.icon, d.emoji, { size: 13 })}</span>
      <span class="cv-ind-n">${esc(d.short)}${lqBadge(d.lq)}</span>
      <span class="cv-ind-v">${money(d.value)} <small>${pct(d.share, 0)}</small></span>
      ${bar(d.share / maxShare, d.lq != null && d.lq >= 1.25 ? "#9fd76a" : "#c9a45c", d.natShare / maxShare)}
    </div>`;
  return `
  <section class="cv-sec" id="cv-economy" data-sec="economy" aria-labelledby="cv-h-economy">
    <h3 id="cv-h-economy">${icon("y-gold", "💰", { size: 15 })}${esc(t("Economy"))}</h3>
    <div class="cv-gdp">
      <div><span class="lbl">${esc(t("Value added"))}${c.gdp_year ? ` (${c.gdp_year})` : ""}</span><b>${money(c.gdp)}</b>${r.gdp != null ? `<small>#${r.gdp} ${esc(t("of {n}", { n: countOf(cities, "gdp") }))}</small>` : ""}</div>
      <div><span class="lbl">${esc(t("Per person"))}</span><b>${money(perCap)}</b>${
        natPerCap ? `<small class="${perCap >= natPerCap ? "good" : "bad"}">COL ${money(natPerCap)}</small>` : ""}</div>
      <div><span class="lbl">${esc(t("Share of Colombia"))}</span><b>${c.gdp != null && n.gdp ? pct(c.gdp / n.gdp, 2) : "–"}</b><small>${esc(t("{p} of people", { p: pct(c.population / n.population, 2) }))}</small></div>
    </div>
    <h4 class="cv-h4">${esc(t("Yields"))} <span class="muted">${esc(t("rank among cities"))}</span></h4>
    <div class="cv-yields">${yields}</div>
    <h4 class="cv-h4">${esc(t("Value added by activity"))} <span class="muted">${esc(t("tick = national share"))}</span></h4>
    ${gi.length ? `<div class="cv-inds">${gi.map(gdpRow).join("")}</div>` : `<p class="muted cv-note">${esc(t("No value-added breakdown for this city."))}</p>`}
    <p class="cv-note">${esc(t("{v}, current pesos, counted where the work is done; shares are of the city's total value added. ×N = the activity's share compared with its share of Colombia's value added. Oil and mining count as primary activities.", { v: nat.gdp_vintage || "DANE" }))}</p>
  </section>`;
}

// --- resources -----------------------------------------------------------------------------------------------------
function resources(m) {
  const list = m.sites.map((s, k) => {
    const ty = s.type;
    const val = resourceValue(s.item, ty, compact);
    return `<button type="button" class="cv-site" data-site="${k}" title="${esc(t("Fly to {name}", { name: s.item.name }))}">
      <span class="cv-med" style="--bg:${esc(ty?.color || "#3a4a5e")}">${glyph(ty, 16)}</span>
      <span class="cv-site-t"><b>${esc(s.item.name)}</b><small>${esc(ty?.name || s.item.type)}${s.item.state ? ` · ${esc(s.item.state)}` : ""}</small>
        ${s.item.detail ? `<small class="cv-site-d">${esc(s.item.detail)}</small>` : ""}</span>
      <span class="cv-site-v">${esc(val)}<i aria-hidden="true">›</i></span>
    </button>`;
  }).join("");
  const cats = {};
  for (const s of m.sites) cats[s.type?.category || "other"] = (cats[s.type?.category || "other"] || 0) + 1;
  const mw = m.sites.filter((s) => s.type?.unit === "MW").reduce((a, s) => a + (s.item.value || 0), 0);
  const summary = m.sites.length
    ? `<p class="cv-lead">${esc(m.sites.length === 1 ? t("1 mapped site") : t("{n} mapped sites", { n: m.sites.length }))}${
      mw ? ` · ${esc(t("{v} of mapped generating capacity", { v: mw >= 1000 ? `${(mw / 1000).toFixed(1)} GW` : `${Math.round(mw)} MW` }))}` : ""}. ${esc(t("Click one to fly there."))}</p>`
    : `<p class="muted cv-note">${esc(t("No mapped resource sites in this city. Only large sites are mapped (each type has a size threshold)."))}</p>`;
  return `
  <section class="cv-sec" id="cv-resources" data-sec="resources" aria-labelledby="cv-h-resources">
    <h3 id="cv-h-resources">${icon("resources", "⛏️", { size: 15 })}${esc(t("Resources"))}</h3>
    ${summary}
    <div class="cv-sites">${list}</div>
    ${m.sites.length ? `<p class="cv-note">${esc(t("Sites whose hex centre lies in one of the city's municipalities. Mapped sites only, not the city's full capacity."))}</p>` : ""}
  </section>`;
}

// --- compare -------------------------------------------------------------------------------------------------------
const perCapOf = (c) => (c.gdp != null && c.population ? c.gdp / c.population : null);
const COMPARE = {
  size: [
    ["Population", (c) => c.population, (v) => popShort(v)],
    ["Per person", perCapOf, money],
    ["Growth", (c) => (Number.isFinite(c.growth) ? c.growth : null), (v) => signed(v)],
    ["Urban", (c) => c.urban_share, (v) => pct(v, 0)],
  ],
  living: [
    ["IPM", (c) => c.ipm, (v) => pct(v, 0)],
    ["NBI", (c) => c.nbi, (v) => pct(v, 0)],
    ["Internet", (c) => c.internet, (v) => (v * 100).toFixed(0)],
    ["Students", (c) => (c.yields?.science != null && c.population ? (c.yields.science / c.population) * 1000 : null), (v) => Math.round(v).toString()],
  ],
};

export function compareTable(m, set = "size") {
  const rows = [m.city, ...m.peers];
  const cols = COMPARE[set] || COMPARE.size;
  const max = cols.map(([, f]) => Math.max(...rows.map((c) => Math.abs(f(c) ?? 0))) || 1);
  return `<div class="cv-cmp" role="table" aria-label="${esc(t("{name} and its peers", { name: m.city.name }))}">
    <div class="cv-cmp-r cv-cmp-h" role="row"><span role="columnheader">${esc(t("City"))}</span>${cols.map(([l]) => `<span role="columnheader">${esc(t(l))}</span>`).join("")}</div>
    ${rows.map((c, k) => `<div class="cv-cmp-r${k === 0 ? " me" : ""}" role="row">
      <span role="cell">${k === 0 ? `<b class="cv-cmp-n">${esc(c.name)}</b>` : `<button type="button" class="cv-cmp-n" data-peer="${esc(c.id)}" title="${esc(t("Open {name} in the City View", { name: c.full || c.name }))}">${esc(c.name)}</button>`}<small>${esc((c.states || []).join("–"))}</small></span>
      ${cols.map(([, f, fmt], j) => {
        const v = f(c);
        const col = v != null && v < 0 ? "#f08a6a" : k === 0 ? "#ecd08e" : "#8fa6bd";
        return `<span role="cell"><em>${v == null ? "–" : esc(fmt(v))}</em>${bar(v == null ? 0 : Math.abs(v) / max[j], col)}</span>`;
      }).join("")}
    </div>`).join("")}
  </div>`;
}

function compare(m) {
  return `
  <section class="cv-sec" id="cv-compare" data-sec="compare" aria-labelledby="cv-h-compare">
    <h3 id="cv-h-compare">${icon("layers", "⚖️", { size: 15 })}${esc(t("Compare"))}</h3>
    <p class="cv-lead">${esc(t("The {n} cities closest in population. Click one to open it.", { n: m.peers.length }))}</p>
    <div class="cv-seg" role="group" aria-label="${esc(t("Metrics"))}">
      <button type="button" data-set="size" aria-pressed="true">${esc(t("Size & wealth"))}</button>
      <button type="button" data-set="living" aria-pressed="false">${esc(t("Living conditions"))}</button>
    </div>
    <p class="cv-note">${esc(t("IPM and NBI: share of people (Censo 2018); Internet: fixed accesses per 100 residents; Students: higher education per 1,000 residents."))}</p>
    <div data-compare>${compareTable(m, "size")}</div>
  </section>`;
}

function footer(m) {
  const nat = m.nation;
  return `<div class="cv-foot">${esc(t("Sources: DANE population projections and municipal value added ({g}); Censo 2018 (IPM, NBI); MinTIC; SNIES; ICFES; WRI, UPME, ANH and ANM sites. Ranks are among all {n} cities on the map.", { g: nat.gdp_vintage || "", n: m.cityList.length }))}
    <a href="#" data-pedia>${esc(t("Almanac"))} ›</a></div>`;
}

/**
 * Fill the dock. handlers: {onClose, onState(idx), onPeer(id), onSite(site), onSiteHover(site|null), onPedia,
 * loadCounties() → Promise<counties.json|null>, loadData(name) → Promise<data|null>, onDistricts(list)} (the
 * metro's districts once districts.json is in, for the map plaques).
 */
/**
 * Scrolls the dock to a section (its tab id, e.g. "districts"). Citizens and districts arrive later and change the
 * heights above, so the section is re-aligned as they do, for up to 4 s or until the user scrolls themselves.
 */
export function goToSection(el, id) {
  const sec = el?.querySelector(`[data-sec="${id}"]`);
  if (!sec) return false;
  const align = () => {
    const nav = el.querySelector(".cv-tabs");
    el.scrollTop = Math.max(0, sec.offsetTop - (nav?.offsetHeight || 0) - 4);
    el.onscroll?.(); // the tab spy (a scroll event is not always sent for a programmatic jump)
  };
  align();
  let ro = null;
  const stop = () => {
    ro?.disconnect();
    ro = null;
    for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.removeEventListener(t, stop);
  };
  for (const t of ["wheel", "touchstart", "keydown", "pointerdown"]) el.addEventListener(t, stop, { passive: true });
  if (typeof ResizeObserver === "function") {
    ro = new ResizeObserver(() => { if (sec.isConnected) align(); else stop(); });
    for (const c of el.children) ro.observe(c);
  }
  setTimeout(stop, 4000);
  return true;
}

export function render(el, m, h) {
  el.classList.add("cv-dock");
  el.style.setProperty("--sc", css(m.stateRGB));
  el.innerHTML = header(m) + citizens(m) + economy(m) + resources(m) + compare(m) + footer(m);
  el.scrollTop = 0;

  el.querySelector("[data-close]").onclick = () => h.onClose();
  el.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => h.onState(+b.dataset.state)));
  el.querySelector("[data-pedia]").onclick = (e) => { e.preventDefault(); h.onPedia(); };

  // Sites: hover lights the hex on the map, click flies there.
  el.querySelectorAll("[data-site]").forEach((b) => {
    const s = m.sites[+b.dataset.site];
    b.onclick = () => h.onSite(s);
    b.onmouseenter = b.onfocus = () => h.onSiteHover(s);
    b.onmouseleave = b.onblur = () => h.onSiteHover(null);
  });

  // Compare: metric sets and peer links (delegated, the table is re-rendered).
  const cmp = el.querySelector("[data-compare]");
  el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => {
    el.querySelectorAll("[data-set]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cmp.innerHTML = compareTable(m, b.dataset.set);
  }));
  cmp.addEventListener("click", (e) => {
    const b = e.target.closest("[data-peer]");
    if (b) h.onPeer(b.dataset.peer);
  });

  // Tabs scroll to their section; the active tab follows the scroll position.
  const nav = el.querySelector(".cv-tabs");
  const tabs = [...el.querySelectorAll("[data-tab]")];
  const secs = tabs.map((t) => el.querySelector(`[data-sec="${t.dataset.tab}"]`));
  tabs.forEach((t, k) => (t.onclick = () => {
    const top = secs[k].offsetTop - nav.offsetHeight - 4;
    el.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }));
  const spy = () => {
    const y = el.scrollTop + nav.offsetHeight + 24;
    let k = 0;
    secs.forEach((s, j) => { if (s.offsetTop <= y) k = j; });
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) k = secs.length - 1;
    tabs.forEach((t, j) => t.classList.toggle("on", j === k));
  };
  el.onscroll = spy;
  spy();

  // Citizens arrive with their file (loaded once, on demand).
  const czHost = el.querySelector("[data-citizens]");
  Promise.resolve(h.loadData?.("citizens")).then((data) => {
    if (!czHost.isConnected) return;
    czHost.innerHTML = citizensHtml(m, data ?? null);
    mountCitizens(czHost, m, data);
  }, () => { if (czHost.isConnected) czHost.innerHTML = citizensHtml(m, null); });
  // Member municipalities arrive with counties.json (loaded once, on demand).
  const host = el.querySelector("[data-counties]");
  Promise.resolve(h.loadCounties()).then((data) => {
    if (host.isConnected) host.innerHTML = countiesTable(m, data);
  }, () => { if (host.isConnected) host.innerHTML = `<p class="muted cv-note">${esc(t("Municipality table not available."))}</p>`; });
}
