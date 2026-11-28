// The San Andrés, Providencia y Santa Catalina inset: the archipelago redrawn at a larger scale in a box over the
// Caribbean sea
// (data: insets.json). A static layer at z 69 (above the name plates, below the sea mist) that draws the frame,
// the islands, the two names and a title; hovering shows the tooltip, clicking emits "inset:open" (the card opens
// in layers/index.js). It has no switch: when the data is there it draws — it sits on open sea, never on hexes a
// lens colours, so it needs no fading.
import { t as tr } from "../../i18n.js";
import { esc, int, pct } from "../../format.js";
import { showPanel, hidePanel, popLine, gdpRow, statRow } from "../../ui/infoPanel.js";
import { css } from "../../color.js";

const ISLAND = { fill: "#4f7d2e", edge: "#2b4520" };        // mainland greens (render/art/terrain.js palette)
const FRAME = { stroke: "rgba(38,52,30,.55)", fill: "rgba(240,250,255,.18)" };
const INK = "rgba(43,69,32,.92)";
const FONT = "system-ui, -apple-system, sans-serif";

// Screen-px font sizes over the zoom range (Rpx = hex radius in css px): the names stay readable when small and
// never balloon; the title is one step bigger.
const namePx = (Rpx) => Math.max(9, Math.min(15, 0.28 * Rpx + 9));
const titlePx = (Rpx) => namePx(Rpx) + 3;

export function createInsetLayer(app) {
  let data = null;
  let version = 0;
  const setData = (d) => { data = d || null; version++; };
  const inset = () => (data && data.insets && data.insets[0]) || null;

  const layer = {
    id: "inset",
    z: 69,
    sig: () => `inset-v${version}`,
    visible: () => !!inset(),
    setData,
    draw(ctx, vp, w, o) {
      const it = inset();
      if (!it || !it.box || !it.polygons) return;
      const b = it.box;
      const s = o.s;
      // Frame: pale sea-tint fill and a subtle edge, like the AK/HI insets on US maps.
      ctx.save();
      ctx.fillStyle = FRAME.fill;
      ctx.strokeStyle = FRAME.stroke;
      ctx.lineWidth = 1.2 / s;
      ctx.beginPath();
      ctx.rect(b.x, b.y, b.w, b.h);
      ctx.fill();
      ctx.stroke();
      // Islands, even-odd fill (a ring inside another is a hole, e.g. a lagoon).
      ctx.beginPath();
      for (const ring of it.polygons) {
        ctx.moveTo(ring[0][0], ring[0][1]);
        for (let i = 1; i < ring.length; i++) ctx.lineTo(ring[i][0], ring[i][1]);
        ctx.closePath();
      }
      ctx.fillStyle = ISLAND.fill;
      ctx.fill("evenodd");
      ctx.lineWidth = 0.9 / s;
      ctx.strokeStyle = ISLAND.edge;
      ctx.stroke();
      // Municipality names, pushed a little east of their town so they never sit on the island's edge.
      const fs = namePx(o.Rpx) / s;                       // px → km (this ctx is in world units)
      ctx.font = `600 ${fs.toFixed(2)}px ${FONT}`;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = INK;
      for (const m of it.municipalities || []) {
        if (!m.label) continue;
        ctx.fillText(m.name, m.label.x + 0.55 * fs, m.label.y);
      }
      // Title at the bottom of the frame, over the open sea below San Andrés: drawn inside the box so the top bar can
      // never cover it, shrunk to fit the box width when it would overflow (legible once you zoom in).
      let tf = titlePx(o.Rpx) / s;
      ctx.font = `700 ${tf.toFixed(2)}px ${FONT}`;
      const tw = ctx.measureText(it.name).width;
      const avail = b.w * 0.96;
      if (tw > avail) {
        tf = Math.max(6 / s, tf * avail / tw);
        ctx.font = `700 ${tf.toFixed(2)}px ${FONT}`;
      }
      ctx.fillText(it.name, b.x + b.w / 2, b.y + b.h - tf * 2.0);
      ctx.restore();
    },
    hit(x, y) {
      const it = inset();
      const b = it && it.box;
      if (b && x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) return it;
      return null;
    },
    tooltip(it) {
      if (!it) return null;
      return (`${esc(it.official || it.name)}<br><span class="muted">`
        + `${tr("Island territory of Colombia, drawn at a larger scale. Click to see its data.")}</span>`);
    },
    click(it) {
      app.emit("inset:open", it.id);
      return true;
    },
  };
  return layer;
}

// --- inset card ---------------------------------------------------------------

/** Open the card for the inset `id` (usually "88") into the shared panel, with the same blocks the panels use. */
export function openInsetCard(app, id) {
  const doc = app.data.insets;
  const it = doc?.insets?.find((x) => x.id === id) || doc?.insets?.[0];
  if (!it) return;
  const n = app.data.nation?.nation || {};
  const muniRows = (it.municipalities || [])
    .map((m) => `<div class="city-row"><span class="cr-name">${esc(m.name)}</span>`
      + `<span class="cr-pop">${int(m.population)} ${tr("people")}</span></div>`)
    .join("");
  showPanel({
    kind: "inset",
    kindLabel: tr("Island department"),
    stripe: css([74, 117, 76]),
    title: it.official || it.name,
    sub: `${esc(it.name)} · DIVIPOLA ${esc(it.id)}`,
    headExtra: popLine(it),
    sections: [
      { title: tr("Economy"), html: gdpRow(it) },
      { title: tr("Living conditions"), html:
          statRow("l-poverty", "🥣", tr("Multidimensional poverty (IPM 2018)"), it.ipm, n.ipm, (x) => pct(x), false)
        + statRow("l-home", "🏚️", tr("Unmet basic needs (NBI 2018)"), it.nbi, n.nbi, (x) => pct(x), false) },
      { title: tr("Island municipalities"), html: muniRows },
    ],
    foot: tr("Drawn at a larger scale; 700 km north-west of the coast. {v}", { v: it.vintage }),
    onClose: hidePanel,
    onPedia: () => (app.pedia?.open ? app.pedia.open("Yields") : undefined),
  });
}

export function closeInsetCard() {
  hidePanel();
}

export function isInsetCardOpen() {
  const el = document.getElementById("city-panel");
  return !!el && !el.hidden && el.dataset.kind === "inset";
}
