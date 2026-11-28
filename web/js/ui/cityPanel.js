import { css } from "../color.js";
import { esc, popShort } from "../format.js";
import { isCapital } from "../world.js";
import { t } from "../i18n.js";
import { yieldGrid, amenities, industries, gdpRow, popLine, growthSpan, showPanel, hidePanel } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's departments as links to their panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="${esc(t("Open {name}", { name: w.raw.states[i].name }))}">${esc(w.raw.states[i].name)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  // Member municipalities of a metropolitan area.
  const names = new Map((w.raw.counties || []).map((c) => [c.geoid, c.name]));
  const members = (city.counties || []).length > 1
    ? `<p class="muted cp-members">${esc(t("Municipalities"))}: ${city.counties.map((g) => esc(names.get(g) || g)).join(", ")}</p>` : "";

  showPanel({
    kind: "city",
    kindLabel: city.metro ? t("Metropolitan area") : t("City"),
    stripe: col,
    title: city.name,
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("National capital"))}">★</span> ` : ""}${esc(city.name)}`,
    sub: `${esc(city.full || "")}${states ? `<div class="chips">${states}</div>` : ""}`,
    headExtra: popLine(city, growthSpan(city, n)) + members,
    sections: [
      { title: t("Yields"), html: `<div class="yield-grid">${yieldGrid(nation, city.yields)}</div>` },
      { title: t("Economy · value added by activity"), html: gdpRow(city) + industries(city, nation) },
      { title: t("Living conditions"), html: amenities(city, n) },
      city.peers?.length && { title: t("Similar-sized cities"), html: `<div class="chips">${city.peers.map((id) => {
        const c = ctx.cities?.find((x) => x.id === id);
        return c ? `<button class="chip" data-city="${esc(c.id)}">${esc(c.name)} · ${popShort(c.population)}</button>` : "";
      }).join("")}</div>` },
    ],
    foot: t("Sources: DANE population projections ({y}), municipal value added ({gy}p), Censo 2018 (IPM, NBI); MinTIC; SNIES. Colombia = national value.",
      { y: nation.year, gy: city.gdp_year || "" }),
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
      panel.querySelectorAll("[data-city]").forEach((b) => {
        b.onclick = () => {
          const c = ctx.cities?.find((x) => x.id === b.dataset.city);
          if (c && ctx.onCity) ctx.onCity(c);
        };
      });
    },
  });
}

export const closeCityPanel = hidePanel;
