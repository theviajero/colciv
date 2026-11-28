import { isEs, locale } from "./i18n.js";

// Short numbers. Spanish uses Colombian conventions: "mil" (10³), "M" (millones), "mil M" (mil millones) and
// "B" (billones, 10¹²); English uses K, M, B (billion) and T (trillion). Decimal comma in Spanish.
const SUFFIX = isEs ? { T: " B", B: " mil M", M: " M", K: " mil" } : { T: "T", B: "B", M: "M", K: "K" };
const dec = (s) => (isEs ? s.replace(".", ",") : s);

export function compact(n) {
  if (n == null || Number.isNaN(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return dec((n / 1e12).toFixed(a >= 1e13 ? 1 : 2)) + SUFFIX.T;
  if (a >= 1e9) return dec((n / 1e9).toFixed(a >= 1e11 ? 0 : 1)) + SUFFIX.B;
  if (a >= 1e6) return dec((n / 1e6).toFixed(a >= 1e8 ? 0 : 1)) + SUFFIX.M;
  if (a >= 1e3) return dec((n / 1e3).toFixed(a >= 1e5 ? 0 : 1).replace(/\.0$/, "")) + SUFFIX.K;
  return String(Math.round(n));
}

// Money is Colombian pesos (COP, current prices) everywhere in this app; "usd" in the data contracts is the
// historical unit key for "money" and is kept so the shared code paths stay the same.
// Spanish readers know "$" as the peso; English readers would read it as US dollars, so English says COL$.
export const CUR = isEs ? "$" : "COL$";
export const money = (n) => (n == null ? "–" : CUR + compact(n));
export const dollars = (n) => (n == null ? "–" : CUR + Math.round(n).toLocaleString(locale));
export const int = (n) => (n == null ? "–" : Math.round(n).toLocaleString(locale));
export const pct = (x, d = 1) => (x == null ? "–" : dec((x * 100).toFixed(d)) + "%");

export function yieldValue(y, v) {
  return y.unit === "usd" ? money(v) : compact(v);
}

export function popShort(n) {
  if (n >= 1e7) return Math.round(n / 1e6) + SUFFIX.M.trim();
  if (n >= 1e6) return dec((n / 1e6).toFixed(1)) + SUFFIX.M.trim();
  return Math.round(n / 1e3) + (isEs ? " mil" : "K");
}

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
