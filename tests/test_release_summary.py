import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from string import punctuation
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = Path("workflows/agent-workflow-demo/release_summary.py")
REPORT_NAMES = ("release-summary.md", "release-summary.html")


class ReportHTML(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.text_chunks = []
        self.elements = []
        self.feed(source)
        self.close()

    def handle_data(self, data):
        self.text_chunks.append(data)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    @property
    def text(self):
        return " ".join(self.text_chunks)


class ReleaseSummaryCLI(unittest.TestCase):
    def invoke(self, workspace, source):
        input_path = workspace / "虛構發布.json"
        input_path.write_text(source, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(CLI), str(input_path), "--out-dir", str(workspace / "報告")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False,
        )

    def generate(self, payload):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            result = self.invoke(workspace, json.dumps(payload, ensure_ascii=True))
            self.assertEqual(result.returncode, 0, result.stderr)
            out_dir = workspace / "報告"
            self.assertEqual({path.name for path in out_dir.iterdir()}, set(REPORT_NAMES))
            markdown, page = (
                (out_dir / name).read_text(encoding="utf-8") for name in REPORT_NAMES
            )
        return markdown, page

    def assert_report_contents(self, payload, *, present, absent=()):
        markdown, page = self.generate(payload)
        for name, report in zip(REPORT_NAMES, (markdown, ReportHTML(page).text)):
            with self.subTest(report=name):
                for value in present:
                    self.assertIn(value, report)
                # Summary counters and help text mention all four states even
                # when no record has that status. Check only the evidence rows.
                headings = markdown.splitlines()
                md_rows = " ".join(line for line in headings if line.startswith("### #"))
                classes = {
                    attrs.get("class") for tag, attrs in ReportHTML(page).elements if tag == "li"
                }
                keys = {"通過":"pass", "失敗":"fail", "未驗證":"unverified", "待釐清":"clarify"}
                for value in absent:
                    if value in keys:
                        if name.endswith(".md"):
                            self.assertNotRegex(md_rows, rf"— \S+ {value}(?: ###|$)")
                        else:
                            self.assertNotIn(f"test s-{keys[value]}", classes)
                    else:
                        self.assertNotIn(value, report)

    def assert_input_error(self, result, diagnostic):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        self.assertRegex(result.stderr, diagnostic)

    def test_both_reports_include_release_content_and_evidence(self):
        self.assert_report_contents(
            {
                "version": "9.2.0",
                "changes": ["新增離線匯出"],
                "tests": [
                    {"name": "開啟摘要", "status": "pass", "evidence": "DEMO-101"},
                    {"name": "升級驗證", "status": "fail", "evidence": "DEMO-102"},
                ],
                "risks": ["升級仍待修正"],
                "next_steps": ["複查升級紀錄"],
            },
            present=(
                "9.2.0", "新增離線匯出", "開啟摘要", "通過", "DEMO-101",
                "升級驗證", "失敗", "DEMO-102", "升級仍待修正", "複查升級紀錄",
            ),
            absent=("未驗證", "待釐清"),
        )

    def test_missing_or_invalid_test_fields_are_unverified(self):
        valid_row = {"name": "手機列印", "status": "pass", "evidence": "DEMO-201"}
        for field, invalid_values in (
            ("name", (None, 23, " ")),
            ("status", (None, 23, "PASS")),
            ("evidence", (None, 23, " \t")),
        ):
            for value in invalid_values:
                with self.subTest(field=field, value=value):
                    row = {**valid_row, field: value}
                    self.assert_report_contents(
                        {"version": "9.2.0", "tests": [row]},
                        present=("未驗證",),
                        absent=("通過", "失敗", "待釐清"),
                    )
            with self.subTest(missing=field):
                row = {key: value for key, value in valid_row.items() if key != field}
                present = ("未驗證", "手機列印") if field != "name" else ("未驗證",)
                self.assert_report_contents(
                    {"version": "9.2.0", "tests": [row]},
                    present=present,
                    absent=("通過", "失敗", "待釐清"),
                )

    def assert_row(self, reports, number, state):
        markdown, page = reports
        keys = {"通過":"pass", "失敗":"fail", "未驗證":"unverified", "待釐清":"clarify"}
        self.assertRegex(markdown, rf"(?m)^### #{number} .* — \S+ {state}$")
        self.assertRegex(page, rf'<li class="test s-{keys[state]}"><h3><span class="num">#{number}</span>')

    def test_positive_rows_cannot_be_replaced_by_summary_labels(self):
        reports = self.generate({"version":"9.2.0", "tests":[
            {"name":"重複匯入", "status":"pass", "evidence":"DEMO-401"},
            {"name":"重複匯入", "status":"fail"}]})
        self.assert_row(reports, 1, "通過")
        self.assert_row(reports, 2, "未驗證")

    def test_exact_name_distinguishes_case_and_spacing(self):
        reports = self.generate({"version":"9.2.0", "tests":[
            {"name":"Login", "status":"pass", "evidence":"E-1"},
            {"name":"login", "status":"fail", "evidence":"E-2"},
            {"name":"Login ", "status":"fail", "evidence":"E-3"}]})
        for number, state in ((1,"通過"), (2,"失敗"), (3,"失敗")):
            self.assert_row(reports, number, state)

    def test_markdown_multiline_fields_do_not_change_structure(self):
        markdown, page = self.generate({"version":"版本\n行二", "changes":["---","內文\n==="],
            "tests":[{"name":"測項\n行二","status":"pass","evidence":"E-1"}]})
        self.assert_row((markdown, page), 1, "通過")
        self.assertIn("# 發布交接摘要：版本 行二", markdown)
        self.assertIn("- \\---", markdown)
        self.assertIn("內文 ", markdown)
        self.assertNotRegex(markdown, r"(?m)^\s*[-=]{3,}$")

    def test_three_same_name_rows_only_point_to_opposite_results(self):
        markdown, page = self.generate({"version":"1", "tests":[
            {"name":"Smoke","status":"pass","evidence":"E-1"},
            {"name":"Smoke","status":"pass","evidence":"E-2"},
            {"name":"Smoke","status":"fail","evidence":"E-3"}]})
        for number in (1, 2, 3):
            self.assert_row((markdown, page), number, "待釐清")
        self.assertEqual(markdown.count("與 #3 同名"), 2)
        self.assertIn("與 #1、#2 同名", markdown)
        for value in ("E-1", "E-2", "E-3"):
            self.assertIn(value, markdown)
            self.assertIn(value, page)

    def test_blank_optional_text_does_not_invalidate_document(self):
        self.assert_report_contents({"version":"1", "changes":[" ", "真實變更"]},
                                    present=("真實變更",))

    def test_invalid_unicode_is_a_readable_input_error(self):
        with TemporaryDirectory() as directory:
            p = Path(directory)
            result = self.invoke(p, r'{"version":"\ud800"}')
            self.assert_input_error(result, r"UTF-8|Unicode")
            self.assertFalse((p / "報告").exists())

    def test_invalid_unicode_in_one_test_does_not_hide_other_evidence(self):
        for field in ("name", "evidence", "status"):
            with self.subTest(field=field):
                invalid = {"name":"甲", "evidence":"E-1", "status":"pass", field:chr(0xd800)}
                reports = self.generate({"version":"1", "tests":[invalid,
                    {"name":"乙", "evidence":"E-2", "status":"pass"}]})
                self.assert_row(reports, 1, "未驗證")
                self.assert_row(reports, 2, "通過")

    def test_standalone_ordered_list_marker_remains_text(self):
        markdown, page = self.generate({"version":"1", "changes":["1.", "2. 次要"]})
        self.assertIn("- 1\\.", markdown)
        self.assertIn("- 2\\. 次要", markdown)
        self.assertIn("1.", ReportHTML(page).text)

    def test_same_name_conflict_preserves_both_evidence_ids(self):
        rows = [
            {"name": "重複匯入", "status": "pass", "evidence": "DEMO-301"},
            {"name": "重複匯入", "status": "fail", "evidence": "DEMO-302"},
        ]
        for order in (rows, list(reversed(rows))):
            with self.subTest(first_status=order[0]["status"]):
                markdown, page = self.generate({"version": "9.2.0", "tests": order})
                for name, report in zip(REPORT_NAMES, (markdown, ReportHTML(page).text)):
                    with self.subTest(report=name):
                        for value in ("重複匯入", "待釐清", "DEMO-301", "DEMO-302"):
                            self.assertIn(value, report)
                        self.assertIn("本項宣告：pass", report)
                        self.assertIn("本項宣告：fail", report)
                self.assertEqual(sum("待釐清" in line for line in markdown.splitlines()
                                     if line.startswith("### #")), 2)
                self.assertEqual(sum((tag, attrs.get("class")) == ("li", "test s-clarify")
                                     for tag, attrs in ReportHTML(page).elements), 2)

    def test_unnumbered_result_does_not_create_conflict(self):
        self.assert_report_contents(
            {
                "version": "9.2.0",
                "tests": [
                    {"name": "重複匯入", "status": "pass", "evidence": "DEMO-401"},
                    {"name": "重複匯入", "status": "fail"},
                ],
            },
            present=("重複匯入", "通過", "DEMO-401", "未驗證"),
            absent=("待釐清", "失敗"),
        )

    def test_omitted_arrays_and_explicit_empty_arrays_are_accepted(self):
        explicit = {"version": "9.2.0", "changes": [], "tests": [], "risks": [], "next_steps": []}
        for payload in (explicit, {"version": "9.2.0"}, {"version": "9.2.0", "tests": []}):
            with self.subTest(payload=payload):
                self.assert_report_contents(
                    payload, present=("9.2.0",), absent=("通過", "失敗", "未驗證", "待釐清")
                )

    def test_special_characters_remain_plain_text_in_offline_reports(self):
        literal = r"正常文字 & <em>標記</em> **星號** [文件](https://example.invalid/demo) \路徑"
        markdown, page = self.generate({
            "version": "9.2.0",
            "changes": [literal],
            "tests": [{"name": "符號 <品項>", "status": "pass", "evidence": "DEMO&501"}],
        })
        for token in ("<em>標記</em>", "**星號**", "[文件](https://example.invalid/demo)"):
            self.assertNotIn(token, markdown)
        without_escapes = re.sub(rf"\\([{re.escape(punctuation)}])", r"\1", markdown)
        self.assertIn(literal, html.unescape(without_escapes))
        self.assertIn("符號 <品項>", html.unescape(without_escapes))
        self.assertIn("DEMO&501", html.unescape(without_escapes))

        parsed = ReportHTML(page)
        self.assertIn(literal, parsed.text)
        self.assertIn("符號 <品項>", parsed.text)
        self.assertIn("DEMO&501", parsed.text)
        self.assertNotIn("<em>標記</em>", page)
        self.assertIn("html", {tag for tag, _ in parsed.elements})
        self.assertIn("body", {tag for tag, _ in parsed.elements})
        for tag, attrs in parsed.elements:
            self.assertNotIn(tag, {"base", "iframe", "link", "script"})
            for attribute in ("href", "src", "srcset", "poster", "action", "data"):
                if attribute in attrs:
                    self.assertTrue((attrs[attribute] or "").startswith(("#", "data:")), attrs)
        self.assertNotRegex(page, r"(?i)@import|url\(\s*['\"]?\s*(?:https?:)?//")

    def test_blank_or_malformed_json_writes_no_reports(self):
        for source in ("", " \t\n", '{"version": "9.2.0",'):
            with self.subTest(source=source), TemporaryDirectory() as directory:
                workspace = Path(directory)
                result = self.invoke(workspace, source)
                self.assert_input_error(result, r"(?i)JSON|空白|空檔|empty|blank")
                for name in REPORT_NAMES:
                    self.assertFalse((workspace / "報告" / name).exists())

    def test_invalid_input_structure_writes_no_reports(self):
        for payload, diagnostic in (
            ([], r"(?i)物件|object|結構|structure"),
            ({}, "version|版本"),
            ({"version": " "}, "version|版本"),
            ({"version": 9}, "version|版本"),
            ({"version": "9.2.0", "changes": "異常"}, "changes|變更"),
            ({"version": "9.2.0", "risks": [1]}, "risks|風險"),
            ({"version": "9.2.0", "next_steps": None}, "next_steps|下一步"),
            ({"version": "9.2.0", "tests": None}, "tests|測試"),
            ({"version": "9.2.0", "tests": {}}, "tests|測試"),
            ({"version": "9.2.0", "tests": ["異常"]}, "tests|測試"),
        ):
            with self.subTest(payload=payload), TemporaryDirectory() as directory:
                workspace = Path(directory)
                self.assert_input_error(self.invoke(workspace, json.dumps(payload)), diagnostic)
                for name in REPORT_NAMES:
                    self.assertFalse((workspace / "報告" / name).exists())

    def test_invalid_input_preserves_existing_reports(self):
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            out_dir = workspace / "報告"
            out_dir.mkdir()
            originals = {name: f"既有 {name}\n".encode("utf-8") for name in REPORT_NAMES}
            for name, content in originals.items():
                (out_dir / name).write_bytes(content)
            self.assert_input_error(self.invoke(workspace, '{"version":'), r"(?i)JSON|格式")
            for name, content in originals.items():
                self.assertEqual((out_dir / name).read_bytes(), content)


if __name__ == "__main__":
    unittest.main()
