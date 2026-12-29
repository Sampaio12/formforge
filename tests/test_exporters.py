import csv
import io
import json
import unittest

from formforge.exporters import (
    export_csv, export_html, export_json, export_markdown, protect_cell,
)
from formforge.schema import Form
from tests.helpers import make_form, valid_response


def wrap(data_list):
    return [{"id": f"resp-{i:06d}", "form_id": "survey",
             "submitted_at": "2026-01-01T00:00:00Z", "data": d}
            for i, d in enumerate(data_list, 1)]


class TestExporters(unittest.TestCase):
    def setUp(self):
        self.form = Form.from_dict(make_form())
        self.responses = wrap([valid_response(), valid_response(name="Bob", tags=["c"])])

    def test_csv_header_and_rows(self):
        rows = list(csv.reader(io.StringIO(export_csv(self.form, self.responses))))
        self.assertEqual(rows[0][:2], ["id", "submitted_at"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][2], "Ana")

    def test_csv_multichoice_joined(self):
        text = export_csv(self.form, self.responses)
        self.assertIn("a; b", text)

    def test_csv_boolean_rendered(self):
        rows = list(csv.reader(io.StringIO(export_csv(self.form, self.responses))))
        idx = rows[0].index("ok")
        self.assertEqual(rows[1][idx], "true")

    def test_csv_formula_injection_protected(self):
        for payload in ("=2+5", "+2+5", "-2+5", "@SUM(A1)", "\t=x", "\r=x"):
            self.assertTrue(protect_cell(payload).startswith("'"), repr(payload))
        rows = wrap([valid_response(name="=cmd")])
        text = export_csv(self.form, rows)
        self.assertIn("'=cmd", text)

    def test_csv_normal_cells_untouched(self):
        self.assertEqual(protect_cell("hello"), "hello")
        self.assertEqual(protect_cell(""), "")

    def test_json_export(self):
        payload = json.loads(export_json(self.form, self.responses))
        self.assertEqual(payload["form_id"], "survey")
        self.assertEqual(len(payload["responses"]), 2)

    def test_markdown_report(self):
        md = export_markdown(self.form, self.responses)
        self.assertIn("# Survey", md)
        self.assertIn("Responses: 2", md)
        self.assertIn("resp-000001", md)

    def test_markdown_escapes_html(self):
        form = Form.from_dict(make_form(title="<script>alert(1)</script>"))
        md = export_markdown(form, self.responses)
        self.assertNotIn("<script>", md)
        self.assertIn("&lt;script&gt;", md)

    def test_html_report_standalone_and_escaped(self):
        form = Form.from_dict(make_form(title="<b>Bold</b>"))
        rows = wrap([valid_response(name="<img src=x>")])
        page = export_html(form, rows)
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertNotIn("<b>Bold</b>", page)
        self.assertIn("&lt;b&gt;", page)
        self.assertNotIn("<img src=x>", page)
        self.assertIn("&lt;img", page)

    def test_html_contains_stats(self):
        page = export_html(self.form, self.responses)
        self.assertIn("Responses: 2", page)

    def test_exports_with_no_responses(self):
        self.assertIn("Responses: 0", export_markdown(self.form, []))
        rows = list(csv.reader(io.StringIO(export_csv(self.form, []))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(export_json(self.form, []))["responses"], [])


if __name__ == "__main__":
    unittest.main()
