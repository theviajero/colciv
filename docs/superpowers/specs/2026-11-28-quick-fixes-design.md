# Quick fixes: data truth audit, operating power plants, municipality search, San Andrés inset

Approved by Victor on 2026-11-28.

## Intent

colciv is live and public. Before adding new data, make what is already there trustworthy and fix the known gaps
listed in the work log. Every number on screen must match what its publisher says.

## Goals

1. **Data truth audit.** For each of the 21 sources in `web/data/sources.json`: the publisher URL still answers, our
   vintage is the latest published, and 3–5 headline figures in `web/data` match the publisher's own published figure
   (e.g. national population 2025, Bogotá population, national GDP / value added, total crude bpd, installed power MW,
   port tonnage, airport passengers, number of municipalities, RUNAP park count). Output `docs/DATA_AUDIT.md`
   (source · figure · ours · publisher's · link · verdict). Each confirmed error is fixed in the pipeline and pinned
   by a test or a `pipeline check` rule.
2. **Operating power plants.** Replace WRI GPPD 2021 + UPME *registered* solar/wind with XM's plant list published on SIMEM
   (simem.co open API, no key; XM's own servapibi API times out from outside Colombia). SIMEM has no coordinates: place each plant by matching its name
   to a GPPD/UPME entry, else at its municipality seat. Total MW must match SIMEM's national net effective capacity (22.6 GW on 2026-11-27).
3. **Municipality search.** All 1,122 municipalities searchable (accent-insensitive), not only the 125 cities.
   Picking one selects it on the map and opens its panel.
4. **San Andrés inset.** A small boxed inset in a Caribbean corner of the map (like AK/HI insets on US maps) showing
   the archipelago and its data; clickable like any municipality.

## Non-goals

New datasets from the ideas list (crops, trade routes, ethnic territories, conflict, time slider); Spanish copy
review; US leftovers in `web/dev/`; deploying (only after Victor reviews).

## Anti-goals

- Changing a number without a publisher source that confirms it (an Opus review must confirm each correction).
- Silently dropping data: missing stays null, caveats stay visible in the Almanac.

## Constraints

- Static site, no build step, no keys. Python stdlib pipeline run with `uv`.
- Bilingual: every new UI string needs its Spanish entry.
- Done = 77+ unit tests pass, `pipeline check` 0 fail, headless Chrome (chrome-devtools-mcp) shows no console errors
  in ES and EN on map, search, inset, panels.

## Approaches considered

- **Plants: XM list (chosen)** vs keep GPPD and filter UPME by an "in operation" flag (UPME's flag is not reliable and
  GPPD stops in 2021) vs Paratec scrape (no stable API).
- **Audit: per-source agents, cheap model collects, strong model verifies (chosen)** vs one big audit pass (too much
  context, misses) vs trusting the pipeline checks (they test shape, not truth).
- **San Andrés: inset box (chosen)** vs extending the hex grid 700 km offshore (mostly ocean, breaks framing).

## How it gets built (Victor's call)

Opus writes the plan and reviews; Haiku agents do the mechanical work (fetching publisher pages, comparing figures,
coding each task). No figure changes unless an Opus reviewer has confirmed it against the publisher.

## Left to the builder

Inset placement and size; search result ranking (cities first, then municipalities by population); XM name-matching
rules; the exact headline figures per source.
