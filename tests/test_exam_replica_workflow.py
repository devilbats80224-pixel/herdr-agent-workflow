import re
from contextlib import ExitStack
from html import unescape
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from api_fastapi import app


class ExamReplicaWorkflow(TestCase):
    def test_mixed_upload_through_cited_lookup_and_confirmed_calculation(self):
        headers = {"X-Demo-Local": "1", "Content-Type": "application/octet-stream"}
        document = "lunar-ceramics-protocol.txt"
        table = "lunar-ceramics-ledger.csv"
        decoy = "tidal-ceramics-protocol.txt"
        quote = "GLAZE-6842 uses amber mica. Review this ledger with 各窯室毛利率."
        ledger = (
            "窯室,燒製收入,燒製成本,幣別\n"
            "月灣,80,20,TWD\n"
            "月灣,320,220,TWD\n"
            "月灣,50,15,USD\n"
            "月灣,900,unreadable,TWD\n"
        ).encode()

        # Keep incidental model-readiness checks away from local credentials and providers.
        with (
            patch("model_settings.load", return_value={"chat_url": "", "chat_model": ""}),
            patch("model_settings.local_load", return_value={"chat": "off", "embedding": "character"}),
            patch("local_models.available", return_value=False),
            patch("local_models.provider_configured", return_value=False),
            TestClient(app) as client,
            ExitStack() as uploads,
        ):
            uploads.callback(client.delete, "/workspace/uploads?scope=workspace", headers=headers)
            workspace = client.get("/workspace")
            self.assertEqual(workspace.status_code, 200)
            self.assertRegex(workspace.text, r'<input\b[^>]*id="workspace-upload-file"[^>]*\bmultiple\b')

            # The workspace sends one request per selected file, using the same session.
            for path, name, content, status in (
                ("/knowledge/files", document, f"Lunar ceramics protocol\n{quote}\n".encode(), "indexed"),
                ("/analysis/file", table, ledger, "ready"),
                ("/knowledge/files", decoy, b"GLAZE-6843 uses slate mica.\n", "indexed"),
            ):
                with self.subTest(upload=name):
                    response = client.post(path, headers={**headers, "X-Demo-Filename": name}, content=content)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()["status"], status)

            workspace = client.get("/workspace")
            self.assertEqual(workspace.status_code, 200)
            self.assertIn("已就緒 · 3 份", workspace.text)
            for name in (document, table, decoy):
                self.assertIn(f"<b>{name}</b>", workspace.text)

            response = client.get("/api/workspace/query", params={
                "q": "GLAZE-6842", "source": "local", "model": "bm25",
            })
            self.assertEqual(response.status_code, 200, response.text)
            lookup = response.json()
            self.assertEqual(lookup["status"], "answer")
            self.assertEqual(lookup["answer"], quote)
            self.assertEqual(lookup["evidence"], [f"{document} · 第 1–2 行 · {quote}"])
            self.assertEqual(
                [(hit["source"], hit["start_line"], hit["end_line"], hit["quote"]) for hit in lookup["result"]],
                [(document, 1, 2, quote)],
            )

            # Submit the question named in the cited protocol through the Agent page.
            question = "各窯室毛利率"
            plan = client.get("/agent", params={"q": question, "source": "local"})
            self.assertEqual(plan.status_code, 200, plan.text)
            self.assertEqual([response.status_code for response in plan.history], [303])
            self.assertEqual(plan.url.path, "/agent/calc")
            self.assertNotIn('id="planned-output"', plan.text)
            self.assertIn(f"最近上傳的表格：{table}", plan.text)
            form = re.search(r'<form action="(/agent/calc)#planned-output">(.*?)</form>', plan.text, re.S)
            self.assertIsNotNone(form, "The plan did not present a confirmation form")
            pin = re.search(r'name="sheet_pin" value="([^"]+)"', form[2])
            formula = "(SUM(A)-SUM(B))/SUM(A)"
            self.assertIsNotNone(pin, "The confirmation form did not bind its source table")
            self.assertIn(f'name="formula" value="{formula}"', form[2])
            self.assertRegex(form[2], r'<select name="group">(?:(?!</select>).)*<option value="窯室" selected>')
            self.assertRegex(form[2], r'<select name="unit">(?:(?!</select>).)*<option value="幣別" selected>')
            self.assertIn('name="percent" value="true" checked', form[2])
            self.assertIn('type="hidden" name="run" value="true"', form[2])

            calculated = client.get(form[1], params={
                "q": question, "planner": "rules", "sheet_pin": pin[1], "run": "true",
                "formula": formula, "group": "窯室", "unit": "幣別", "percent": "true",
            })
            self.assertEqual(calculated.status_code, 200, calculated.text)
            self.assertIn('id="planned-output"', calculated.text)
            self.assertIn("<td>40.00%</td>", calculated.text)
            self.assertIn("<td>70.00%</td>", calculated.text)

            link = re.search(r'<a\b[^>]*href="(/agent/calc\?[^"]+)">下載 JSON</a>', calculated.text)
            self.assertIsNotNone(link, "The calculation did not publish a JSON download link")
            download = client.get(unescape(link[1]))
            self.assertEqual(download.status_code, 200, download.text)
            self.assertEqual(download.headers["content-disposition"], 'attachment; filename="calculation-result.json"')
            result = download.json()
            # The export identifies the file and aggregates. Row/cell provenance is unverified.
            self.assertEqual(result["source"], table)
            self.assertEqual(result["formula"], formula)
            self.assertEqual(result["columns"], {"A": "燒製收入", "B": "燒製成本"})
            self.assertEqual((result["group"], result["unit"], result["percent"]), ("窯室", "幣別", True))
            self.assertEqual(result["excluded"], {"invalid_numeric": 1, "missing_unit": 0, "malformed_rows": 0})
            # From the fixture: TWD (400 - 240) / 400; USD (50 - 15) / 50.
            self.assertCountEqual(
                [(row["group"], row["unit"], row["count"], row["ratio"], row["aggregates"])
                 for row in result["results"]],
                [
                    ("月灣", "TWD", 2, "0.4", {"SUM(A)": "400", "SUM(B)": "240"}),
                    ("月灣", "USD", 1, "0.7", {"SUM(A)": "50", "SUM(B)": "15"}),
                ],
            )
