import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from formforge.cli import main
from tests.helpers import make_form, valid_response


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = str(Path(self.tmp.name) / "store.json")
        self.form_file = Path(self.tmp.name) / "form.json"
        self.form_file.write_text(json.dumps(make_form()), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err):
            code = main(["--store", self.store, *args], out=out)
        return code, out.getvalue(), err.getvalue()

    def create(self):
        code, out, _ = self.run_cli("form-create", str(self.form_file))
        self.assertEqual(code, 0, out)

    def test_init_creates_store(self):
        code, out, _ = self.run_cli("init")
        self.assertEqual(code, 0)
        self.assertTrue(Path(self.store).exists())

    def test_init_twice_ok(self):
        self.run_cli("init")
        code, out, _ = self.run_cli("init")
        self.assertEqual(code, 0)
        self.assertIn("already exists", out)

    def test_form_create_and_list(self):
        self.create()
        code, out, _ = self.run_cli("form-list")
        self.assertEqual(code, 0)
        self.assertIn("survey", out)

    def test_form_list_empty(self):
        code, out, _ = self.run_cli("form-list")
        self.assertEqual(code, 0)
        self.assertIn("No forms.", out)

    def test_form_show(self):
        self.create()
        code, out, _ = self.run_cli("form-show", "survey")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["id"], "survey")

    def test_form_show_missing_is_domain_error(self):
        code, _, err = self.run_cli("form-show", "nope")
        self.assertEqual(code, 1)
        self.assertIn("error:", err)
        self.assertNotIn("Traceback", err)

    def test_respond_with_data_and_list(self):
        self.create()
        code, out, _ = self.run_cli("respond", "survey", "--data", json.dumps(valid_response()))
        self.assertEqual(code, 0)
        self.assertIn("resp-000001", out)
        code, out, _ = self.run_cli("response-list", "survey")
        self.assertIn("resp-000001", out)

    def test_respond_invalid_is_domain_error(self):
        self.create()
        code, _, err = self.run_cli("respond", "survey", "--data", "{}")
        self.assertEqual(code, 1)
        self.assertIn("is required", err)

    def test_respond_from_file(self):
        self.create()
        resp_file = Path(self.tmp.name) / "resp.json"
        resp_file.write_text(json.dumps(valid_response()), encoding="utf-8")
        code, out, _ = self.run_cli("respond", "survey", str(resp_file))
        self.assertEqual(code, 0)
        self.assertIn("resp-000001", out)

    def test_respond_import_file(self):
        self.create()
        imp = Path(self.tmp.name) / "import.json"
        imp.write_text(json.dumps([valid_response(), valid_response()]), encoding="utf-8")
        code, out, _ = self.run_cli("respond", "survey", "--import-file", str(imp))
        self.assertEqual(code, 0)
        self.assertIn("Imported 2", out)

    def test_response_show_and_delete(self):
        self.create()
        self.run_cli("respond", "survey", "--data", json.dumps(valid_response()))
        code, out, _ = self.run_cli("response-show", "resp-000001")
        self.assertEqual(json.loads(out)["id"], "resp-000001")
        code, _, _ = self.run_cli("response-delete", "resp-000001")
        self.assertEqual(code, 0)
        code, _, _ = self.run_cli("response-show", "resp-000001")
        self.assertEqual(code, 1)

    def test_stats_command(self):
        self.create()
        self.run_cli("respond", "survey", "--data", json.dumps(valid_response()))
        code, out, _ = self.run_cli("stats", "survey")
        self.assertEqual(code, 0)
        self.assertIn("Responses: 1", out)

    def test_export_csv_to_file(self):
        self.create()
        self.run_cli("respond", "survey", "--data", json.dumps(valid_response()))
        target = Path(self.tmp.name) / "out.csv"
        code, _, _ = self.run_cli("export", "survey", "csv", "-o", str(target))
        self.assertEqual(code, 0)
        self.assertIn("resp-000001", target.read_text(encoding="utf-8"))

    def test_export_html_stdout(self):
        self.create()
        code, out, _ = self.run_cli("export", "survey", "html")
        self.assertEqual(code, 0)
        self.assertIn("<!DOCTYPE html>", out)

    def test_form_delete_blocked_then_forced(self):
        self.create()
        self.run_cli("respond", "survey", "--data", json.dumps(valid_response()))
        code, _, err = self.run_cli("form-delete", "survey")
        self.assertEqual(code, 1)
        code, _, _ = self.run_cli("form-delete", "survey", "--force")
        self.assertEqual(code, 0)

    def test_missing_input_file_is_domain_error(self):
        code, _, err = self.run_cli("form-create", str(Path(self.tmp.name) / "nope.json"))
        self.assertEqual(code, 1)
        self.assertIn("error:", err)

    def test_demo_runs(self):
        code, out, _ = self.run_cli("demo")
        self.assertEqual(code, 0)
        self.assertIn("customer_satisfaction", out)
        self.assertIn("Responses: 6", out)
        self.assertIn("CSV export:", out)

    def test_usage_error_exit_code(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                main(["--store", self.store, "bogus-command"], out=io.StringIO())
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
