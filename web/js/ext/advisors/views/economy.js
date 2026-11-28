// Economy advisor: value added by the three large activity groups, city economies on the map, leaders,
// specialisation by activity and growth vs output.
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, signedPct, count3, fmtShort } from "../core/fmt.js";
import { barList, rampLegend, sizeLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, selectBox, sourcesHtml, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { icon } from "../../../ui/icon.js";
import { t as tr } from "../../../i18n.js";

export const METRO_MIN = 200000;
const SECTORS = () => [
  { key: "primary", label: tr("Primary activities"), full: tr("Agriculture, livestock, forestry, fishing, mining and oil"), icon: "🌾", color: "#7fbf3f" },
  { key: "secondary", label: tr("Secondary activities"), full: tr("Manufacturing, construction, electricity, gas and water"), icon: "⚙️", color: "#d9823b" },
  { key: "tertiary", label: tr("Tertiary activities"), full: tr("Commerce, transport, finance, public administration and other services"), icon: "🏪", color: "#b07ce0" },
];

export function mount(ctx) {
  const { app, data, el, link, params } = ctx;
  const nation = app.data.nation;
  const n = nation.nation || {};
  const metros = data.levels.metros;
  const rows = metros.rows;
  const sectors = SECTORS();
  const secOf = (o, k) => o.gdp_by_sector?.[k] ?? null;

  // --- headline -------------------------------------------------------------------------------------------------
  const topSec = [...sectors].sort((a, b) => (secOf(n, b.key) || 0) - (secOf(n, a.key) || 0))[0];
  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Value added {y}", { y: n.gdp_year || "" }), value: money(n.gdp), sub: tr("current pesos") },
    { label: tr("Per person"), value: money(ratio(n.gdp, n.population)), sub: tr("value added ÷ residents") },
    { label: tr("Largest activity"), value: topSec ? topSec.label : "–", sub: topSec ? tr("{p} of value added", { p: pct(secOf(n, topSec.key) / n.gdp) }) : "" },
  ]));

  // --- value added by activity ----------------------------------------------------------------------------------
  const states = app.data.states || [];
  const indBody = section(el, { title: tr("Value added by activity"), kicker: "Colombia", note: tr("DANE splits each municipality's value added into three large groups. Hover one to light up the departments where it is the biggest share of the economy; click it to rank the cities that specialise in it.") });
  const indRows = sectors.map((sc) => ({ key: sc.key, label: sc.label, full: sc.full, value: secOf(n, sc.key), text: money(secOf(n, sc.key)), sub: pct(secOf(n, sc.key) / n.gdp), icon: sc.icon }));
  const indBars = barList(indBody, {
    rows: indRows, ariaLabel: tr("Value added by activity"),
    onHover: (r) => {
      if (!r) return link.hover(null);
      const top = states.map((s, i) => ({ i, v: ratio(secOf(s, r.key), s.gdp) })).filter((x) => fin(x.v)).sort((a, b) => b.v - a.v).slice(0, 8);
      link.hover({ states: new Set(top.map((x) => x.i)), dimOthers: true });
    },
    onClick: (r) => { setSector(r.key); specBody.scrollIntoView({ behavior: "smooth", block: "start" }); },
  });

  // --- map: city value added circles ------------------------------------------------------------------------------
  const mapBody = section(el, { title: tr("City economies on the map"), note: tr("Each circle is a city: its area is the city's value added, its colour value added per person. Hover a circle for numbers; click to open the city.") });
  const ppDomain = robustDomain(rows.filter((r) => r.v.population >= 100000).map((r) => r.v.income), 0.03, true) || [1e7, 6e7];
  const ppColor = colorScale({ type: "seq", domain: ppDomain, ramp: RAMPS.gold });
  const gMax = Math.max(...rows.map((r) => r.v.gdp || 0));
  const bubbles = ctx.bubbles("gdp", {
    rMax: 30, minR: 1.5, alpha: 0.6,
    tip: (b) => `<b>${esc(b.row.name)}</b> <span class="sub">${esc(b.row.sub)}</span><br>${tr("Value added")} <b>${money(b.row.v.gdp)}</b> · ${tr("per person")} <b>${money(b.row.v.income)}</b><br>${tr("{n} people", { n: count3(b.row.v.population) })}`,
    onHover: (b) => { table.setHot(b ? b.key : null); scatter.setHot(b ? b.key : null); link.hover(b ? rowsHighlight(metros, [b.row]) : null); },
    onClick: (b) => app.selectCity(b.row.ref),
  });
  const bubbleItems = rows.filter((r) => fin(r.v.gdp) && r.ref.cell != null).map((r) => ({ key: r.key, x: app.w.grid.cx(r.ref.cell), y: app.w.grid.cy(r.ref.cell), value: r.v.gdp, color: ppColor(r.v.income), row: r }));
  bubbles.set(bubbleItems, { vMax: gMax });
  const showBubbles = document.createElement("label");
  showBubbles.className = "adv-check";
  showBubbles.innerHTML = `<input type="checkbox" checked> ${tr("Show value-added circles")}`;
  showBubbles.querySelector("input").addEventListener("change", (e) => bubbles.set(e.target.checked ? bubbleItems : [], { vMax: gMax }));
  mapBody.appendChild(showBubbles);
  mapBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.gold, domain: ppDomain, fmt: money, label: tr("Value added per person") })
    + sizeLegend([1e13, 1e14].filter((v) => v <= gMax), (v) => 30 * Math.sqrt(v / gMax), money, tr("Circle area = value added (at the home zoom)")));

  // --- leaders --------------------------------------------------------------------------------------------------
  const lBody = section(el, { title: tr("Leading cities"), note: tr("Value added per person ranks only cities of {n}+ people (small places with one oil field or mine swing wildly).", { n: count3(METRO_MIN) }) });
  const big = rows.filter((r) => (r.v.population || 0) >= METRO_MIN);
  segmented(lBody, {
    label: tr("Rank by"), value: "gdp",
    options: [{ value: "gdp", label: tr("Largest economy") }, { value: "income", label: tr("Per person") }, { value: "growth", label: tr("Fastest growing") }],
    onChange: (v) => { table.setRows(v === "gdp" ? rows : big); table.setColumns(cols, { key: v, dir: "desc" }); },
  });
  const cols = [
    { key: "name", label: tr("City"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
    { key: "gdp", label: tr("Value added"), value: (r) => r.v.gdp, text: (r) => money(r.v.gdp), bar: { max: gMax, color: "rgba(224,181,76,.35)" } },
    { key: "income", label: tr("Per person"), value: (r) => r.v.income, text: (r) => money(r.v.income) },
    { key: "growth", label: tr("Growth"), value: (r) => r.v.growth, text: (r) => signedPct(r.v.growth) },
  ];
  const table = createTable(lBody, {
    caption: tr("Cities by value added"), columns: cols, rows, sort: { key: "gdp", dir: "desc" }, rank: true, maxHeight: 280,
    search: tr("Search cities"),
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); bubbles.setHot(r ? r.key : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => app.selectCity(r.ref),
  });

  // --- specialisation -------------------------------------------------------------------------------------------
  const specBody = section(el, { title: tr("Who specialises in what"), note: tr("Location quotient: the activity's share of a city's value added ÷ its share nationally. ×2 means twice as concentrated as the country. Cities of {n}+ people; the 15 most specialised are outlined on the map.", { n: count3(METRO_MIN) }) });
  let sector = sectors.some((sc) => sc.key === params.sector) ? params.sector : "secondary";
  const secSel = selectBox(specBody, {
    label: tr("Activity"), value: sector,
    options: sectors.map((sc) => ({ value: sc.key, label: sc.label })),
    onChange: (v) => setSector(v),
  });
  const specInfo = document.createElement("p");
  specInfo.className = "adv-note";
  specBody.appendChild(specInfo);
  const share = (r, k = sector) => ratio(secOf(r.ref, k), r.v.gdp);
  const lq = (r, k = sector) => { const nat = ratio(secOf(n, k), n.gdp); return nat ? ratio(share(r, k), nat) : null; };
  const specCols = (maxLq = 3) => [
    { key: "name", label: tr("City"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
    { key: "share", label: tr("Share"), value: (r) => share(r), text: (r) => pct(share(r)) },
    { key: "lq", label: "LQ", value: (r) => lq(r), text: (r) => (fin(lq(r)) ? `×${lq(r).toFixed(2)}` : "–"), bar: { max: maxLq, color: "rgba(74,134,214,.45)" } },
    { key: "va", label: tr("Value added"), value: (r) => secOf(r.ref, sector), text: (r) => money(secOf(r.ref, sector)) },
  ];
  const specTable = createTable(specBody, {
    caption: tr("Most specialised cities"), rank: true, maxHeight: 260, rows: [], columns: specCols(),
    sort: { key: "lq", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(metros, [r]) : null); scatter.setHot(r ? r.key : null); bubbles.setHot(r ? r.key : null); },
    onClick: (r) => app.selectCity(r.ref),
  });

  // --- scatter --------------------------------------------------------------------------------------------------
  const scBody = section(el, { title: tr("Growth vs output"), note: tr("Each dot is a city: value added per person across, population growth up, size = population. Drag a rectangle to select cities and outline them on the map.") });
  const scCtl = document.createElement("div");
  scCtl.className = "adv-row";
  scBody.appendChild(scCtl);
  let colorBy = "lq", allMetros = false;
  selectBox(scCtl, {
    label: tr("Colour"), value: colorBy,
    options: [{ value: "lq", label: tr("Specialisation (chosen activity)") }, { value: "poverty", label: tr("Poverty (IPM)") }, { value: "internet", label: tr("Internet") }, { value: "none", label: tr("None") }],
    onChange: (v) => { colorBy = v; drawScatter(); },
  });
  segmented(scCtl, { label: tr("Cities"), value: "big", options: [{ value: "big", label: `${count3(METRO_MIN)}+` }, { value: "all", label: tr("All") }], onChange: (v) => { allMetros = v === "all"; drawScatter(); } });
  const legendEl = document.createElement("div");
  const scatter = createScatter(scBody, {
    points: [], height: 300,
    x: { label: tr("Value added per person"), fmt: (v) => money(v), log: true },
    y: { label: tr("Population growth"), fmt: (v) => fmtShort("signed", v) },
    size: { label: tr("Population"), fmt: count3, max: 15, min: 2 },
    refY: [{ v: n.growth ?? 0, label: `Colombia ${signedPct(n.growth)}` }],
    onHover: (p) => { link.hover(p ? rowsHighlight(metros, [p.row]) : null); bubbles.setHot(p ? p.key : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => app.selectCity(p.row.ref),
    onBrush: (set) => {
      const sel = set ? rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(metros, sel, { dim: true }) : specHighlight(), { frame: sel.length > 1 });
      bubbles.setSelected(set);
      brushInfo.innerHTML = sel.length ? brushSummary(sel) : "";
    },
  });
  scBody.appendChild(legendEl);
  const brushInfo = document.createElement("div");
  brushInfo.className = "adv-brushinfo";
  scBody.appendChild(brushInfo);
  function brushSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const gdp = sel.reduce((a, r) => a + (r.v.gdp || 0), 0);
    return `${tr("<b>{n}</b> cities selected · {p} people · {g} value added ({s} of Colombia)", { n: sel.length, p: count3(pop), g: money(gdp), s: pct(gdp / n.gdp) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${tr("Clear")}</button>`;
  }
  brushInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; } });

  function drawScatter() {
    const list = rows.filter((r) => allMetros || (r.v.population || 0) >= METRO_MIN);
    const cv = (r) => (colorBy === "lq" ? lq(r) : colorBy === "none" ? null : r.v[colorBy]);
    let color = null, legend = "";
    if (colorBy !== "none") {
      const dom = robustDomain(list.map(cv), 0.03, colorBy === "lq") || [0, 1];
      const spec = colorBy === "lq" ? { type: "seq", domain: [Math.max(0.2, dom[0]), Math.max(1.5, dom[1])], log: true, ramp: RAMPS.seq } : { type: "seq", domain: dom, ramp: colorBy === "poverty" ? RAMPS.heat : RAMPS.seq };
      const cs = colorScale(spec);
      color = (c) => cs(c);
      const f = colorBy === "lq" ? (v) => `×${v.toFixed(1)}` : (v) => pct(v);
      const secLabel = sectors.find((sc) => sc.key === sector)?.label || "";
      legend = rampLegend({ ramp: spec.ramp, domain: spec.domain, fmt: f, log: spec.log, label: colorBy === "lq" ? tr("Specialisation in {what}", { what: secLabel.toLowerCase() }) : colorBy === "poverty" ? tr("Poverty (IPM)") : tr("Internet") });
    }
    const labels = [...list].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 8).map((r) => r.key);
    scatter.update({
      points: list.filter((r) => fin(r.v.income) && fin(r.v.growth)).map((r) => ({ key: r.key, x: r.v.income, y: r.v.growth, s: r.v.population, c: cv(r), label: r.name, sub: r.sub, row: r })),
      color, labels, colorLabel: colorBy === "none" ? null : colorBy === "lq" ? "LQ" : colorBy === "poverty" ? tr("Poverty (IPM)") : tr("Internet"),
      colorFmt: colorBy === "lq" ? (v) => `×${(+v).toFixed(2)}` : pct,
    });
    legendEl.innerHTML = legend;
  }

  let specTop = [];
  const specHighlight = () => (specTop.length ? rowsHighlight(metros, specTop, { ringMax: 15 }) : null);
  function setSector(k) {
    sector = k;
    secSel.set(k);
    const list = big.filter((r) => fin(lq(r))).sort((a, b) => lq(b) - lq(a));
    specTop = list.slice(0, 15);
    const maxLq = Math.max(1, ...list.slice(0, 40).map((r) => lq(r)));
    specTable.setColumns(specCols(maxLq), { key: "lq", dir: "desc" });
    specTable.setRows(list);
    const sc = sectors.find((x) => x.key === k);
    specInfo.innerHTML = tr("Colombia: <b>{p}</b> of value added comes from {what} ({full}).", { p: pct(ratio(secOf(n, k), n.gdp)), what: esc(sc.label.toLowerCase()), full: esc(sc.full.toLowerCase()) });
    if (!scatter.selected) link.base(specHighlight());
    indBars.setSelected(k);
    drawScatter();
  }
  setSector(sector);

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dane_value_added", "dane_population", "dane_poverty", "internet"], [
    tr("Value added is counted where the work is done: an oil field or a refinery adds to its municipality's figure, not to where its workers or owners live."),
    tr("Value added is {g} while population is {p}: per-person figures divide numbers a year apart.", { g: esc(nation.gdp_vintage || "DANE"), p: esc(nation.vintage || "DANE") }),
    tr("DANE publishes municipal value added only in three large groups; the finer split by industry exists only for departments."),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? metros.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      specTable.setHot(r ? r.key : null);
    },
    onEscape() {
      if (scatter.selected) { scatter.setSelected(null); link.base(specHighlight()); bubbles.setSelected(null); brushInfo.innerHTML = ""; return true; }
      return false;
    },
  };
}
