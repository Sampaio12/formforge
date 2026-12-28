import unittest

from formforge.errors import SchemaError
from formforge.schema import Field, Form
from tests.helpers import make_form


class TestFormSchema(unittest.TestCase):
    def test_valid_form(self):
        form = Form.from_dict(make_form())
        self.assertEqual(form.id, "survey")
        self.assertEqual(len(form.fields), 10)

    def test_roundtrip(self):
        form = Form.from_dict(make_form())
        self.assertEqual(Form.from_dict(form.to_dict()).to_dict(), form.to_dict())

    def test_defaults(self):
        form = Form.from_dict({"id": "f1", "title": "T",
                               "fields": [{"id": "a", "label": "A", "type": "text"}]})
        self.assertEqual(form.description, "")
        self.assertEqual(form.version, 1)
        self.assertFalse(form.fields[0].required)

    def test_rating_default_scale(self):
        field = Field.from_dict({"id": "r", "label": "R", "type": "rating"})
        self.assertEqual(field.scale, 5)

    def test_not_a_dict(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(["nope"])

    def test_unknown_form_key(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(extra=1))

    def test_unknown_field_key(self):
        data = make_form()
        data["fields"][0]["bogus"] = 1
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_bad_form_id_uppercase(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(id="Survey"))

    def test_bad_form_id_starts_with_digit(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(id="1survey"))

    def test_bad_field_id(self):
        data = make_form()
        data["fields"][0]["id"] = "Name"
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_empty_title(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(title="  "))

    def test_title_wrong_type(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(title=42))

    def test_description_wrong_type(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(description=3))

    def test_version_zero(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(version=0))

    def test_version_bool(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(version=True))

    def test_no_fields(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(fields=[]))

    def test_too_many_fields(self):
        fields = [{"id": f"f{i}", "label": "F", "type": "text"} for i in range(51)]
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(fields=fields))

    def test_fifty_fields_ok(self):
        fields = [{"id": f"f{i}", "label": "F", "type": "text"} for i in range(50)]
        self.assertEqual(len(Form.from_dict(make_form(fields=fields)).fields), 50)

    def test_duplicate_field_ids(self):
        data = make_form()
        data["fields"][1]["id"] = "name"
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_bad_field_type(self):
        data = make_form()
        data["fields"][0]["type"] = "file"
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_required_not_bool(self):
        data = make_form()
        data["fields"][0]["required"] = "yes"
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_empty_label(self):
        data = make_form()
        data["fields"][0]["label"] = ""
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_min_length_negative(self):
        data = make_form()
        data["fields"][0]["min_length"] = -1
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_min_length_greater_than_max(self):
        data = make_form()
        data["fields"][0]["min_length"] = 9
        data["fields"][0]["max_length"] = 3
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_length_on_integer_rejected(self):
        data = make_form()
        data["fields"][2]["min_length"] = 1
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_value_on_text_rejected(self):
        data = make_form()
        data["fields"][0]["min_value"] = 1
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_min_value_greater_than_max(self):
        data = make_form()
        data["fields"][2]["min_value"] = 50
        data["fields"][2]["max_value"] = 10
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_integer_bounds_must_be_int(self):
        data = make_form()
        data["fields"][2]["min_value"] = 1.5
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_choice_requires_choices(self):
        data = make_form()
        del data["fields"][5]["choices"]
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_choices_empty_list(self):
        data = make_form()
        data["fields"][5]["choices"] = []
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_choices_duplicate(self):
        data = make_form()
        data["fields"][5]["choices"] = ["red", "red"]
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_choices_blank_entry(self):
        data = make_form()
        data["fields"][5]["choices"] = ["red", " "]
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_choices_on_text_rejected(self):
        data = make_form()
        data["fields"][0]["choices"] = ["x"]
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_rating_scale_too_small(self):
        data = make_form()
        data["fields"][4]["scale"] = 1
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_rating_scale_too_large(self):
        data = make_form()
        data["fields"][4]["scale"] = 11
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_rating_scale_bounds_ok(self):
        for scale in (2, 10):
            field = Field.from_dict({"id": "r", "label": "R", "type": "rating", "scale": scale})
            self.assertEqual(field.scale, scale)

    def test_scale_on_text_rejected(self):
        data = make_form()
        data["fields"][0]["scale"] = 5
        with self.assertRaises(SchemaError):
            Form.from_dict(data)

    def test_field_not_a_dict(self):
        with self.assertRaises(SchemaError):
            Form.from_dict(make_form(fields=["x"]))


if __name__ == "__main__":
    unittest.main()
