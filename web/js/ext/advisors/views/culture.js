// Culture advisor ("Keeper of Wonders"): wonders by published rule (wonders.json): UNESCO World Heritage sites, the
// largest national parks (with their protected land) and a few curated landmarks.
import { esc, fin, el as mk } from "../core/util.js";
import { int, count3 } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { section, tiles, segmented, sourcesHtml } from "../core/view.js";
import { frameBox, focusPoint } from "../core/frame.js";
import { t as tr, locale } from "../../../i18n.js";

const KIND = () => ({
  natural: { label: tr("Nature"), color: "#6aa84f" },
  landmark: { label: tr("Heritage & landmarks"), color: "#e0b54c" },
});
const RULE_TITLE = () => ({ unesco: tr("UNESCO World Heritage"), national_park: tr("National parks"), landmark: tr("Landmarks") });

function metricText(w) {
  const m = w.metrics || {};
  if (w.rule === "unesco") return fin(m.inscribed) ? tr("inscribed {y}", { y: m.inscribed }) : "UNESCO";
  if (w.rule === "national_park") return fin(m.area_km2) ? `${Number(m.area_km2).toLocaleString(locale)} km²` : "–";
  return tr("landmark");
}

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const won = await app.loadData("wonders");
  const K = KIND(), RT = RULE_TITLE();
  const wonders = (won?.wonders || []).map((w) => ({ ...w, key: w.id }));
  const byRule = (id) => wonders.filter((w) => w.rule === id);
  const parkArea = byRule("national_park").reduce((a, w) => a + (w.metrics?.area_km2 || 0), 0);

  el.insertAdjacentHTML("beforeend", tiles([
    { label: tr("Wonders"), value: int(wonders.length), sub: tr("{u} UNESCO · {p} parks · {l} landmarks", { u: byRule("unesco").length, p: byRule("national_park").length, l: byRule("landmark").length }) },
    { label: tr("World Heritage"), value: int(byRule("unesco").length), sub: tr("sites on the mainland") },
    { label: tr("Park land"), value: `${count3(parkArea)} km²`, sub: tr("the {n} largest national parks", { n: byRule("national_park").length }) },
  ]));

  let wonderBars = [];
  const bubbles = ctx.bubbles("wonders", {
    rMax: 9, minR: 9, alpha: 0.28,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(RT[b.it.rule] || b.it.kind)}${b.it.curated ? "" : ` #${b.it.rank}`} · ${esc(metricText(b.it))}${b.it.curated ? `<br><span class="sub">${tr("hand-picked, not ranked by data")}</span>` : ""}`,
    onHover: (b) => { for (const w of wonderBars) w.setHot(b ? b.key : null); },
    onClick: (b) => flyTo(b.it),
  });
  if (won && wonders.length) {
    const wBody = section(el, { title: tr("Wonders"), kicker: tr("Each chosen by a published rule"), note: tr("Hover a wonder to find it on the map; click to fly there. National parks light up their protected land.") });
    let kind = "all";
    segmented(wBody, {
      label: tr("Kind"), value: kind,
      options: [{ value: "all", label: tr("All") }, ...Object.entries(K).filter(([k]) => wonders.some((w) => w.kind === k)).map(([k, v]) => ({ value: k, label: v.label }))],
      onChange: (v) => { kind = v; drawWonders(); },
    });
    const wHost = mk("div");
    wBody.appendChild(wHost);
    function drawWonders() {
      wHost.innerHTML = "";
      wonderBars = [];
      const vis = wonders.filter((w) => kind === "all" || w.kind === kind);
      for (const rule of won.rules || []) {
        const list = vis.filter((w) => w.rule === rule.id);
        if (!list.length) continue;
        wHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(RT[rule.id] || rule.id)}</h4><p class="adv-note adv-rule">${esc(rule.text)}</p>`);
        const host = mk("div");
        wHost.appendChild(host);
        const val = (w) => (w.rule === "national_park" ? w.metrics?.area_km2 : null);
        wonderBars.push(barList(host, {
          rank: rule.id === "national_park", compact: true, ariaLabel: RT[rule.id] || rule.id,
          rows: list.map((w) => ({ key: w.key, label: w.short || w.name, full: w.name, sub: w.state, value: val(w), text: metricText(w), color: K[w.kind]?.color })),
          onHover: (r) => {
            const w = r ? wonders.find((x) => x.key === r.key) : null;
            link.hover(w ? { cells: new Set(w.cells && w.cells.length ? w.cells : w.cell != null ? [w.cell] : []), label: w.short || w.name } : null);
            bubbles.setHot(w ? w.key : null);
          },
          onClick: (r) => flyTo(wonders.find((x) => x.key === r.key)),
        }));
      }
      bubbles.set(vis.filter((w) => fin(w.x) && fin(w.y)).map((w) => ({ key: w.key, x: w.x, y: w.y, value: 1, color: K[w.kind]?.color || "#ccc", it: w })), { vMax: 1 });
    }
    drawWonders();
    wBody.insertAdjacentHTML("beforeend", `<p class="adv-note">${tr("Map markers:")} <i class="dot" style="background:${K.natural.color}"></i>${esc(K.natural.label.toLowerCase())} · <i class="dot" style="background:${K.landmark.color}"></i>${esc(K.landmark.label.toLowerCase())}.</p>`);
  } else el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">${tr("No wonders data.")}</p>`);

  function flyTo(w) {
    if (!w) return;
    if (w.cells && w.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(w.cells) });
      if (b) return frameBox(app, b, { pad: 60, maxScale: 3 });
    }
    focusPoint(app, w.x, w.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, won?.sources || ["runap"], [
    tr("UNESCO sites are placed at a representative point; large sites (the Coffee Cultural Landscape, Chiribiquete) cover far more than one hex."),
    tr("Parks are ranked by area, not visits: Parques Nacionales publishes visitor counts only in reports, not as open data."),
    tr("The landmarks are a hand-picked list, ordered alphabetically, not a ranking."),
  ]));

  return {
    onMapHover(h) {
      if (h.item?.kind === "wonder") for (const w of wonderBars) w.setHot(h.item.data?.id ?? null);
    },
    onMapClick(ev) {
      if (ev.item?.kind !== "wonder") return false;
      flyTo(wonders.find((w) => w.id === ev.item.data?.id));
      return true;
    },
  };
}
