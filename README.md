# colciv: Colombia as a strategy game, built from real data

**Live:** https://colciv.theviajero.com · *[Español más abajo](#español)*

> **Based on [usaciv](https://karpathy.ai/usaciv) by [Andrej Karpathy](https://karpathy.ai)** (MIT licence), which draws
> the United States the same way. colciv reuses his rendering engine and data contracts and replaces the data with
> Colombian sources. All credit for the original idea and engine goes to him.

A visualizer (not a game) that draws the **real** Colombia like a turn-based 4X strategy map, in **Spanish and
English**. Hex terrain comes from elevation and land-cover data. Cities have yield banners built from DANE value added
and higher-education enrolment. Resources are real power plants, oil fields and mines. Roads, ports, airports and
wonders (UNESCO sites, national parks) sit on the tiles. Lenses colour every municipality by poverty, internet, Saber 11
scores and more. Every number traces back to a public source in the in-app **Almanac**.

It is a port of Andrej Karpathy's [usaciv](https://karpathy.ai/usaciv) (MIT): the rendering engine (plain ES modules,
Canvas 2D, no build step) is his; the data pipeline, the tropical terrain art and the Spanish/English layer are new.

## Quick start

You need [uv](https://docs.astral.sh/uv/). Nothing else.

```bash
uv run python -m pipeline serve --port 8791      # http://127.0.0.1:8791  (?lang=es | ?lang=en)
```

The built data (`web/data/`, ~3 MB) is included, so that is all it takes to run it. `web/` is a static site you can
upload anywhere. Rebuild the data from the publishers (downloads ~350 MB into `data/raw/`, cached):

```bash
uv run python -m pipeline all          # fetch → process → build → check
uv run python -m unittest discover -s tests
```

**Deploy:** `web/` is served as a static Cloudflare Worker (`wrangler.jsonc`): `npx wrangler@4.169.0 deploy`.

The language comes from `?lang=`, then the ES | EN switch (remembered in the browser), then the browser language.

## What's in it

- **Map**: continental Colombia in ~4,400 hexes of 10 km (Albers equal-area centred on the country), relief from
  ETOPO1 tuned for the Andes (plateaus like the Sabana de Bogotá stay flat; snow only above ~4,500 m), land cover from
  ESA WorldCover (rainforest, Andean forest, savanna & pasture, páramo, mangroves…), rivers, departments.
- **Cities**: the six legally constituted metropolitan areas plus every municipality whose urban seat has 30,000+
  people (125 cities). Bogotá is the Capital District alone.
- **Yields**: Food, Production and Commerce are DANE value added of primary, secondary and tertiary activities; Gold
  is total value added; Science is higher-education students (SNIES). Money is current Colombian pesos.
- **Lenses** (municipal data spread onto hexes): population density, growth 2018–2025, urban share, output per
  person, multidimensional poverty (IPM), unmet basic needs (NBI), formal work (contributory health regime), internet,
  students, Saber 11, forest, savanna & pasture, cropland, built-up.
- **Resources**: hydro, gas and coal plants, solar and wind farms, oil fields (barrels/day), coal, gold, emeralds,
  nickel, platinum.
- **Map layers**: roads and railways (Natural Earth), port zones by tonnage, airports by passengers, wonders.
- **City View, Advisors, Explorer, Almanac, share images**, as in usaciv, adapted to Colombian data.

## Data sources

All public, no API keys. The Almanac lists the exact files, URLs, checksums and caveats.

| Source | Publisher | Used for |
|---|---|---|
| Marco Geoestadístico Nacional (via HDX COD-AB) | DANE / OCHA | Departments, municipalities, DIVIPOLA codes |
| DIVIPOLA | DANE (datos.gov.co) | Municipal seat coordinates |
| Population projections 2018–2042 | DANE | Population, growth, urban share |
| Municipal value added 2011–2024p | DANE | Gold, Food, Production, Commerce |
| IPM and NBI, Censo 2018 | DANE | Poverty lenses |
| Higher-education enrolment (SNIES) | MinEducación | Science, students lens |
| Fixed internet accesses | MinTIC | Internet lens |
| Saber 11 results | ICFES | Saber 11 lens |
| Health affiliates by regime | MinSalud | Formal-work lens |
| ETOPO1 (ERDDAP) | NOAA NCEI | Relief, ocean depth |
| WorldCover 2021 | ESA / VITO Terrascope | Land cover |
| Natural Earth 1:10m | Natural Earth | Neighbours, rivers, lakes, roads, railways |
| Global Power Plant Database v1.3; FNCER projects | WRI; UPME | Power plants, solar, wind |
| Crude production by field | MinEnergía / ANH | Oil fields |
| Royalty-paying mineral production | ANM | Mines |
| Port traffic | Superintendencia de Transporte | Ports |
| Origin–destination air traffic; OurAirports | Aerocivil; OurAirports | Airports |
| RUNAP | Parques Nacionales Naturales | National parks, protected land |

## Reading the map honestly

- **Yields are names given to real figures.** Value added is counted where production happens: oil and mining towns
  score high on output per person even when their residents are poor.
- **Poverty figures are from the 2018 census**, the latest municipal ones. The "COL" comparison is the
  population-weighted average of municipalities, which differs from DANE's headline national rate.
- **Missing data stays missing** (null, never 0). Mining figures cover royalty-paying production only; informal gold
  mining is not in them. WorldCover counts pasture as grassland and misses many tree crops (coffee, oil palm).
- **San Andrés, Providencia y Santa Catalina** (700 km offshore) are in every national total; the map draws them in the
  **inset** at the top-left, at a larger scale — click it for its data.

## How it works

```
pipeline/  core/ (downloads, projection, hex grid, shapefile + PNG readers) · sources/ (one module per publisher)
           build/ (world, economy, municipal, sites, citizens, catalog) · check.py (validates web/data)
web/       js/ (the usaciv engine; i18n.js + i18n/es*.js for Spanish) · data/ (generated JSON)
docs/      DATA_CONTRACTS.md: the shape of every web/data file (usaciv's contracts; Colombian differences noted there)
```

Code: MIT (see [LICENSE](LICENSE), Andrej Karpathy's original notice kept). Data: each publisher's terms, cited in the
Almanac (DANE and datos.gov.co open data, ESA WorldCover CC BY 4.0, WRI GPPD CC BY 4.0, HDX COD-AB CC BY-IGO).

---

## Español

> **Basado en [usaciv](https://karpathy.ai/usaciv) de [Andrej Karpathy](https://karpathy.ai)** (licencia MIT), que
> dibuja Estados Unidos de la misma forma. colciv reutiliza su motor de dibujo y sus contratos de datos y cambia los
> datos por fuentes colombianas. El mérito de la idea y del motor original es suyo.

Un visualizador (no un juego) que dibuja la Colombia **real** como un mapa de estrategia por turnos 4X, en **español e
inglés**. El terreno hexagonal sale de datos de elevación y cobertura del suelo; las ciudades llevan estandartes con
rendimientos calculados con el valor agregado del DANE y la matrícula en educación superior; los recursos son
centrales eléctricas, campos petroleros y minas reales; vías, puertos, aeropuertos y maravillas (Patrimonio de la
UNESCO, parques nacionales) están en las casillas. Los lentes colorean cada municipio por pobreza, internet, Saber 11
y más. Cada número remite a una fuente pública en el **Almanaque**.

Es una adaptación de [usaciv](https://karpathy.ai/usaciv) de Andrej Karpathy (MIT): el motor de dibujo es suyo; la
cadena de datos colombiana, el arte tropical y la capa en español/inglés son nuevos.

**Ejecutar:** instala [uv](https://docs.astral.sh/uv/) y corre `uv run python -m pipeline serve --port 8791`, luego
abre http://127.0.0.1:8791 (`?lang=es` o `?lang=en`). **Reconstruir los datos:** `uv run python -m pipeline all`.
**Pruebas:** `uv run python -m unittest discover -s tests`.

**Cómo leer el mapa:** los rendimientos son nombres de juego para cifras reales (valor agregado en pesos corrientes,
contado donde se produce); la pobreza (IPM, NBI) es del Censo 2018; los datos que faltan se quedan vacíos, nunca en 0;
San Andrés (a 700 km de la costa) cuenta en los totales y se dibuja en el **recuadro** superior de la izquierda, a
mayor escala — haz clic para ver sus datos.
