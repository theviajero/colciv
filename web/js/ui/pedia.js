// The Almanac: what every number means and exactly where it comes from.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";
import { t, isEs, locale } from "../i18n.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", grassland: "l-farmland", urban: "l-developed" };
// Glyph colour that reads on a resource medallion (dark on light faces such as nuclear yellow or silver).
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energy", mineral: "Minerals", agri: "Agriculture" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const L = (en, es) => (isEs ? es : en); // long prose, written in both languages
  const g = data.world.grid;
  const pages = {
    "About this map": () => `
      ${h2("pedia", "📖", t("About this map"))}
      ${L(`<p>This is the real Colombia, drawn like a strategy game. Nothing is invented: every tile, city and number
      comes from public data, listed under <i>Sources</i>. It is a port of Andrej Karpathy's <i>usaciv</i> (MIT licence) to
      Colombian data, in Spanish and English.</p>
      <h4>How it's built</h4>
      <p>Continental Colombia is projected (Albers equal-area, centred on the country) and cut into ${g.cols}×${g.rows} hexes,
      each ${g.radius * 2} km corner to corner. Each hex belongs to the department and municipality under most of its sample
      points. Terrain comes from elevation and land-cover samples inside each hex. San Andrés, Providencia and Santa Catalina
      lie 700 km offshore: they count in every national total and are drawn in the inset at a larger scale.</p>
      <p><b>Cities</b> are the six legally constituted metropolitan areas (Valle de Aburrá, Barranquilla, Bucaramanga, Cúcuta,
      Centro Occidente and Valledupar), summed over their municipalities, plus every other municipality whose urban seat
      (cabecera) has at least 30,000 people. Bogotá is the Capital District alone.</p>`,
      `<p>Esta es la Colombia real, dibujada como un juego de estrategia. Nada es inventado: cada casilla, ciudad y número
      sale de datos públicos, listados en <i>Fuentes</i>. Es una adaptación de <i>usaciv</i> de Andrej Karpathy (licencia
      MIT) a datos colombianos, en español e inglés.</p>
      <h4>Cómo está hecho</h4>
      <p>La Colombia continental se proyecta (Albers de áreas iguales, centrada en el país) y se divide en ${g.cols}×${g.rows}
      hexágonos de ${g.radius * 2} km de esquina a esquina. Cada hexágono pertenece al departamento y al municipio que ocupan
      la mayoría de sus puntos de muestra. El terreno sale de muestras de elevación y cobertura dentro de cada hexágono.
      San Andrés, Providencia y Santa Catalina están a 700 km de la costa: cuentan en todos los totales nacionales y se dibujan en el recuadro a mayor escala.</p>
      <p><b>Ciudades</b>: las seis áreas metropolitanas constituidas por ley (Valle de Aburrá, Barranquilla, Bucaramanga,
      Cúcuta, Centro Occidente y Valledupar), sumando sus municipios, y todos los demás municipios cuya cabecera tiene al
      menos 30.000 habitantes. Bogotá es solo el Distrito Capital.</p>`)}
      <h4>${t("Controls")}</h4>
      <p>${L("Drag or arrow keys / WASD to pan · scroll, +/– or double-click to zoom · click a city or a department to open it · / or ⌘K to search · L to cycle lenses · R to show or hide resources · ? for all shortcuts · Esc to close. The address bar always holds a link to what you're looking at; use <i>Share</i> to copy it or download a picture.",
      "Arrastra o usa las flechas / WASD para moverte · rueda, +/– o doble clic para acercar · clic en una ciudad o un departamento para abrirlo · / o ⌘K para buscar · L para cambiar de lente · R para mostrar u ocultar recursos · ? para todos los atajos · Esc para cerrar. La barra de direcciones siempre tiene un enlace a lo que estás viendo; usa <i>Compartir</i> para copiarlo o descargar una imagen.")}</p>`,
    Yields: () => `
      ${h2("y-production", "⚙️", t("Yields"))}
      <p>${L("Strategy-game yields mapped onto real measures. Four of them are value added (DANE's municipal value added, current pesos, the closest municipal figure to GDP), counted where the work is done; Science counts higher-education students where they study.",
      "Los rendimientos del juego de estrategia, asignados a medidas reales. Cuatro son valor agregado (el valor agregado municipal del DANE, pesos corrientes, la cifra municipal más cercana al PIB), contado donde se produce; Ciencia cuenta estudiantes de educación superior donde estudian.")}</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>${t("Living conditions")}</h4>
      <p>${L("Poverty (IPM) and unmet basic needs (NBI) come from the 2018 census, the latest municipal figures DANE publishes. Internet is fixed subscriptions per 100 residents (MinTIC). The 'COL' figure next to each value is the population-weighted average of the municipalities, which can differ from DANE's headline national rate.",
      "La pobreza (IPM) y las necesidades básicas insatisfechas (NBI) vienen del censo de 2018, las últimas cifras municipales que publica el DANE. Internet son suscripciones fijas por cada 100 habitantes (MinTIC). La cifra 'COL' junto a cada valor es el promedio de los municipios ponderado por población, que puede diferir de la tasa nacional oficial del DANE.")}</p>
      ${data.nation.note ? `<p class="muted">${esc(data.nation.note)}</p>` : ""}`,
    States: () => `
      ${h2("terrain", "🗺️", t("Departments"))}
      <p>${L(`Click any land hex without a city to open its department. A department's numbers are the sums (or population-weighted averages) of all its municipalities, so rural areas count too. <b>Ranks</b> ("#3 of ${data.states?.length || 32}") compare the mapped departments, Bogotá D.C. included; 1 is the largest.`,
      `Haz clic en cualquier hexágono de tierra sin ciudad para abrir su departamento. Las cifras de un departamento son las sumas (o promedios ponderados por población) de todos sus municipios, así que también cuentan las zonas rurales. Los <b>puestos</b> ("#3 de ${data.states?.length || 32}") comparan los departamentos del mapa, incluida Bogotá D.C.; 1 es el mayor.`)}</p>`,
    Terrain: () => {
      const tb = data.w?.tables || resolveTables(data.world.tables);
      const notes = data.world.tables?.notes || {};
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", t("Terrain"))}
      <p>${L("Each hex averages the ETOPO1 elevation samples inside it. Relief comes from the roughness (standard deviation) of those samples, tuned for the Andes so that high plateaus such as the Sabana de Bogotá stay flat; snow appears only near the summits above ~4,500 m.",
      "Cada hexágono promedia las muestras de elevación de ETOPO1 que caen dentro. El relieve sale de la rugosidad (desviación estándar) de esas muestras, ajustada a los Andes para que los altiplanos como la Sabana de Bogotá sigan planos; la nieve solo aparece cerca de las cumbres sobre ~4.500 m.")}</p>
      <h4>${icon("l-forest", "🌳", { size: 16 })} ${t("Land cover")}</h4>
      <p>${esc(notes.cover || "")}</p>
      <table>${tb.cover.filter((x) => x.id > 0 && (x.worldcover?.length ?? 1)).map(row).join("")}</table>
      <h4>${t("Relief")}</h4>
      <p>${esc(notes.relief || "")}</p>
      <table>${tb.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} ${t("Water")}</h4>
      <p>${esc(notes.water || "")}</p>
      <table>${tb.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>${t("Beyond the borders")}</h4>
      <p class="muted">${L("Foreign land (Venezuela, Brazil, Peru, Ecuador and Panama) is drawn under a light fog: it is shown for context, not mapped in detail.",
      "La tierra extranjera (Venezuela, Brasil, Perú, Ecuador y Panamá) se dibuja bajo una niebla ligera: se muestra como contexto, sin detalle.")}</p>`;
    },
    Lenses: () => `
      ${h2("layers", "▤", t("Lenses"))}
      <p>${L("Lenses recolour the map by one measure, built from municipal data. Each hex is sampled at 7 points; a municipality covering some of them is assumed to cover that share of the hex, and small municipalities that no sample hits are added to the hex of their seat. Other measures are averaged over the municipalities in a hex, weighted by population.",
      "Los lentes recolorean el mapa según una medida, construida con datos municipales. Cada hexágono se muestrea en 7 puntos; se asume que un municipio que cubre algunos cubre esa parte del hexágono, y los municipios pequeños que ninguna muestra toca se suman al hexágono de su cabecera. Las demás medidas se promedian entre los municipios del hexágono, ponderando por población.")}</p>
      <p>${t("Hover or drag the scale to show only that range")}.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((gr) => {
        const ls = data.lenses.lenses.filter((l) => !gr.id || l.group === gr.id);
        if (!ls.length) return "";
        return `${gr.name ? `<h3 class="grp">${icon(`g-${gr.id}`, "", { size: 16 })} ${esc(gr.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">${t("Scale")}: ${esc(l.scale)}, ${l.domain[0].toLocaleString(locale)}–${l.domain[1].toLocaleString(locale)} ${esc(l.unit)}${
            l.higher_is === "good" ? " · " + t("higher is better") : l.higher_is === "bad" ? " · " + t("higher is worse") : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    Resources: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", t("Resources"))}<p class="muted">${t("This data build has no resources layer.")}</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((x) => x.category || "other"))];
      return `
      ${h2("resources", "⛏️", t("Resources"))}
      <p>${L("Resources mark the country's biggest power plants, oil fields and mines on the tiles where they are. Only meaningful sites are shown: each type's threshold is in its description. Zoomed out, a hex shows its highest-ranked resource; zoom in to see more. Press <b>R</b> to show or hide them.",
      "Los recursos marcan las mayores centrales eléctricas, campos petroleros y minas del país en las casillas donde están. Solo se muestran los sitios relevantes: el umbral de cada tipo está en su descripción. De lejos, cada hexágono muestra su recurso principal; acércate para ver más. Pulsa <b>R</b> para mostrarlos u ocultarlos.")}</p>
      ${cats.map((c) => `<h4>${esc(t(CATEGORY[c] || c))}</h4><table class="res-table">
        <tr><th></th><th>${t("Type")}</th><th>${t("What counts")}</th><th>${t("Sites")}</th></tr>
        ${r.types.filter((x) => (x.category || "other") === c).map((x) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(x.color || "#24384f")};color:${inkOn(x.color)}">${glyph(x, 20)}</span></td>
          <td class="nm"><b>${esc(x.name)}</b>${x.unit ? `<br><span class="muted">${t("value in {u}", { u: esc(x.unit) })}</span>` : ""}</td>
          <td>${esc(x.description || "")}<br><span class="muted">${t("Source")}: ${esc(srcName(x.source))}</span></td>
          <td class="num">${count.get(x.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    Sources: () => `
      ${h2("pedia", "📖", t("Sources"))}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">${t("homepage")}</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>`).join("")}`,
  };

  const show = (name) => {
    if (!pages[name]) name = "About this map";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  const PAGE_LABEL = { States: "Departments" };
  nav.innerHTML = `<div class="hd">${t("Almanac")}</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(t(PAGE_LABEL[p] || p))}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "About this map") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
