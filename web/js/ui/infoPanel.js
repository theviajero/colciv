// Shared building blocks for the city and state panels (both render into #city-panel).
import { compact, dollars, esc, int, money, pct, yieldValue } from "../format.js";
import { icon, glyph } from "./icon.js";
import { t } from "../i18n.js";

// Industry → a "district" glyph: SVG icons i-<key> from icons.js; these emoji are only the fallback.
export const DISTRICT_ICON = {
  agriculture: "🌾", mining: "⛏️", construction: "🏗️", manufacturing: "🏭", wholesale: "📦", retail: "🛍️",
  transportation: "🚢", utilities: "⚡", information: "📡", finance: "🏦", real_estate: "🏘️", professional: "🔬",
  management: "🏢", admin: "🗂️", education: "🎓", health: "🏥", arts: "🎭", accommodation: "🍽️", other: "🔧",
  public_admin: "🏛️",
};

const panelEl = () => document.getElementById("city-panel");

// Yield tiles; `ranks` (optional) adds "#3 of 32" under each.
export function yieldGrid(nation, yields, ranks = null, rankOf = 0) {
  return nation.yields
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      return `<div class="yield-tile" title="${esc(y.label)}: ${esc(y.description || "")}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(y.label)}</div>
        ${r ? `<div class="rank" title="${esc(t("Rank among the {n} mapped departments (1 = largest)", { n: rankOf }))}">${esc(t("#{r} of {n}", { r, n: rankOf }))}</div>` : ""}</div>`;
    })
    .join("");
}

// One "value ▲ national value" row. higherIsGood: true / false / null (neutral).
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood) {
  let cmp = "";
  if (v != null && nv != null && nv !== 0) {
    const ratio = v / nv;
    const cls = Math.abs(ratio - 1) < 0.03 || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    // Within 3% of the national value reads as level: no arrow, no colour.
    const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}" title="${esc(t("Colombia (population-weighted average of its municipalities): {v}", { v: fmt(nv) }))}">${arrow} COL ${fmt(nv)}</span>`;
  }
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${esc(label)}</span><span><b>${fmt(v)}</b>${cmp}</span></div>`;
}

// Living conditions: poverty, unmet needs, internet, urbanisation; compared with Colombia.
export function amenities(o, n) {
  return `
    ${statRow("l-poverty", "🥣", t("Multidimensional poverty (IPM 2018)"), o.ipm, n.ipm, (x) => pct(x), false)}
    ${statRow("l-home", "🏚️", t("Unmet basic needs (NBI 2018)"), o.nbi, n.nbi, (x) => pct(x), false)}
    ${o.internet !== undefined ? statRow("l-broadband", "📡", t("Fixed internet per 100 people"), o.internet == null ? null : o.internet * 100, n.internet == null ? null : n.internet * 100, (x) => (x == null ? "–" : x.toFixed(1).replace(".", t("."))), true) : ""}
    ${statRow("l-developed", "🏙️", t("Lives in the urban seat"), o.urban_share, n.urban_share, (x) => pct(x), null)}`;
}

// Value added by the three large groups of activity, as bars.
export function industries(o, nation) {
  const g = o.gdp_by_sector;
  const ng = nation.nation?.gdp_by_sector;
  if (!g || !o.gdp) return `<p class="muted">${t("No value-added data.")}</p>`;
  const rows = [
    ["primary", t("Primary: farming, fishing, mining & oil"), "🌾", "#7fbf3f"],
    ["secondary", t("Secondary: industry, construction & utilities"), "⚙️", "#d9823b"],
    ["tertiary", t("Tertiary: commerce, services & government"), "🏪", "#b07ce0"],
  ];
  return rows
    .map(([k, label, emo, color]) => {
      const share = (g[k] || 0) / o.gdp;
      const nShare = ng && nation.nation.gdp ? (ng[k] || 0) / nation.nation.gdp : null;
      const lq = nShare ? share / nShare : 1;
      const tip = t("Share of value added is {x}× the national share", { x: lq.toFixed(1) });
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${esc(tip)}">×${lq.toFixed(1)}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${esc(tip)}">×${lq.toFixed(1)}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${emo}</span>
        <span>${esc(label)}${badge}</span><span class="n">${money(g[k])} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${share * 100}%;background:${color}"></i></div></div>`;
    })
    .join("");
}

export const gdpRow = (o) =>
  o.gdp != null
    ? `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}${t("Value added")}${o.gdp_year ? ` (${o.gdp_year})` : ""}</span><span><b>${money(o.gdp)}</b>${
        o.gdp_per_capita ? `<span class="cmp">${t("{v} per person", { v: money(o.gdp_per_capita) })}</span>` : ""}</span></div>`
    : "";

// " · ▲ 3.4% since 2018" from growth / growth_years, compared with Colombia in the tooltip.
export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const p = (g) => `${g >= 0 ? "+" : "−"}${pct(Math.abs(g))}`;
  const period = yrs ? `${yrs[0]}–${yrs[1]}` : "";
  const nat = Number.isFinite(n?.growth) ? ` (Colombia ${p(n.growth)})` : "";
  const tip = t("Population change {period}, DANE projections: {g}", { period, g: p(o.growth) }) + nat;
  const cls = o.growth >= 0 ? "good" : "bad";
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} ${pct(Math.abs(o.growth))}${
    yrs ? ` <span class="since">${t("since {y}", { y: yrs[0] })}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> ${t("people")}${extra}</div>`;

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${spec.kind === "state" ? t("Department") : t("City")}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="${t("Close panel (Esc)")}" title="${t("Close (Esc)")}">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${spec.kind === "state" ? t("Department") : spec.kindLabel || t("City")}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>${t("Almanac")} ›</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
