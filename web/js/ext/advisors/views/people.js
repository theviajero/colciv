// People advisor: population, growth, density, and town versus countryside.
import { esc, fin, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { pct, int, signedPct, count3, fmtShort, fmtValue } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { growthLens } from "../core/lenses.js";
import { t as tr } from "../../../i18n.js";

const METRO_MIN = 200000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;
  const yrs = n.growth_years || [];

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Residents"), value: count3(n.population), sub: data.vintage },
    { label: tr("Growth {y}", { y: yrs.join("–") }), value: signedPct(n.growth, 2), sub: tr("DANE projections") },
    { label: tr("Cities"), value: int(metros.rows.length), sub: counties ? tr("{n} municipalities", { n: int(counties.rows.length) }) : "" },
  ]));

  // --- the map: growth by default, so the map tells the same story as the first chart ---------------------------
  let gLevel = "metros";
  const mapRow = document.createElement("div");
  mapRow.className = "adv-sec adv-mapsec";
  el.appendChild(mapRow);
  const lensOpt = (value, label, id) => ({ value, label, lens: () => id });
  const picker = mapPicker(ctx, mapRow, {
    value: "growth",
    options: [
      { value: "growth", label: tr("Growth"), lens: () => growthLens(data, gLevel) },
      ...(counties ? [lensOpt("density", tr("Density"), "density"), lensOpt("urban", tr("Urban"), "urban"), lensOpt("mgrowth", tr("Growth by municipality"), "growth")] : []),
      { value: "terrain", label: tr("Terrain"), lens: () => null },
    ],
  });

  // --- growth ---------------------------------------------------------------------------------------------------
  const gBody = section(el, { title: tr("Who is growing, who is shrinking"), note: tr("Population change {y} from DANE's projections (2018 census base), on today's borders. Cities of {n}+ people.", { y: yrs.join("–"), n: count3(METRO_MIN) }) });
  const gHost = document.createElement("div");
  segmented(gBody, { label: tr("Areas"), value: gLevel, options: [{ value: "metros", label: tr("Cities") }, { value: "states", label: tr("Departments") }], onChange: (v) => { gLevel = v; drawGrowth(); if (picker.value === "growth") picker.refresh(); } });
  gBody.appendChild(gHost);
  function drawGrowth() {
    gHost.innerHTML = "";
    const lv = gLevel === "metros" ? metros : states;
    const min = gLevel === "metros" ? METRO_MIN : 0;
    const fast = topBy(lv.rows, (r) => r.v.growth, { n: 8, min });
    const slow = topBy(lv.rows, (r) => r.v.growth, { n: 8, min, asc: true });
    const max = Math.max(...[...fast, ...slow].map((x) => Math.abs(x.v)));
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: gLevel === "metros" ? x.r.sub : "", value: x.v, text: signedPct(x.v), tone: x.v >= 0 ? "good" : "bad", row: x.r }));
    const opts = {
      diverging: true, max,
      onHover: (r) => link.hover(r ? rowsHighlight(lv, [r.row]) : null),
      onClick: (r) => lv.focus(r.row),
    };
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${tr("Fastest growing")}</h4>`);
    barList(gHost, { ...opts, rows: mk(fast), ariaLabel: tr("Fastest growing") });
    gHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${slow.every((x) => x.v < 0) ? tr("Shrinking") : tr("Slowest growing")}</h4>`);
    barList(gHost, { ...opts, rows: mk(slow), ariaLabel: tr("Slowest growing") });
  }
  drawGrowth();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dane_population"], []));
    return {};
  }

  // --- density --------------------------------------------------------------------------------------------------
  const dBody = section(el, { title: tr("How crowded"), note: tr("Municipalities by residents per km² (log scale). Switch to <i>people</i> to weight each municipality by its population: most Colombians live in the dense tail. Hover a bar to see those municipalities; click to keep them outlined.") });
  const dCtl = document.createElement("div");
  dCtl.className = "adv-row";
  dBody.appendChild(dCtl);
  let weighted = false, pinnedBin = null;
  segmented(dCtl, { label: tr("Count"), value: "counties", options: [{ value: "counties", label: tr("Municipalities") }, { value: "people", label: tr("People") }], onChange: (v) => { weighted = v === "people"; drawHist(); } });
  const dLens = document.createElement("button");
  dLens.type = "button";
  dLens.className = "adv-mini";
  dLens.textContent = tr("Colour the map by density");
  dLens.addEventListener("click", () => picker.set("density"));
  dCtl.appendChild(dLens);
  const histHost = document.createElement("div");
  dBody.appendChild(histHost);
  const binInfo = document.createElement("div");
  binInfo.className = "adv-brushinfo";
  dBody.appendChild(binInfo);
  let hist = null;
  const usDensity = counties.rows.reduce((a, r) => a + (r.v.population || 0), 0) / counties.rows.reduce((a, r) => a + (r.v.land_km2 || 0), 0);
  const cByKey = counties.byKey;
  const densRamp = RAMPS.heat;
  function drawHist() {
    histHost.innerHTML = "";
    const vals = counties.rows.map((r) => ({ key: r.key, v: r.v.density, w: r.v.population }));
    const dom = [0.1, 30000];
    hist = histogram(histHost, {
      values: vals, log: true, bins: 30, domain: dom, weighted, height: 130,
      fmt: (v) => fmtShort("float", v), unitLabel: tr("municipalities"), weightFmt: (w) => tr("{n} people", { n: count3(w) }),
      label: tr("Histogram of municipal population density"),
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: densRamp })(t),
      markers: [{ v: usDensity, label: tr("Colombia average") }],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => cByKey.get(k)), { dim: true }) : null),
      onClick: (bin) => {
        pinnedBin = pinnedBin === bin.i ? null : bin.i;
        const rows = pinnedBin != null ? bin.keys.map((k) => cByKey.get(k)) : [];
        link.base(rows.length ? rowsHighlight(counties, rows, { dim: true }) : null, { frame: rows.length > 1 });
        binInfo.innerHTML = rows.length ? `${tr("<b>{n}</b> municipalities of {a}–{b} people/km² · {p} people", { n: int(rows.length), a: fmtShort("float", bin.x0), b: fmtShort("float", bin.x1), p: count3(rows.reduce((a, r) => a + (r.v.population || 0), 0)) })} ${frameBtn()}<button type="button" class="adv-mini" data-clear>${tr("Clear")}</button>` : "";
      },
    });
  }
  binInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { pinnedBin = null; link.base(null); binInfo.innerHTML = ""; } });
  drawHist();

  // --- age and foreign-born -------------------------------------------------------------------------------------
  const aBody = section(el, { title: tr("Town and countryside"), note: tr("Each dot is a municipality: the share living in the urban seat across, population growth up, size = population, colour = density. Drag a rectangle to select municipalities; they light up on the map. Hover the map to find one here.") });
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  aCtl.innerHTML = `<span class="adv-note">${tr("Colour the map by")}</span><button type="button" class="adv-mini" data-map="urban">${tr("urban share")}</button><button type="button" class="adv-mini" data-map="mgrowth">${tr("growth")}</button>`;
  aCtl.addEventListener("click", (e) => { const v = e.target.closest("[data-map]")?.dataset.map; if (v) picker.set(v); });
  const dDom = robustDomain(counties.rows.map((r) => r.v.density), 0.02, true) || [1, 2000];
  const dColor = colorScale({ type: "seq", domain: dDom, log: true, ramp: RAMPS.heat });
  const big = topBy(counties.rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key);
  const scatter = createScatter(aBody, {
    height: 310,
    points: counties.rows.filter((r) => fin(r.v.urban) && fin(r.v.growth)).map((r) => ({ key: r.key, x: r.v.urban, y: r.v.growth, s: r.v.population, c: r.v.density, label: r.name, sub: r.sub, row: r })),
    x: { label: tr("Lives in the urban seat"), fmt: (v) => fmtShort("pct", v) },
    y: { label: tr("Population growth"), fmt: (v) => fmtShort("signed", v) },
    size: { label: tr("Population"), fmt: count3, max: 14, min: 1.4 },
    color: (c) => dColor(c), colorLabel: tr("Density"), colorFmt: (v) => `${fmtValue("float", v)} /km²`,
    labels: big,
    refY: [{ v: n.growth ?? 0, label: `Colombia ${signedPct(n.growth)}` }],
    onHover: (p) => link.hover(p ? rowsHighlight(counties, [p.row]) : null),
    onClick: (p) => counties.focus(p.row),
    onBrush: (set) => {
      const sel = set ? counties.rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(counties, sel, { dim: true }) : null, { frame: sel.length > 1 });
      selInfo.innerHTML = sel.length ? selSummary(sel) : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: dDom, log: true, fmt: (v) => fmtShort("float", v), label: tr("People per km²") }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  function selSummary(sel) {
    const pop = sel.reduce((a, r) => a + (r.v.population || 0), 0);
    const top = [...sel].sort((a, b) => (b.v.population || 0) - (a.v.population || 0)).slice(0, 5);
    return `${tr("<b>{n}</b> municipalities · {p} people ({s} of Colombia)", { n: int(sel.length), p: count3(pop), s: pct(pop / n.population) })}<br><span class="sub">${tr("Largest:")} ${top.map((r) => `${esc(r.name)}, ${esc(r.sub)}`).join(" · ")}</span> ${frameBtn()}<button type="button" class="adv-mini" data-clear>${tr("Clear")}</button>`;
  }
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; } });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dane_population", "boundaries"], [
    tr("The growth map colours cities by their own change; grey hexes are outside them. Switch the chart to Departments to colour every hex by its department."),
    tr("DANE's figures after 2018 are projections from the 2018 census, not new counts; migration from Venezuela since 2018 makes them less certain."),
    tr("Municipal areas are estimated from the hex samples, so the density of very small municipalities is approximate."),
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      hist?.setHot(r ? hist.binOf(r.v.density)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected || pinnedBin != null) {
        scatter.setSelected(null); pinnedBin = null; link.base(null); selInfo.innerHTML = ""; binInfo.innerHTML = "";
        return true;
      }
      return false;
    },
  };
}


