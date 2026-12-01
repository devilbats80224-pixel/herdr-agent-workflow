from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

import re

import calculation_plan
import generic_analysis
from api_fastapi import app


class CalculationSourceTrace(TestCase):
    # Query result must identify original file positions, not cleaned-table indices.
    def test_quoted_csv_skips_malformed_and_invalid_rows_without_renumbering(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "trace.csv"
            p.write_text('部門,收入,成本,幣別\n"A\nLine",100,20,TWD\nshort,row\nA,200,80,TWD\nA,9,invalid,TWD\n', encoding="utf-8")
            t = generic_analysis.read(p)
        r = calculation_plan.compute(t, {"A": "收入", "B": "成本"}, "(SUM(A)-SUM(B))/SUM(A)",
                                     "", "幣別", True, trace=True)
        self.assertEqual(r["source_row_kind"], "csv_end_line")
        self.assertEqual(r["results"][0]["source_rows"], [3, 5])
        self.assertEqual(r["results"][0]["ratio"], "0.66666666666666666666666666666666666666666666666667")
        self.assertEqual(r["excluded"], {"invalid_numeric": 1, "missing_unit": 0, "malformed_rows": 1})

    def test_agent_web_and_exports_report_the_same_source_rows(self):
        with TestClient(app) as client:
            headers = {"X-Demo-Local": "1", "Content-Type": "application/octet-stream",
                       "X-Demo-Filename": "trace-calc.csv"}
            res = client.post("/analysis/file", headers=headers, content=b"group,value,unit\nM,7,kg\nwrong\nM,6,kg\nM,9,\n")
            self.assertEqual(res.status_code, 200, res.text)
            page = client.get("/agent/calc", params={"q": "value"})
            # Parse the table pin presented in the confirmation form, never generate it independently.
            pin = re.search(r'name="sheet_pin" value="([^"]+)"', page.text)
            self.assertIsNotNone(pin)
            params = {"q": "value", "run": "true", "sheet_pin": pin[1], "formula": "SUM(A)",
                      "group": "group", "unit": "unit"}
            exact = client.get("/agent/calc", params=params)
            self.assertEqual(exact.status_code, 200)
            self.assertIn("來源位置", exact.text)
            self.assertIn("trace-calc.csv", exact.text)
            self.assertIn("2、4", exact.text)
            out = client.get("/agent/calc", params={**params, "download": "true"}).json()
            self.assertEqual(out["results"][0]["source_rows"], [2, 4])
            self.assertEqual(out["results"][0]["ratio"], "13")
            html = client.get("/agent/calc", params={**params, "download": "true", "format": "html"})
            self.assertIn("2、4", html.text)
            summary = "無效數值 0 筆；缺單位 1 筆；無法讀取的列 1 筆。"
            self.assertIn(summary, exact.text)
            self.assertIn(summary, html.text)
            self.assertEqual(out["excluded"], {"invalid_numeric": 0, "missing_unit": 1, "malformed_rows": 1})

    def test_old_confirmation_cannot_switch_to_identical_data_with_a_different_filename(self):
        with TestClient(app) as client:
            headers = {"X-Demo-Local": "1", "Content-Type": "application/octet-stream"}
            data = b"group,value,unit\nM,7,kg\n"
            for name in ("first.csv", "second.csv"):
                uploaded = client.post("/analysis/file", headers={**headers, "X-Demo-Filename": name}, content=data)
                self.assertEqual(uploaded.status_code, 200, uploaded.text)
                if name == "first.csv":
                    form = client.get("/agent/calc", params={"q": "value"})
                    pin = re.search(r'name="sheet_pin" value="([^"]+)"', form.text)
                    self.assertIsNotNone(pin)
            params = {"run": "true", "sheet_pin": pin[1], "formula": "SUM(A)", "unit": "unit"}
            page = client.get("/agent/calc", params=params)
            self.assertNotIn('id="planned-output"', page.text, "Old confirmation must not calculate against another filename")
            for fmt in ("json", "html"):
                with self.subTest(format=fmt):
                    out = client.get("/agent/calc", params={**params, "download": "true", "format": fmt})
                    self.assertEqual(out.status_code, 422, "A stale download would show the wrong filename")
