// Knowledge advisor: higher-education students (the Science yield), Saber 11 scores and internet access.
import { esc, fin, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { pct, int, count3, fmtShort, fmtValue } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { scienceLens } from "../core/lenses.js";
import { t as tr } from "../../../i18n.js";

const METRO_MIN = 100000;
const per100 = (v) => (fin(v) ? fmtValue("float", v * 100) : "–");

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const nation = app.data.nation;
  const { metros, counties } = data.levels;
  const sci = nation.yields?.find((y) => y.key === "science");
  const natStudents = n.yields?.science;
  const wavg = (k) => {
    if (!counties) return null;
    let a = 0, w = 0;
    for (const r of counties.rows) if (fin(r.v[k]) && fin(r.v.population)) { a += r.v[k] * r.v.population; w += r.v.population; }
    return w ? a / w : null;
  };

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Students"), value: count3(natStudents), sub: tr("{n} per 1,000 residents", { n: fmtValue("float", (1000 * natStudents) / n.population) }), color: sci?.color },
    { label: tr("Saber 11"), value: fmtValue("float", wavg("saber11")), sub: tr("average global score, 0–500") },
    { label: tr("Internet"), value: per100(n.internet), sub: tr("fixed accesses per 100 people") },
  ]));

  // --- the map ----------------------------------------------------------------------------------------------------
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: counties ? "saber11" : "science",
    options: [
      ...(counties ? [{ value: "saber11", label: "Saber 11", lens: () => "saber11" }] : []),
      { value: "science", label: tr("Students by city"), lens: () => scienceLens(data) },
      ...(counties ? [{ value: "internet", label: tr("Internet"), lens: () => "internet" }, { value: "students", label: tr("Students"), lens: () => "students" }] : []),
      { value: "terrain", label: tr("Terrain"), lens: () => null },
    ],
  });

  // --- students (the Science yield) -----------------------------------------------------------------------------
  const sBody = section(el, { title: tr("University cities"), note: `${esc(sci?.description || "")} ${tr("Cities of {n}+ people for the per-resident ranking.", { n: count3(METRO_MIN) })}` });
  const sHost = document.createElement("div");
  let mode = "share";
  segmented(sBody, { label: tr("Rank by"), value: mode, options: [{ value: "share", label: tr("Per 1,000 residents") }, { value: "abs", label: tr("Most students") }], onChange: (v) => { mode = v; drawSci(); } });
  const sMap = document.createElement("button");
  sMap.type = "button";
  sMap.className = "adv-mini";
  sMap.textContent = tr("Colour the map by students");
  sMap.addEventListener("click", () => picker.set("science"));
  sBody.querySelector(".adv-seg")?.after(sMap);
  sBody.appendChild(sHost);
  const natRate = ratio(natStudents, n.population);
  function drawSci() {
    sHost.innerHTML = "";
    const list = mode === "abs" ? topBy(metros.rows, (r) => r.v.students_n, { n: 12 }) : topBy(metros.rows, (r) => r.v.students, { n: 12, min: METRO_MIN });
    barList(sHost, {
      rank: true, ariaLabel: tr("University cities"),
      rows: list.map((x) => ({
        key: x.r.key, label: x.r.name,
        sub: mode === "abs" ? tr("{n} per 1,000", { n: fmtValue("float", x.r.v.students) }) : `×${fmtValue("float", x.r.v.students / 1000 / natRate)} Colombia`,
        value: x.v, text: mode === "abs" ? count3(x.v) : fmtValue("float", x.v), color: sci?.color, row: x.r,
      })),
      onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
      onClick: (r) => metros.focus(r.row),
    });
  }
  drawSci();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["snies"], []));
    return {};
  }

  // --- Saber 11 vs internet --------------------------------------------------------------------------------------
  const dBody = section(el, { title: tr("Schools and connection"), note: tr("Average Saber 11 score of the place's schools against fixed internet accesses per 100 residents; colour = poverty (IPM). Drag to select; hover the map to find a place.") });
  const dCtl = document.createElement("div");
  dCtl.className = "adv-row";
  dBody.appendChild(dCtl);
  let level = "counties";
  segmented(dCtl, { label: tr("Places"), value: level, options: [{ value: "counties", label: tr("Municipalities") }, { value: "metros", label: tr("Cities") }], onChange: (v) => { level = v; drawDeg(); } });
  const lv = () => data.levels[level];
  const pDom = [0.05, 0.8];
  const pColor = colorScale({ type: "seq", domain: pDom, ramp: RAMPS.heat });
  const scatter = createScatter(dBody, {
    height: 300, points: [],
    x: { label: tr("Internet accesses per 100 people"), fmt: (v) => fmtShort("float", v * 100) },
    y: { label: tr("Saber 11 average"), fmt: (v) => String(Math.round(v)) },
    size: { label: tr("Population"), fmt: count3, max: 14, min: 1.4 },
    color: (c) => pColor(c), colorLabel: tr("Poverty (IPM)"), colorFmt: (v) => pct(+v),
    onHover: (p) => link.hover(p ? rowsHighlight(lv(), [p.row]) : null),
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      selInfo.innerHTML = sel.length ? `${tr("<b>{n}</b> selected · {p} people", { n: int(sel.length), p: count3(sel.reduce((a, r) => a + (r.v.population || 0), 0)) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${tr("Clear")}</button>` : "";
    },
  });
  dBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: pDom, fmt: (v) => fmtShort("pct", v), label: tr("Poverty (IPM)") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  dBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  function drawDeg() {
    clearSel();
    const rows = lv().rows.filter((r) => fin(r.v.internet) && fin(r.v.saber11));
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: r.v.internet, y: r.v.saber11, s: r.v.population, c: r.v.poverty, label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
  }
  drawDeg();

  // --- internet ---------------------------------------------------------------------------------------------------
  const bBody = section(el, { title: tr("Who is offline"), note: tr("Municipalities by fixed internet accesses per 100 residents (MinTIC). One access serves a home, so about 30 per 100 means nearly every household is connected. Hover a bar to outline those municipalities.") });
  const bHost = document.createElement("div");
  bBody.appendChild(bHost);
  const bbDom = robustDomain(counties.rows.map((r) => r.v.internet), 0.01) || [0, 0.4];
  const bbHist = histogram(bHost, {
    values: counties.rows.map((r) => ({ key: r.key, v: r.v.internet })), bins: 30, domain: [0, Math.max(0.35, bbDom[1])], height: 120,
    fmt: (v) => fmtShort("float", v * 100), unitLabel: tr("municipalities"), label: tr("Histogram of municipal internet access"),
    colorOf: (_, q) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.seq })(q),
    onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
  });
  createTable(bBody, {
    caption: tr("Municipal internet access"), rank: true, maxHeight: 240, search: tr("Search municipalities"),
    rows: counties.rows.filter((r) => fin(r.v.internet)),
    columns: [
      { key: "name", label: tr("Municipality"), align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "population", label: tr("People"), value: (r) => r.v.population, text: (r) => count3(r.v.population) },
      { key: "internet", label: tr("Per 100"), value: (r) => r.v.internet, text: (r) => per100(r.v.internet), bar: { max: 0.4, color: "rgba(74,134,214,.4)" } },
      { key: "saber11", label: "Saber 11", value: (r) => r.v.saber11, text: (r) => fmtValue("float", r.v.saber11) },
    ],
    sort: { key: "internet", dir: "asc" },
    onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
    onClick: (r) => counties.focus(r),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["snies", "saber11", "internet"], [
    tr("Students are counted where the programme is taught (SNIES 2021), so university towns score high and their students' home towns low; distance and online programmes count at the institution."),
    tr("Saber 11 scores are averages of the students who sat the exam in 2020 (second semester), by the municipality of their school; the pandemic year may lower them."),
    tr("Internet counts fixed subscriptions reported by providers; mobile data, which many Colombians use instead, is not included."),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? lv().rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      bbHist.setHot(c ? bbHist.binOf(c.v.internet)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
