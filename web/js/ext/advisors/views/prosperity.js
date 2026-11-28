// Prosperity advisor: output per person against poverty, poverty and unmet needs, and formal work.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { money, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { t as tr } from "../../../i18n.js";

const METRO_MIN = 100000;

/** Population-weighted mean of a municipal column. */
function wmean(rows, k) {
  let a = 0, w = 0;
  for (const r of rows) if (fin(r.v[k]) && fin(r.v.population)) { a += r.v[k] * r.v.population; w += r.v.population; }
  return w ? a / w : null;
}

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;
  const natFormal = counties ? wmean(counties.rows, "formality") : null;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Output per person"), value: money(n.gdp_per_capita), sub: tr("value added ÷ residents") },
    { label: tr("Poverty (IPM)"), value: pct(n.ipm), sub: tr("Censo 2018, mean of municipalities") },
    { label: tr("Formal work"), value: pct(natFormal), sub: tr("contributory health regime") },
  ]));

  // --- output vs poverty ----------------------------------------------------------------------------------------
  const aBody = section(el, { title: tr("Output and poverty"), note: tr("Value added per person against the share of people in multidimensional poverty; colour = formal work. Places that produce a lot but stay poor (oil and mining towns) sit top right. Drag a rectangle to select places; hover the map to find one here.") });
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  let level = counties ? "counties" : "metros";
  segmented(aCtl, { label: tr("Places"), value: level, options: [...(counties ? [{ value: "counties", label: tr("Municipalities") }] : []), { value: "metros", label: tr("Cities") }], onChange: (v) => { level = v; drawScatter(); } });
  for (const [id, label] of [["income", tr("Output lens")], ["poverty", tr("Poverty lens")]]) {
    const b = lensButton(app, id, label);
    if (b) aCtl.appendChild(b);
  }
  const fDomain = [0.1, 0.8];
  const fColor = colorScale({ type: "seq", domain: fDomain, ramp: RAMPS.seq });
  const lv = () => data.levels[level];
  const scatter = createScatter(aBody, {
    height: 310, points: [],
    x: { label: tr("Value added per person"), fmt: money, log: true },
    y: { label: tr("Poverty (IPM)"), fmt: (v) => fmtShort("pct", v) },
    size: { label: tr("Population"), fmt: count3, max: 14, min: 1.4 },
    color: (c) => fColor(c), colorLabel: tr("Formal work"), colorFmt: (v) => pct(+v),
    refY: fin(n.ipm) ? [{ v: n.ipm, label: `Colombia ${pct(n.ipm)}` }] : [],
    onHover: (p) => { link.hover(p ? rowsHighlight(lv(), [p.row]) : null); table.setHot(p ? p.key : null, false); },
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      table.setSelected(set);
      selInfo.innerHTML = sel.length ? `${tr("<b>{n}</b> selected · {p} people", { n: int(sel.length), p: count3(sel.reduce((a, r) => a + (r.v.population || 0), 0)) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${tr("Clear")}</button>` : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: fDomain, fmt: (v) => pct(v, 0), label: tr("Formal work (contributory share)") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); table.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  aBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${tr("Table")}</h4>`);
  const table = createTable(aBody, {
    caption: tr("Output, poverty and formal work"), rank: true, maxHeight: 260, rows: [], search: tr("Search places"),
    columns: [
      { key: "name", label: tr("Place"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "income", label: tr("Per person"), value: (r) => r.v.income, text: (r) => money(r.v.income) },
      { key: "poverty", label: "IPM", value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 1, color: "rgba(232,119,74,.4)" } },
      { key: "formality", label: tr("Formal"), value: (r) => r.v.formality, html: (r) => fin(r.v.formality) ? `<span class="dot" style="background:${fColor(r.v.formality)}"></span>${pct(r.v.formality, 0)}` : "–" },
    ],
    sort: { key: "poverty", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(lv(), [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => lv().focus(r),
  });
  function drawScatter() {
    clearSel();
    const rows = lv().rows.filter((r) => fin(r.v.income) && r.v.income > 0 && fin(r.v.poverty));
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: r.v.income, y: r.v.poverty, s: r.v.population, c: r.v.formality, label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
    table.setRows(rows);
  }
  drawScatter();

  // --- poverty --------------------------------------------------------------------------------------------------
  let povHist = null;
  if (counties) {
    const pBody = section(el, { title: tr("Poverty and unmet needs"), note: tr("Municipalities by the share of people in multidimensional poverty (IPM, Censo 2018). Hover a bar to outline those municipalities; the table lists them all, with unmet basic needs (NBI).") });
    const pCtl = document.createElement("div");
    pCtl.className = "adv-row";
    pBody.appendChild(pCtl);
    for (const [id, label] of [["poverty", tr("Poverty lens")], ["nbi", tr("NBI lens")]]) {
      const b = lensButton(app, id, label);
      if (b) pCtl.appendChild(b);
    }
    const pHost = document.createElement("div");
    pBody.appendChild(pHost);
    povHist = histogram(pHost, {
      values: counties.rows.map((r) => ({ key: r.key, v: r.v.poverty, w: r.v.population })), bins: 30, domain: [0, 1], height: 120,
      fmt: (v) => fmtShort("pct", v), unitLabel: tr("municipalities"), label: tr("Histogram of municipal poverty rates"),
      colorOf: (_, q) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(q),
      markers: fin(n.ipm) ? [{ v: n.ipm, label: `Colombia ${pct(n.ipm)}` }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const povTable = createTable(pBody, {
      caption: tr("Municipal poverty"), rank: true, maxHeight: 240, rows: counties.rows.filter((r) => fin(r.v.poverty)), search: tr("Search municipalities"),
      columns: [
        { key: "name", label: tr("Municipality"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "population", label: tr("People"), value: (r) => r.v.population, text: (r) => count3(r.v.population) },
        { key: "poverty", label: "IPM", value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 1, color: "rgba(232,119,74,.4)" } },
        { key: "nbi", label: "NBI", value: (r) => r.v.nbi, text: (r) => pct(r.v.nbi) },
      ],
      sort: { key: "poverty", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    ctx.cleanup(() => povTable.destroy());
  }

  // --- formal work ----------------------------------------------------------------------------------------------
  const uBody = section(el, { title: tr("Formal work"), note: tr("Share of health-system affiliates in the contributory regime, paid by formal jobs and pensions (April 2022), against the subsidised regime. Cities of {n}+ people.", { n: count3(METRO_MIN) }) });
  const uHost = document.createElement("div");
  let uLevel = "metros";
  segmented(uBody, { label: tr("Areas"), value: uLevel, options: [{ value: "metros", label: tr("Cities") }, { value: "states", label: tr("Departments") }], onChange: (v) => { uLevel = v; drawU(); } });
  uBody.appendChild(uHost);
  function drawU() {
    uHost.innerHTML = "";
    const lvU = uLevel === "states" ? states : metros;
    const min = uLevel === "states" ? 0 : METRO_MIN;
    const high = topBy(lvU.rows, (r) => r.v.formality, { n: 8, min });
    const low = topBy(lvU.rows, (r) => r.v.formality, { n: 8, min, asc: true });
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: uLevel === "metros" ? x.r.sub : "", value: x.v, text: pct(x.v), tone: fin(natFormal) ? (x.v > natFormal * 1.03 ? "good" : x.v < natFormal * 0.97 ? "bad" : null) : null, row: x.r }));
    const o = { max: 1, onHover: (r) => link.hover(r ? rowsHighlight(lvU, [r.row]) : null), onClick: (r) => lvU.focus(r.row) };
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${tr("Most formal")}</h4>`);
    barList(uHost, { ...o, rows: mk(high) });
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${tr("Least formal")}</h4>`);
    barList(uHost, { ...o, rows: mk(low) });
  }
  drawU();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dane_value_added", "dane_poverty", "health_regime"], [
    tr("Value added per person measures what is produced in a place, not what its residents earn: oil, coal and mining municipalities score high even when their people are poor."),
    tr("Poverty (IPM and NBI) comes from the 2018 census, the latest municipal figures; city and department values are population-weighted means of their municipalities, so they differ from DANE's own regional figures."),
    tr("Formal work is a proxy: health affiliation by regime, not a labour survey. Pensioners and their families also count as contributory."),
  ]));

  return {
    onMapHover(h) {
      const l = lv();
      const r = h.cell >= 0 ? l.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      table.setHot(r ? r.key : null);
      if (povHist && counties) {
        const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
        povHist.setHot(c ? povHist.binOf(c.v.poverty)?.i ?? null : null);
      }
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
