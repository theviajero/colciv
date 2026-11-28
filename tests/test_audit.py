"""pipeline.audit on the real web/data: every source has a figure, the named figures mean what they say."""

import unittest
from pathlib import Path

from pipeline.audit import NO_FIELD, ours_figures

WEB = Path(__file__).resolve().parents[1] / "web" / "data"
NAMED = ["pop_national_2025", "pop_bogota_2025", "municipalities_count", "departments_count", "va_national_2024",
         "ipm_bogota_2018", "crude_bpd_national", "plants_mw_total", "airport_pax_eldorado", "ports_tonnes_total",
         "runap_pnn_count", "unesco_count", "highest_hex_m"]


class OursFiguresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import json

        cls.figs = ours_figures(WEB)
        cls.by_id = {f["id"]: f for f in cls.figs}
        cls.sources = [s["id"] for s in json.loads((WEB / "sources.json").read_text(encoding="utf-8"))]

    def test_ours_figures_cover_every_source(self):
        ids = [f["id"] for f in self.figs]
        self.assertEqual(len(ids), len(set(ids)), "figure ids must be unique")
        for f in self.figs:
            self.assertEqual(set(f), {"id", "source", "label", "value", "unit", "year"})
            self.assertTrue(f["label"], f["id"])
            if f["value"] is None:
                self.assertIn(f["id"], NO_FIELD, f"{f['id']} is null but not listed as having no field")
            else:
                self.assertIsInstance(f["value"], (int, float), f["id"])
                self.assertNotIsInstance(f["value"], bool, f["id"])
        for sid in self.sources:
            self.assertTrue([f for f in self.figs if f["source"] == sid], f"no figure for source {sid}")

    def test_named_figures_exist(self):
        for fid in NAMED:
            self.assertIn(fid, self.by_id)
            self.assertIsNotNone(self.by_id[fid]["value"], fid)

    def test_population_includes_san_andres_and_matches_nation_minus_88(self):
        total = self.by_id["pop_national_2025"]["value"]
        self.assertIn("incl. San Andrés", self.by_id["pop_national_2025"]["label"])
        # nation.json (which excludes 88) plus the two San Andrés municipalities (57,118 + 6,320)
        self.assertEqual(total - self.by_id["pop_national_nation_json_2025"]["value"], 57118 + 6320)

    def test_counts_and_units(self):
        self.assertEqual(self.by_id["municipalities_count"]["value"], 1120)
        self.assertEqual(self.by_id["departments_count"]["value"], 32)
        self.assertEqual(self.by_id["pop_bogota_2025"]["year"], 2025)
        self.assertEqual(self.by_id["ipm_bogota_2018"]["year"], 2018)
        self.assertEqual(self.by_id["va_national_2024"]["unit"], "COP")
        self.assertEqual(self.by_id["airport_pax_eldorado"]["value"], 19162537)


if __name__ == "__main__":
    unittest.main()
