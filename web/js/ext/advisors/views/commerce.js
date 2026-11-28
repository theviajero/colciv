// Commerce advisor ("Master of Trade"): the busiest ports and airports, and the road and rail network
// (infrastructure.json). Colombia has no open freight origin-destination model like the US FAF, so there are no
// trade routes here.
import { esc, fin, el as mk } from "../core/util.js";
import { int, count3 } from "../core/fmt.js";
import { barList, stackedBars, swatchLegend, sizeLegend } from "../core/charts.js";
import { section, tiles, segmented, sourcesHtml } from "../core/view.js";
import { focusPoint } from "../core/frame.js";
import { t as tr } from "../../../i18n.js";

const PORT_COLOR = "#4f9ad6", AIR_COLOR = "#e6cf86";

export async function mount(ctx) {
  const { app, el, link, data } = ctx;
  const infra = await app.loadData("infrastructure");
  if (!infra) {
    el.innerHTML = `<p class="adv-empty pad">${tr("No port or airport data.")}</p>`;
    return {};
  }
  const v = infra.vintage || {};
  const ports = (infra.ports || []).map((p) => ({ ...p, key: `p${p.id}`, other: Math.max(0, (p.tons || 0) - (p.domestic || 0) - (p.imports || 0) - (p.exports || 0)) }));
  const airports = (infra.airports || []).map((a) => ({ ...a, key: `a${a.id}` }));
  const totTons = ports.reduce((a, p) => a + (p.tons || 0), 0);
  const totPax = airports.reduce((a, x) => a + (x.enplanements || 0), 0);

  // --- headline -------------------------------------------------------------------------------------------------
  const topPort = ports[0], topAir = airports[0];
  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Port traffic"), value: tr("{n} t", { n: count3(totTons) }), sub: tr("{n} port zones, {y}", { n: int(ports.length), y: topPort?.year || "" }) },
    { label: tr("Busiest port"), value: topPort ? tr("{n} t", { n: count3(topPort.tons) }) : "–", sub: topPort ? topPort.name : "" },
    { label: tr("Air passengers"), value: count3(totPax), sub: topAir ? tr("boardings {y}; {id} leads", { y: topAir.year, id: topAir.id }) : "" },
  ]));

  // --- ports ------------------------------------------------------------------------------------------------------
  let portBars = null, airBars = null, portBubbles = null, airBubbles = null;
  const pBody = section(el, { title: tr("Ports"), kicker: esc(v.ports || ""), note: `${esc(infra.rules?.ports || "")} ${tr("Bars split each port zone's tonnes into exports, imports, domestic (coastal and river) and transshipment.")}` });
  const PK = [
    { key: "exports", label: tr("Exports"), color: "#d9a457" }, { key: "imports", label: tr("Imports"), color: "#4f9ad6" },
    { key: "domestic", label: tr("Domestic"), color: "#8fcbb8" }, { key: "other", label: tr("Transshipment"), color: "#9a9aa8" },
  ];
  const portHover = (p) => {
    link.hover(p ? { cells: new Set(p.cell != null ? [p.cell] : []), label: p.name } : null);
    portBubbles?.setHot(p ? p.key : null);
  };
  portBars = stackedBars(pBody, {
    rows: ports.map((p) => ({ key: p.key, label: p.name, sub: p.state, parts: { exports: p.exports, imports: p.imports, domestic: p.domestic, other: p.other }, total: p.tons, text: tr("{n} t", { n: count3(p.tons) }) })),
    keys: PK, fmt: (x) => tr("{n} t", { n: count3(x) }), ariaLabel: tr("Busiest ports by tonnage"),
    onHover: (x) => portHover(x ? ports.find((p) => p.key === x.row.key) : null),
    onClick: (x) => flyTo(ports.find((p) => p.key === x.row.key)),
  });
  pBody.insertAdjacentHTML("beforeend", swatchLegend(PK) + `<p class="adv-note">${tr("Coal and oil leave from their own terminals (Ciénaga, Puerto Bolívar, Coveñas), so the biggest export ports are not the container ports.")}</p>`);

  // --- airports ---------------------------------------------------------------------------------------------------
  const aBody = section(el, { title: tr("Airports"), kicker: esc(v.airports || ""), note: esc(infra.rules?.airports || "") });
  const aHost = mk("div");
  aBody.appendChild(aHost);
  const airHover = (a) => {
    link.hover(a ? { cells: new Set(a.cell != null ? [a.cell] : []), label: `${a.id} · ${a.name}` } : null);
    airBubbles?.setHot(a ? a.key : null);
  };
  airBars = barList(aHost, {
    rank: true, ariaLabel: tr("Busiest airports by boardings"),
    rows: airports.slice(0, 15).map((a) => ({
      key: a.key, label: `${a.id} ${a.city || a.name}`, full: a.name, value: a.enplanements,
      text: count3(a.enplanements), sub: infra.hubs?.[a.hub] || "", color: AIR_COLOR,
    })),
    onHover: (r) => airHover(r ? airports.find((a) => a.key === r.key) : null),
    onClick: (r) => flyTo(airports.find((a) => a.key === r.key)),
  });
  aHost.insertAdjacentHTML("beforeend", `<p class="adv-note">${tr("Passengers boarding commercial flights in the year, domestic and international (Aerocivil origin–destination data).")}</p>`);

  // --- on the map -------------------------------------------------------------------------------------------------
  const mBody = section(el, { title: tr("On the map") });
  let show = "both";
  segmented(mBody, {
    label: tr("Show"), value: show,
    options: [{ value: "both", label: tr("Ports & airports") }, { value: "ports", label: tr("Ports") }, { value: "air", label: tr("Airports") }, { value: "none", label: tr("None") }],
    onChange: (x) => { show = x; drawSites(); },
  });
  const sizeBox = mk("div");
  mBody.appendChild(sizeBox);
  portBubbles = ctx.bubbles("ports", {
    rMax: 20, alpha: 0.5,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${tr("Port")} · <b>${tr("{n} t", { n: count3(b.it.tons) })}</b> (${b.it.year}) · #${b.it.rank}<br><span class="sub">${tr("exports {x} · imports {m} · domestic {d}", { x: count3(b.it.exports), m: count3(b.it.imports), d: count3(b.it.domestic) })}</span>`,
    onHover: (b) => portBars?.setHot(b ? b.key : null),
    onClick: (b) => { portBars?.setHot(b.key); flyTo(b.it); },
  });
  airBubbles = ctx.bubbles("airports", {
    rMax: 16, alpha: 0.5,
    tip: (b) => `<b>${esc(b.it.id)} · ${esc(b.it.name)}</b><br>${esc(infra.hubs?.[b.it.hub] || "")} · <b>${count3(b.it.enplanements)}</b> ${tr("boardings")}`,
    onHover: (b) => airBars?.setHot(b ? b.key : null),
    onClick: (b) => { airBars?.setHot(b.key); flyTo(b.it); },
  });
  function drawSites() {
    const pMax = Math.max(1, ...ports.map((p) => p.tons || 0)), aMax = Math.max(1, ...airports.map((a) => a.enplanements || 0));
    portBubbles.set(show === "both" || show === "ports" ? ports.filter((p) => fin(p.tons)).map((p) => ({ key: p.key, x: p.x, y: p.y, value: p.tons, color: PORT_COLOR, it: p })) : [], { vMax: pMax });
    airBubbles.set(show === "both" || show === "air" ? airports.filter((a) => fin(a.enplanements)).map((a) => ({ key: a.key, x: a.x, y: a.y, value: a.enplanements, color: AIR_COLOR, it: a })) : [], { vMax: aMax });
    sizeBox.innerHTML = (show === "both" || show === "ports" ? sizeLegend([1e6, 10e6], (x) => 20 * Math.sqrt(x / pMax), (x) => tr("{n} t", { n: count3(x) }), tr("Ports (blue): tonnes")) : "")
      + (show === "both" || show === "air" ? sizeLegend([1e6, 10e6], (x) => 16 * Math.sqrt(x / aMax), (x) => count3(x), tr("Airports (gold): boardings")) : "");
  }
  drawSites();

  // --- roads and rail -------------------------------------------------------------------------------------------
  const nBody = section(el, { title: tr("Roads and rails"), open: false });
  const nRoad = [0, 0], nRail = [0, 0];
  for (const r of infra.roads || []) nRoad[r[2]] = (nRoad[r[2]] || 0) + 1;
  for (const r of infra.rail || []) nRail[r[2]] = (nRail[r[2]] || 0) + 1;
  nBody.innerHTML = `<p class="adv-note">${(infra.road_classes || []).map((c, i) => `<b>${esc(c.name)}</b>: ${esc(tr("{n} hex links", { n: int(nRoad[i] || 0) }))}`).join(" · ")}<br>${(infra.rail_tiers || []).map((c, i) => `<b>${esc(c.name)}</b>: ${esc(tr("{n} hex links", { n: int(nRail[i] || 0) }))}`).join(" · ")}</p>
    <p class="adv-note">${esc(infra.rules?.roads || "")}</p><p class="adv-note">${esc(infra.rules?.rail || "")}</p>
    <p class="adv-note">${tr("Switch the road, rail and site art on or off from the <b>Map</b> menu beside Resources.")}</p>`;

  function flyTo(p) {
    if (!p) return;
    focusPoint(app, p.x, p.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3)));
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, infra.sources || [], [
    tr("Port traffic is the tonnes reported by every port company, summed by port zone and drawn at the zone's main terminal; river zones (Magdalena, Barrancabermeja) are approximate."),
    tr("Colombia publishes no open model of freight flows between cities, so unlike the US version there are no trade routes."),
    tr("Natural Earth roads and rails are map art, not statistics: a simplified alignment, and most of the rail network is out of service."),
  ]));

  return {
    onMapHover(h) {
      if (h.item?.kind === "port") portBars?.setHot(`p${h.item.data?.id}`);
      if (h.item?.kind === "airport") airBars?.setHot(`a${h.item.data?.id}`);
    },
    onMapClick(ev) {
      if (ev.item?.kind === "port" || ev.item?.kind === "airport") { flyTo(ev.item.data); return true; }
      return false;
    },
  };
}
