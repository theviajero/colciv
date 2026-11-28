"""DANE population projections by municipality, sex and single year of age (post-Censo 2018)."""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET

from ..core.source import Source, SourceInfo
from ._resource_util import _sheet_path, num
from .dane import DANE_LICENSE, mpio

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
YEAR = 2025
# Age groups of the City View's "Generations" row.
GROUPS = {"child": (0, 17), "young": (18, 34), "midlife": (35, 64), "elder": (65, 200)}


def _col(ref: str) -> str:
    return re.match(r"[A-Z]+", ref).group()  # type: ignore[union-attr]


class DaneAges(Source):
    URL = "https://www.dane.gov.co/files/censo2018/proyecciones-de-poblacion/Municipal/PPED-AreaSexoEdadMun-2018-2042_VP.xlsx"
    FILE = "PPED-AreaSexoEdadMun-2018-2042_VP.xlsx"
    info = SourceInfo(
        id="dane_ages",
        title="Population projections by municipality, area, sex and age, 2018–2042",
        publisher="DANE",
        homepage="https://www.dane.gov.co/index.php/estadisticas-por-tema/demografia-y-poblacion/proyecciones-de-poblacion",
        license=DANE_LICENSE,
        description=f"DANE's projected population of every municipality by sex and single year of age (CNPV 2018 base). "
        f"The City View's Generations row uses {YEAR}, all areas, both sexes.",
        used_for=["City View: Generations (residents by age)", "Median age of cities"],
    )

    def fetch(self, force=False):
        self.download(self.URL, self.FILE, force=force, expect_binary=True)

    def process(self):
        """Stream the big sheet: keep only YEAR, area 'Total', and sum both sexes per single year of age."""
        path = self.raw_dir / self.FILE
        out: dict[str, list[int]] = {}
        with zipfile.ZipFile(path) as z:
            shared = [("".join(t.text or "" for t in si.iter(_M + "t")))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(_M + "si")]
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            names = [s.get("name") for s in wb.iter(_M + "sheet")]
            sheet = next((n for n in names if "Edad" in (n or "") or "Mun" in (n or "")), names[-1])
            header = None
            ages = {}
            with z.open(_sheet_path(z, sheet)) as f:
                for _, el in ET.iterparse(f):
                    if el.tag != _M + "row":
                        continue
                    row = {}
                    for c in el.iter(_M + "c"):
                        v = c.find(_M + "v")
                        t = c.get("t")
                        val = shared[int(v.text)] if t == "s" and v is not None and v.text else (v.text if v is not None else "")
                        row[_col(c.get("r"))] = (val or "").strip()
                    el.clear()
                    if header is None:
                        if "MPIO" in row.values():
                            header = {col: name for col, name in row.items()}
                            ages: dict[str, int] = {}
                        continue
                    if not ages:
                        # The second header row names the age columns: "Hombres 0 años", "Mujeres 100 años y más"…
                        for col, name in row.items():
                            m = re.match(r"(?i)(hombres|mujeres)\s+(\d+)", name)
                            if m:
                                ages[col] = int(m.group(2))
                        if not ages:
                            raise ValueError(f"no age columns under the header: {list(row.values())[:12]}")
                        continue
                    rec = {header.get(k, k): v for k, v in row.items()}
                    if str(num(rec.get("AÑO")) or "").split(".")[0] != str(YEAR):
                        continue
                    if not (rec.get("ÁREA GEOGRÁFICA") or "").lower().startswith("total"):
                        continue
                    code = mpio(rec.get("MPIO"))
                    if not code:
                        continue
                    by_age = out.setdefault(code, [0] * 101)
                    for col, age in ages.items():
                        by_age[min(age, 100)] += int(num(row.get(col)) or 0)
        print(f"    {len(out)} municipalities, {YEAR}, sheet {sheet!r}")
        return {"vintage": f"DANE population projections by age, {YEAR}", "_files": [self.FILE], "year": YEAR,
                "ages": out}
