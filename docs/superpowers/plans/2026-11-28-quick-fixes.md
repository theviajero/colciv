# Quick fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove every on-screen number against its publisher, show only power plants that really operate, make all
municipalities searchable, and draw San Andrés in an inset.

**Architecture:** The audit is a deterministic extractor (our figures) plus cheap-model research (publisher figures)
plus strong-model verification of every mismatch; confirmed errors become fix tasks appended to this plan. Plants move
from WRI GPPD 2021 + UPME registrations to SIMEM (XM's open data). Search gains a third entry kind. The inset is a new
static map layer fed by a new `web/data/insets.json`, so no existing data contract changes.

**Tech Stack:** Python 3 stdlib pipeline (`uv run python -m pipeline …`), `unittest`; plain ES modules + Canvas 2D,
`node --test` for pure JS; chrome-devtools-mcp for browser checks; duckdb CLI for ad-hoc data queries.

**Spec:** `docs/superpowers/specs/2026-11-28-quick-fixes-design.md`

## Global Constraints

- Every number change must be confirmed by an Opus reviewer against the publisher's own page or file (spec anti-goal).
- Missing data stays `null`, never `0`; caveats stay visible in the Almanac (`sources.json` / resource descriptions).
- No keys, no build step. New raw downloads go through the source's `download()` into `data/raw/` (cached).
- Every new UI string has its Spanish entry in `web/js/i18n/es*.js`; every new data text carries `i18n.es`.
- Done gate: `uv run python -m unittest discover -s tests` passes; `uv run python -m pipeline check` 0 FAIL;
  chrome-devtools-mcp shows 0 console errors in `?lang=es` and `?lang=en` on map, search, inset, panels.
- No deploy. Commits on a branch `quick-fixes`; no AI attribution in commit messages.

## Review Focus

1. Queries without accents or ñ (`bogota`, `narino`, `cucuta`, `san andres`) must find the right place.
2. Same municipality name in two departments (`Barbosa` ANT/SAN, `Albania` CAQ/GUA/SAN): both listed, department shown.
3. A municipality that belongs to a city (`Bello` → Valle de Aburrá) opens the city, not a bare hex.
4. SIMEM plants whose names don't match any located plant: still in national totals, and `pipeline check` warns if
   placed MW < 90 % of the national total for that type.
5. The inset never covers land hexes or a city banner, and its labels fit in Spanish at 900 px wide.

Each line's test is in the owning task (Task 4: 1–3, Task 3: 4, Task 5: 5).

---

### Task 1: Extract our headline figures

**Files:**
- Create: `pipeline/audit.py` (CLI: `uv run python -m pipeline audit` → writes `docs/audit/ours.json`)
- Modify: `pipeline/__main__.py` (register `audit` command)
- Test: `tests/test_audit.py`

**Interfaces:**
- Produces: `ours_figures(web_dir: Path) -> list[dict]`, each `{"id": str, "source": str, "label": str, "value": float|int,
  "unit": str, "year": int|None}`; `docs/audit/ours.json` = that list.

- [ ] **Step 1: Write the failing test** `test_ours_figures_cover_every_source`: run on `web/data`; assert every id in
  `sources.json` has ≥ 1 figure, ids are unique, values are numbers, and these ids exist with these exact meanings:
  `pop_national_2025` (sum of all municipalities **including 88**), `pop_bogota_2025`, `municipalities_count`,
  `departments_count`, `va_national_2024`, `ipm_bogota_2018`, `crude_bpd_national`, `plants_mw_total`,
  `airport_pax_eldorado`, `ports_tonnes_total`, `runap_pnn_count`, `unesco_count`, `highest_hex_m`.
- [ ] **Step 2:** `uv run python -m unittest tests.test_audit -v` → FAIL (module missing).
- [ ] **Step 3: Implement `ours_figures`** reading only `web/data/*.json` (nation, states, counties, cities, resources,
  infrastructure, wonders, world, lenses) plus 3–5 figures per source; national figures come from `nation.json`, not
  re-summed hexes, so 88 is included.
- [ ] **Step 4:** test passes; run `uv run python -m pipeline audit` and commit `docs/audit/ours.json`.
- [ ] **Step 5: Commit** `git commit -m "Audit: extract our headline figures per source"`.

### Task 2: Verify against publishers (research, no code)

**Files:**
- Create: `docs/audit/publisher/<source-group>.json` (one per group), `docs/DATA_AUDIT.md`

**Interfaces:**
- Consumes: `docs/audit/ours.json` (Task 1).
- Produces: per figure `{"id", "publisher_value", "publisher_year", "url", "quote", "verdict": "match"|"mismatch"|"definition"|"not_found"}`.
  `match` = within 1 % (or exact for counts) for the same year and definition; `definition` = same topic, different
  definition (e.g. population-weighted municipal IPM vs DANE headline) and the app already says so.

- [ ] **Step 1: Collect (Haiku, 5 parallel agents)**, groups: (a) DANE population/boundaries/DIVIPOLA/ages,
  (b) DANE value added/GDP/poverty, (c) education/internet/health (SNIES, MinTIC, ICFES, MinSalud),
  (d) energy & mining & SIMEM (ANH, ANM, SIMEM `0bfc9d`), (e) transport/parks/heritage/terrain (Supertransporte,
  Aerocivil, RUNAP, UNESCO, ETOPO, WorldCover, Natural Earth). Each agent also checks the source URL in
  `sources.json` returns 200 and whether a newer vintage exists. Agents must quote the publisher text/cell they used.
- [ ] **Step 2: Verify (Opus, 1 agent)** every non-`match` row and a 20 % random sample of `match` rows by opening
  the cited URL itself; it may overturn a verdict. Output only confirmed rows.
- [ ] **Step 3: Write `docs/DATA_AUDIT.md`**: table source · figure · ours · publisher · year · link · verdict, then a
  "Confirmed errors" list. Each confirmed error becomes **Task 2.N** appended to this plan (TDD: a test or
  `pipeline/check.py` rule pinning the publisher value, then the pipeline fix, rebuild, commit).
- [ ] **Step 4: Commit** `git commit -m "Data audit against publishers"`.

### Task 3: Operating power plants from SIMEM

**Files:**
- Create: `pipeline/sources/simem.py`
- Modify: `pipeline/sources/energy_mining.py` (PowerPlants: keep WRI/UPME only as *location* lookups),
  `pipeline/build/sites.py:78-110` (resource descriptions, EN+ES), `pipeline/check.py` (placed-share rule),
  `pipeline/sources/__init__.py` (register)
- Test: `tests/test_colombia.py` (new cases), fixtures in `tests/fixtures/simem_*.json`

**Interfaces:**
- SIMEM API: `GET https://www.simem.co/backend-files/api/PublicData?datasetId=<id>&startDate=YYYY-MM-DD&endDate=YYYY-MM-DD`
  → `result.records`. Datasets: `0bfc9d` plant parameters (`NombrePlanta`, `CodigoPlanta`, `TipoGeneracion`
  ∈ Solar/Hidraulica/Termica/Eolica, `CapEfectivaNeta` in **kW**, `FPO`, `TipoClasificacion`, `Fecha`);
  `8ae7da` thermal fuels (fuel per `CodigoPlanta`). Use the latest `Fecha` in a 30-day window ending at fetch date.
- Produces interim `power_plants`: `{"vintage": "SIMEM (XM) <date>", "plants": [{"code", "name", "fuel", "mw", "fpo",
  "lat"|None, "lon"|None, "municipio"|None, "located_by": "wri"|"upme"|"manual"|None}], "totals_mw": {fuel: float}}`.
  `fuel` ∈ hydro, gas_plant, coal_plant, oil_plant, solar, wind (same ids as today).

- [ ] **Step 1: Failing tests** with a small fixture (5 plants: one hydro matching a WRI name with different accents/case,
  one coal via `8ae7da`, one 30 kW rooftop solar, one solar with UPME municipality, one unmatched thermal):
  `test_simem_kw_to_mw`, `test_simem_fuel_from_heat_rate_dataset`, `test_simem_name_match_ignores_accents_and_prefixes`
  (strip `CENTRAL`, `TERMO`, `PCH`, `PSF`, punctuation), `test_unmatched_plant_kept_in_totals_without_coords`,
  `test_totals_include_rooftop`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `Simem(Source)` with `fetch()`/`process()` like the other sources; matching:
  normalized-name exact, then token-set equality, then manual `LOCATIONS = {code: (lon, lat)}` for big plants
  left over (only plants ≥ 100 MW; each coordinate cited in a comment).
  Map thresholds stay: hydro/gas/coal/oil ≥ 100 MW, solar ≥ 9 MW, wind any.
- [ ] **Step 4: Check rule** `quality_plants`: WARN when placed MW / `totals_mw[fuel]` < 0.9 for hydro, gas, coal;
  FAIL when `totals_mw` total is outside 15–30 GW. Test in `tests/test_check.py`.
- [ ] **Step 5:** update `sources.json` entry (title, publisher "XM via SIMEM", url, licence, vintage) and the
  hydro/solar/wind/gas/coal descriptions EN+ES (no more "registered projects" wording; say "in operation per XM").
- [ ] **Step 6:** `uv run python -m pipeline all`, tests, check; national MW must match the audit's SIMEM figure.
- [ ] **Step 7: Commit** `git commit -m "Power plants from SIMEM (XM): only plants in operation"`.

### Task 4: Search all municipalities

**Files:**
- Modify: `web/js/app/search.js`, `web/js/main.js:690-697`, `web/js/i18n/es.js` (new strings)
- Create: `web/js/app/searchIndex.js` (pure, no DOM), `tests/js/searchIndex.test.mjs`

**Interfaces:**
- Produces: `buildEntries({cities, states, municipalities}) -> Entry[]` and `rank(entries, q, max=8) -> Entry[]`
  (moved out of `search.js`, same scoring). `municipalities`: `[{geoid, name, stateAbbr, stateName, population, cell|null,
  cityId|null, inset: boolean}]` from `counties.json` rows + `insets.json` (Task 5) municipalities.
  Entry kind `"muni"`; sub label `"<Department>"`. Ranking ties: cities, then departments, then municipalities, by population.
- `onPick({kind:"muni", muni})` in main.js: `cityId` → `selectCity`; `inset` → `events.emit("inset:open", geoid)`;
  else `selectState(stateIndex)` + fly to `muni.cell` + pin the cell tooltip.

- [ ] **Step 1: Failing tests** (`node --test tests/js/`): `narino` finds Nariño; `cucuta` finds Cúcuta; `barbosa`
  returns two entries with different sub labels; `bello` entry carries `cityId` of Valle de Aburrá; `medellin` ranks
  the city before the municipality; `san andres` finds the 88001 entry with `inset: true`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `searchIndex.js`; make `search.js` use it; placeholder becomes
  "Search cities, departments & municipalities" / "Buscar ciudades, departamentos y municipios" (short "Search" kept).
- [ ] **Step 4:** tests pass; browser: type `bello`, `narino`, `barbosa`, check behaviour in ES and EN, no console errors.
- [ ] **Step 5: Commit** `git commit -m "Search every municipality"`.

### Task 5: San Andrés inset

**Files:**
- Create: `pipeline/build/insets.py`, `web/js/ext/layers/inset.js`
- Modify: `pipeline/build/__init__.py` or the build runner (emit `web/data/insets.json`), `pipeline/check.py`
  (`check_insets`), `web/js/ext/layers/index.js` (register layer + `inset:open` handler), `web/js/i18n/es*.js`,
  `docs/DATA_CONTRACTS.md` (new file's shape)
- Test: `tests/test_builders.py`, `tests/test_check.py`

**Interfaces:**
- `web/data/insets.json`: `{"vintage", "insets": [{"id": "88", "name", "official", "i18n": {"es": {...}}, "box": {"x","y","w","h"}
  (world km), "polygons": [[[x, y], …]] (world km inside box), "population", "gdp", "gdp_per_capita", "ipm", "nbi",
  "municipalities": [{"geoid", "name", "population", "label": {"x","y"}}]}]}`; figures from the same interim data
  the states use (DANE projections 2025, value added 2024p, IPM/NBI 2018).
- Layer: `{id: "inset", z: 69, visible, draw, hit, click}` following `layers.js`; click opens a card with the figures
  above and a line "Drawn at a larger scale; 700 km north-west of the coast" (EN/ES).

- [ ] **Step 1: Failing tests:** `test_inset_box_is_all_sea` (every grid cell under the box is ocean and ≥ 1 cell from
  land), `test_inset_figures_match_interim` (population equals DANE 2025 sum of 88001 + 88564),
  `test_check_insets_rejects_missing_box`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `build_insets()`: project 88's MGN polygons with the same Albers, scale ×4 around their
  centroid, place the box in the Caribbean sea area north-west of the mainland (search the grid for the first
  all-sea box of the needed size, top-left first).
- [ ] **Step 4: Implement the layer** (frame, islands, names, "San Andrés y Providencia" title) and the card.
- [ ] **Step 5:** browser at 1400 and 900 px, ES/EN: box visible, not over land or banners, click opens card, search
  `providencia` opens it, no console errors.
- [ ] **Step 6: Commit** `git commit -m "San Andrés inset"`.

### Task 6: Finish

- [ ] Full gate (Global Constraints), README (EN+ES: sources table gains SIMEM, "Reading the map honestly" San Andrés
  line updated), Almanac text, work log entry in `~/llm-wiki-vault/wiki/personal/colciv-log.md` + commit there.
- [ ] Whole-branch review (Opus). Report to Victor; deploy only on his go.

## Execution model (Victor's choice)

Implementer subagents: `model: "haiku"`. Spec + code reviewers and the audit verifier: `model: "opus"`.
Task 2 Step 1 runs 5 Haiku agents in parallel; everything else is sequential.
