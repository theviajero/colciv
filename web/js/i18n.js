// Languages: Spanish (default for Spanish-speaking browsers) and English.
//
//   t("English text")                    → the Spanish translation when the language is "es", else the text itself
//   t("Open {name}", {name: "Cali"})     → placeholders are filled after translating
//   localize(data)                       → data files carry English in their fields plus `i18n: {es: {...}}`
//                                           overrides; this merges the active language in place (recursively)
//   setLang("en")                        → remembers the choice and reloads the page
//
// The English text is the key, so an untranslated string simply shows in English. Spanish strings live in
// i18n/es.js. The choice comes from ?lang=, then localStorage, then the browser's language.
import { ES } from "./i18n/es.js";

export const LANGS = [
  { id: "es", label: "ES", name: "Español" },
  { id: "en", label: "EN", name: "English" },
];
const KEY = "colciv.lang";

function detect() {
  try {
    const q = new URLSearchParams(location.search).get("lang");
    if (q === "es" || q === "en") return q;
  } catch { /* no location (tests) */ }
  try {
    const v = localStorage.getItem(KEY);
    if (v === "es" || v === "en") return v;
  } catch { /* storage blocked */ }
  const nav = (typeof navigator !== "undefined" && (navigator.languages?.[0] || navigator.language)) || "es";
  return /^en\b/i.test(nav) ? "en" : "es";
}

export const lang = detect();
export const isEs = lang === "es";
/** BCP 47 locale for numbers and dates. */
export const locale = isEs ? "es-CO" : "en-US";
if (typeof document !== "undefined") document.documentElement.lang = lang;

const fill = (s, vars) => (vars ? s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] != null ? String(vars[k]) : m)) : s);

export function t(s, vars) {
  if (s == null) return "";
  const out = isEs ? ES[s] ?? s : s;
  return fill(out, vars);
}

/** Singular/plural: tn(n, "{n} city", "{n} cities"). */
export function tn(n, one, many, vars) {
  return t(n === 1 ? one : many, { n: Number(n).toLocaleString(locale), ...vars });
}

export function setLang(id) {
  if (id !== "es" && id !== "en") return;
  try { localStorage.setItem(KEY, id); } catch { /* storage blocked */ }
  const u = new URL(location.href);
  u.searchParams.set("lang", id);
  location.replace(u.toString());
}

/** Merge `i18n[lang]` overrides into every object of a data file, in place. Returns the data. */
export function localize(data) {
  const walk = (v, depth) => {
    if (!v || typeof v !== "object" || depth > 12) return;
    if (Array.isArray(v)) {
      // Long numeric arrays (per-cell values) hold no objects: skip them quickly.
      if (v.length > 64 && typeof v[0] !== "object") return;
      for (const x of v) walk(x, depth + 1);
      return;
    }
    const tr = v.i18n;
    if (tr && typeof tr === "object") {
      if (tr[lang]) Object.assign(v, tr[lang]);
      delete v.i18n;
    }
    for (const k in v) walk(v[k], depth + 1);
  };
  walk(data, 0);
  return data;
}
