"""citizens.json: each city's residents by age (the City View's "Generations" row), from DANE's projections by age.

Colombia publishes no municipal occupation, commute, education or birthplace tables comparable to the US ACS, so
only the age row exists; the other rows of the contract are absent (the City View shows only rows listed in
`groups`). Figures use largest-remainder rounding so each row sums exactly to `figures.age`.
"""

from __future__ import annotations

import json

from ..core.paths import WEB_DATA
from ..core.store import load_interim_payload, write_web

REQUIRES = ["dane_ages", "cities.json"]
PRODUCES = ["citizens.json"]

FIGURES = 10
GROUPS = [
    {"key": "child", "label": "Children (under 18)", "icon": "c-child", "lines": "ages 0–17",
     "i18n": {"es": {"label": "Niños y adolescentes (menores de 18)", "lines": "edades 0–17"}}},
    {"key": "young", "label": "Young adults (18–34)", "icon": "c-young", "lines": "ages 18–34",
     "i18n": {"es": {"label": "Jóvenes (18–34)", "lines": "edades 18–34"}}},
    {"key": "midlife", "label": "Middle-aged (35–64)", "icon": "c-midlife", "lines": "ages 35–64",
     "i18n": {"es": {"label": "Adultos (35–64)", "lines": "edades 35–64"}}},
    {"key": "elder", "label": "65 and older", "icon": "c-elder", "lines": "ages 65+",
     "i18n": {"es": {"label": "Mayores de 65", "lines": "edades 65+"}}},
]
RANGES = {"child": (0, 17), "young": (18, 34), "midlife": (35, 64), "elder": (65, 100)}
RULE = {"specialist_high": 1.5, "specialist_low": 0.67, "min_share": 0.01, "max_high": 4, "max_low": 2}


def largest_remainder(counts: dict, n: int) -> dict:
    """Split n figures in proportion to counts (negatives count as 0); the parts always sum to n (or 0 if empty)."""
    counts = {k: max(0, v) for k, v in counts.items()}
    tot = sum(counts.values())
    if tot <= 0:
        return {k: 0 for k in counts}
    raw = {k: v / tot * n for k, v in counts.items()}
    out = {k: int(v) for k, v in raw.items()}
    left = n - sum(out.values())
    for k in sorted(raw, key=lambda k: (-(raw[k] - int(raw[k])), list(raw).index(k)))[:left]:
        out[k] += 1
    return out


def median_age(ages: list[int]) -> float | None:
    tot = sum(ages)
    if tot <= 0:
        return None
    half, acc = tot / 2, 0
    for a, v in enumerate(ages):
        if acc + v >= half:
            return round(a + (half - acc) / v, 1) if v else float(a)  # linear within the year of age
        acc += v
    return None


def age_row(ages: list[int]) -> dict | None:
    total = sum(ages)
    if total <= 0:
        return None
    counts = {k: sum(ages[a] for a in range(lo, min(hi, 100) + 1)) for k, (lo, hi) in RANGES.items()}
    return {"total": total, "counts": counts, "shares": {k: round(v / total, 3) for k, v in counts.items()},
            "figures": largest_remainder(counts, FIGURES), "median": median_age(ages)}


def build() -> None:
    src = load_interim_payload("dane_ages")
    ages = src["data"]["ages"]
    cities = json.loads((WEB_DATA / "cities.json").read_text())

    def summed(codes):
        acc = [0] * 101
        for c in codes:
            for a, v in enumerate(ages.get(c) or []):
                acc[a] += v
        return acc

    national = age_row(summed(list(ages)))
    nat_sh = national["shares"]
    out = {}
    for c in cities:
        row = age_row(summed(c.get("counties") or [c["id"]]))
        if not row:
            out[c["id"]] = None
            continue
        sh = {k: row["counts"][k] / row["total"] for k in RANGES}
        specs = []
        for k in RANGES:
            nat = national["counts"][k] / national["total"]
            if sh[k] < RULE["min_share"] and nat < RULE["min_share"]:
                continue
            ratio = sh[k] / nat if nat else None
            if ratio and (ratio >= RULE["specialist_high"] or ratio <= RULE["specialist_low"]):
                specs.append({"row": "age", "key": k, "share": round(sh[k], 4), "national": round(nat, 4), "ratio": round(ratio, 2)})
        specs.sort(key=lambda s: -abs(s["ratio"] - 1))
        out[c["id"]] = {"age": row, "specialists": specs, "reliable": True}
    write_web("citizens.json", {
        "version": 1, "vintage": src["vintage"], "year": src["data"]["year"], "sources": ["dane_ages"],
        "i18n": {"es": {"vintage": f"Proyecciones de población del DANE por edad, {src['data']['year']}"}},
        "figures": {"age": FIGURES},
        "rows": {"age": "Residents by age", "i18n": {"es": {"age": "Residentes por edad"}}},
        "groups": {"age": GROUPS},
        "rule": {**RULE, "text": "A group is a standout when its share is at least 1.5× (or at most 0.67×) the national share.",
                 "i18n": {"es": {"text": "Un grupo destaca cuando su proporción es al menos 1,5 veces (o como mucho 0,67 veces) la nacional."}}},
        "national": {"age": national, "specialists": []},
        "cities": out,
    })
    print(f"    {sum(1 for v in out.values() if v)} cities; national median age {national['median']}; shares {nat_sh}")


if __name__ == "__main__":  # pragma: no cover
    build()

