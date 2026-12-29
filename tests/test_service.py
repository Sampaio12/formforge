import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from formforge.errors import (
    ConflictError, ImportValidationError, NotFoundError, ResponseValidationError,
)
from formforge.service import FormService
from tests.helpers import make_form, valid_response

FIXED = datetime(2026, 12, 28, 12, 0, 0, tzinfo=timezone.utc)


class TestService(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.service = FormService(Path(self.tmp.name) / "store.json",
                                   clock=lambda: FIXED)
        self.service.create_form(make_form())

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_get_form(self):
        self.assertEqual(self.service.get_form("survey").title, "Survey")

    def test_create_duplicate_form_conflict(self):
        with self.assertRaises(ConflictError):
            self.service.create_form(make_form())

    def test_list_forms(self):
        self.service.create_form(make_form(id="other"))
        self.assertEqual([f.id for f in self.service.list_forms()], ["survey", "other"])

    def test_list_forms_empty(self):
        service = FormService(Path(self.tmp.name) / "fresh.json")
        self.assertEqual(service.list_forms(), [])

    def test_get_missing_form(self):
        with self.assertRaises(NotFoundError):
            self.service.get_form("nope")

    def test_submit_assigns_sequential_ids_and_timestamp(self):
        first = self.service.submit_response("survey", valid_response())
        second = self.service.submit_response("survey", valid_response())
        self.assertEqual(first["id"], "resp-000001")
        self.assertEqual(second["id"], "resp-000002")
        self.assertEqual(first["submitted_at"], "2026-12-28T12:00:00Z")

    def test_submit_invalid_raises_with_all_errors(self):
        with self.assertRaises(ResponseValidationError) as ctx:
            self.service.submit_response("survey", {})
        fields = {f for f, _ in ctx.exception.errors}
        self.assertEqual(fields, {"name", "email"})

    def test_submit_to_missing_form(self):
        with self.assertRaises(NotFoundError):
            self.service.submit_response("nope", valid_response())

    def test_failed_submit_does_not_consume_sequence(self):
        with self.assertRaises(ResponseValidationError):
            self.service.submit_response("survey", {})
        record = self.service.submit_response("survey", valid_response())
        self.assertEqual(record["id"], "resp-000001")

    def test_list_responses_pagination(self):
        for _ in range(5):
            self.service.submit_response("survey", valid_response())
        self.assertEqual(len(self.service.list_responses("survey")), 5)
        page = self.service.list_responses("survey", limit=2, offset=2)
        self.assertEqual([r["id"] for r in page], ["resp-000003", "resp-000004"])
        self.assertEqual(self.service.list_responses("survey", offset=99), [])

    def test_list_responses_negative_offset(self):
        with self.assertRaises(ConflictError):
            self.service.list_responses("survey", offset=-1)

    def test_get_and_delete_response(self):
        record = self.service.submit_response("survey", valid_response())
        self.assertEqual(self.service.get_response(record["id"])["id"], record["id"])
        self.service.delete_response(record["id"])
        with self.assertRaises(NotFoundError):
            self.service.get_response(record["id"])

    def test_delete_missing_response(self):
        with self.assertRaises(NotFoundError):
            self.service.delete_response("resp-999999")

    def test_delete_form_blocked_with_responses(self):
        self.service.submit_response("survey", valid_response())
        with self.assertRaises(ConflictError):
            self.service.delete_form("survey")

    def test_delete_form_force_removes_responses(self):
        record = self.service.submit_response("survey", valid_response())
        self.service.delete_form("survey", force=True)
        self.assertEqual(self.service.list_forms(), [])
        with self.assertRaises(NotFoundError):
            self.service.get_response(record["id"])

    def test_delete_form_without_responses(self):
        self.service.delete_form("survey")
        self.assertEqual(self.service.list_forms(), [])

    def test_delete_missing_form(self):
        with self.assertRaises(NotFoundError):
            self.service.delete_form("nope")

    def test_update_title_without_responses(self):
        form = self.service.update_form("survey", {"title": "New Title"})
        self.assertEqual(form.title, "New Title")

    def test_update_fields_without_responses(self):
        data = make_form()
        data["fields"] = data["fields"][:2]
        form = self.service.update_form("survey", {"fields": data["fields"]})
        self.assertEqual(len(form.fields), 2)

    def test_update_title_with_responses_allowed(self):
        self.service.submit_response("survey", valid_response())
        form = self.service.update_form("survey", {"title": "Renamed", "description": "D2"})
        self.assertEqual(form.title, "Renamed")
        self.assertEqual(form.description, "D2")

    def test_update_fields_with_responses_blocked(self):
        self.service.submit_response("survey", valid_response())
        data = make_form()
        data["fields"] = data["fields"][:2]
        with self.assertRaises(ConflictError):
            self.service.update_form("survey", {"fields": data["fields"]})

    def test_update_same_fields_with_responses_ok(self):
        self.service.submit_response("survey", valid_response())
        form = self.service.update_form(
            "survey", {"fields": make_form()["fields"], "title": "Same fields"})
        self.assertEqual(form.title, "Same fields")

    def test_update_missing_form(self):
        with self.assertRaises(NotFoundError):
            self.service.update_form("nope", {"title": "X"})

    def test_update_invalid_title_rejected(self):
        with self.assertRaises(Exception):
            self.service.update_form("survey", {"title": ""})

    def test_import_all_valid(self):
        created = self.service.import_responses(
            "survey", [valid_response(), valid_response(name="Bob")])
        self.assertEqual([r["id"] for r in created], ["resp-000001", "resp-000002"])

    def test_import_atomic_on_error(self):
        with self.assertRaises(ImportValidationError) as ctx:
            self.service.import_responses(
                "survey", [valid_response(), {"name": "X"}, valid_response()])
        self.assertIn(1, ctx.exception.errors_by_index)
        self.assertEqual(self.service.list_responses("survey"), [])

    def test_import_empty_list(self):
        self.assertEqual(self.service.import_responses("survey", []), [])

    def test_import_non_list(self):
        with self.assertRaises(ImportValidationError):
            self.service.import_responses("survey", {"name": "Ana"})

    def test_persistence_across_instances(self):
        self.service.submit_response("survey", valid_response())
        other = FormService(Path(self.tmp.name) / "store.json")
        self.assertEqual(len(other.list_responses("survey")), 1)
        record = other.submit_response("survey", valid_response())
        self.assertEqual(record["id"], "resp-000002")


if __name__ == "__main__":
    unittest.main()
