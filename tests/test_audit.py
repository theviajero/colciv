"""pipeline.audit on the real web/data: sources, coverage, and the meaning of the named figures."""

import json
import unittest
from pathlib import Path

from pipeline.audit import ours_figures

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "data"
DANE_POPULATION = ROOT / "data" / "interim" / "dane_population.json"

# Hard-coded on purpose: the test must not derive its expectations from the module under test.
EXPECTED_NULL_IDS = {"dane_gdp_dept_national", "formal_work_national", "saber11_national"}
# UNESCO sites come from a hard-coded list in pipeline/build/sites.py; no sources.json id feeds them.
UNSOURCED_EXCEPTIONS = {"wonders"}
# Sources that show two or more published figures on screen must get two or more figures.
MULTI_FIGURE_SOURCES = {"dane_population", "dane_ages", "dane_value_added", "dane_poverty", "airports", "mining",
                        "snies", "ports", "etopo", "natural_earth_roads"}
# id -> (expected unit, substrings the label must contain to state its scope)
NAMED = {
    "pop_national_2025": ("people", ["incl. San Andrés"]),
    "pop_national_nation_json_2025": ("people", ["EXCLUDING San Andrés"]),
    "pop_bogota_2025": ("people", ["Bogotá"]),
    "municipalities_count": ("count", ["on the map"]),
    "departments_count": ("count", ["on the map", "excl. San Andrés"]),
    "va_national_2024": ("COP", ["national scope", "excl. San Andrés"]),
    "ipm_bogota_2018": ("share 0-1", ["Bogotá"]),
    "crude_bpd_national": ("bpd", ["mapped"]),
    "plants_mw_total": ("MW", ["on the map"]),
    "airport_pax_eldorado": ("passengers", ["El Dorado"]),
    "ports_tonnes_total": ("tonnes", ["on the map"]),
    "runap_pnn_count": ("count", ["drawn on the map"]),
    "unesco_count": ("count", ["drawn on the map"]),
    "highest_hex_m": ("m", ["Highest hex"]),
}


class OursFiguresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.figs = ours_figures(WEB)
        cls.by_id = {f["id"]: f for f in cls.figs}
        cls.sources = {s["id"] for s in json.loads((WEB / "sources.json").read_text(encoding="utf-8"))}

    def test_figure_shape_and_ids(self):
        ids = [f["id"] for f in self.figs]
        self.assertEqual(len(ids), len(set(ids)), "figure ids must be unique")
        for f in self.figs:
            self.assertEqual(set(f), {"id", "source", "label", "value", "unit", "year"})
            self.assertTrue(f["label"], f["id"])

    def test_values_are_numbers_except_the_expected_nulls(self):
        nulls = {f["id"] for f in self.figs if f["value"] is None}
        self.assertEqual(nulls, EXPECTED_NULL_IDS)
        for f in self.figs:
            if f["value"] is not None:
                self.assertIsInstance(f["value"], (int, float), f["id"])
                self.assertNotIsInstance(f["value"], bool, f["id"])

    def test_every_source_is_in_sources_json(self):
        for f in self.figs:
            self.assertTrue(f["source"] in self.sources or f["source"] in UNSOURCED_EXCEPTIONS,
                            f"{f['id']} cites {f['source']!r}, not a sources.json id")

    def test_every_sources_json_id_has_a_figure(self):
        cited = {f["source"] for f in self.figs}
        self.assertEqual(self.sources - cited, set())

    def test_figure_counts_per_source(self):
        for sid in self.sources:
            n = sum(1 for f in self.figs if f["source"] == sid)
            self.assertLessEqual(n, 5, sid)
            if sid in MULTI_FIGURE_SOURCES:
                self.assertGreaterEqual(n, 2, f"{sid} shows two or more figures on screen")

    def test_named_figures_have_expected_unit_and_scope(self):
        for fid, (unit, scope) in NAMED.items():
            self.assertIn(fid, self.by_id)
            f = self.by_id[fid]
            self.assertIsNotNone(f["value"], fid)
            self.assertEqual(f["unit"], unit, fid)
            for token in scope:
                self.assertIn(token, f["label"], f"{fid} label must state its scope ({token!r})")

    @unittest.skipUnless(DANE_POPULATION.exists(), "needs data/interim (git-ignored): run `pipeline process dane_population`")
    def test_gap_between_all_municipalities_and_nation_json_is_the_88_populations(self):
        # The 88xxx municipality populations come from the DANE interim (not web/data): read them, sum them.
        municipios = json.loads(DANE_POPULATION.read_text(encoding="utf-8"))["data"]["municipios"]
        year = str(self.by_id["pop_national_2025"]["year"])
        san_andres = sum(m["total"][year] for code, m in municipios.items() if code.startswith("88"))
        self.assertGreater(san_andres, 0)
        gap = self.by_id["pop_national_2025"]["value"] - self.by_id["pop_national_nation_json_2025"]["value"]
        self.assertEqual(gap, san_andres)
        self.assertEqual(self.by_id["pop_national_2025"]["year"], self.by_id["pop_national_nation_json_2025"]["year"])

    def test_years_come_from_data_where_available(self):
        self.assertEqual(self.by_id["airport_pax_eldorado"]["year"], 2025)
        self.assertEqual(self.by_id["internet_national"]["year"], 2026)
        self.assertEqual(self.by_id["students_national_2021"]["year"], 2021)
        self.assertEqual(self.by_id["crude_bpd_national"]["year"], 2025)
        self.assertEqual(self.by_id["coal_mines_tonnes"]["year"], 2025)
        self.assertEqual(self.by_id["va_national_2024"]["year"], 2024)
        self.assertEqual(self.by_id["ipm_bogota_2018"]["year"], 2018)


if __name__ == "__main__":
    unittest.main()
