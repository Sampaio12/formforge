import unittest

from formforge.schema import Form
from formforge.validation import normalize_response, parse_decimal, parse_integer, validate_response
from tests.helpers import make_form, valid_response


class Base(unittest.TestCase):
    def setUp(self):
        self.form = Form.from_dict(make_form())

    def errors_for(self, data):
        return [(e.field, e.message) for e in validate_response(self.form, data)]


class TestValid(Base):
    def test_valid_response_has_no_errors(self):
        self.assertEqual(self.errors_for(valid_response()), [])

    def test_optional_fields_may_be_missing(self):
        self.assertEqual(self.errors_for({"name": "Ana", "email": "ana@example.com"}), [])

    def test_optional_none_is_missing(self):
        data = valid_response(age=None)
        self.assertEqual(self.errors_for(data), [])


class TestRequiredAndUnknown(Base):
    def test_missing_required(self):
        data = valid_response()
        del data["name"]
        fields = [f for f, _ in self.errors_for(data)]
        self.assertIn("name", fields)

    def test_all_errors_collected(self):
        errors = self.errors_for({})
        fields = {f for f, _ in errors}
        self.assertEqual(fields, {"name", "email"})

    def test_unknown_field_rejected(self):
        fields = [f for f, _ in self.errors_for(valid_response(hacker="x"))]
        self.assertIn("hacker", fields)

    def test_non_dict_response(self):
        errors = validate_response(self.form, [1, 2])
        self.assertEqual(len(errors), 1)

    def test_required_text_blank(self):
        fields = [f for f, _ in self.errors_for(valid_response(name="   "))]
        self.assertIn("name", fields)


class TestTextAndEmail(Base):
    def test_text_wrong_type(self):
        fields = [f for f, _ in self.errors_for(valid_response(name=12))]
        self.assertIn("name", fields)

    def test_text_too_short(self):
        fields = [f for f, _ in self.errors_for(valid_response(name="A"))]
        self.assertIn("name", fields)

    def test_text_too_long(self):
        fields = [f for f, _ in self.errors_for(valid_response(name="A" * 11))]
        self.assertIn("name", fields)

    def test_longtext_too_long(self):
        fields = [f for f, _ in self.errors_for(valid_response(notes="x" * 21))]
        self.assertIn("notes", fields)

    def test_bad_emails(self):
        for bad in ("nope", "a@b", "a@.com", "@x.com", "a b@c.com", 42):
            fields = [f for f, _ in self.errors_for(valid_response(email=bad))]
            self.assertIn("email", fields, bad)

    def test_good_emails(self):
        for good in ("a@b.co", "first.last+tag@sub.example.org"):
            self.assertEqual(self.errors_for(valid_response(email=good)), [])


class TestNumbers(Base):
    def test_bool_is_not_integer(self):
        fields = [f for f, _ in self.errors_for(valid_response(age=True))]
        self.assertIn("age", fields)

    def test_float_is_not_integer(self):
        fields = [f for f, _ in self.errors_for(valid_response(age=3.0))]
        self.assertIn("age", fields)

    def test_integer_string_ok(self):
        self.assertEqual(self.errors_for(valid_response(age="30")), [])

    def test_integer_string_scientific_rejected(self):
        fields = [f for f, _ in self.errors_for(valid_response(age="1e3"))]
        self.assertIn("age", fields)

    def test_integer_string_underscore_rejected(self):
        fields = [f for f, _ in self.errors_for(valid_response(age="1_000"))]
        self.assertIn("age", fields)

    def test_integer_string_leading_zero_rejected(self):
        fields = [f for f, _ in self.errors_for(valid_response(age="030"))]
        self.assertIn("age", fields)

    def test_integer_bounds(self):
        self.assertIn("age", [f for f, _ in self.errors_for(valid_response(age=-1))])
        self.assertIn("age", [f for f, _ in self.errors_for(valid_response(age=121))])
        self.assertEqual(self.errors_for(valid_response(age=0)), [])
        self.assertEqual(self.errors_for(valid_response(age=120)), [])

    def test_decimal_string_ok(self):
        self.assertEqual(self.errors_for(valid_response(price="12.50")), [])

    def test_decimal_scientific_rejected(self):
        self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price="1e3"))])

    def test_decimal_underscore_rejected(self):
        self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price="1_0.5"))])

    def test_decimal_dot_forms_rejected(self):
        for bad in (".5", "5.", "", "abc"):
            self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price=bad))], bad)

    def test_decimal_bool_rejected(self):
        self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price=False))])

    def test_decimal_nan_rejected(self):
        self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price=float("nan")))])

    def test_decimal_bounds(self):
        self.assertIn("price", [f for f, _ in self.errors_for(valid_response(price=1000.01))])
        self.assertEqual(self.errors_for(valid_response(price=1000)), [])

    def test_parse_helpers(self):
        self.assertEqual(parse_integer("-42"), -42)
        self.assertIsNone(parse_integer("4.2"))
        self.assertIsNone(parse_integer(True))
        self.assertEqual(str(parse_decimal("2.5")), "2.5")
        self.assertIsNone(parse_decimal("1e3"))


class TestChoiceBooleanDateRating(Base):
    def test_choice_membership(self):
        self.assertIn("color", [f for f, _ in self.errors_for(valid_response(color="pink"))])

    def test_choice_wrong_type(self):
        self.assertIn("color", [f for f, _ in self.errors_for(valid_response(color=1))])

    def test_multichoice_subset(self):
        self.assertIn("tags", [f for f, _ in self.errors_for(valid_response(tags=["a", "z"]))])

    def test_multichoice_unique(self):
        self.assertIn("tags", [f for f, _ in self.errors_for(valid_response(tags=["a", "a"]))])

    def test_multichoice_not_list(self):
        self.assertIn("tags", [f for f, _ in self.errors_for(valid_response(tags="a"))])

    def test_multichoice_empty_ok_when_optional(self):
        self.assertEqual(self.errors_for(valid_response(tags=[])), [])

    def test_boolean_must_be_bool(self):
        for bad in ("true", 1, 0):
            self.assertIn("ok", [f for f, _ in self.errors_for(valid_response(ok=bad))], bad)

    def test_rating_range(self):
        self.assertIn("score", [f for f, _ in self.errors_for(valid_response(score=0))])
        self.assertIn("score", [f for f, _ in self.errors_for(valid_response(score=6))])
        self.assertEqual(self.errors_for(valid_response(score="5")), [])

    def test_date_real_calendar(self):
        self.assertIn("when", [f for f, _ in self.errors_for(valid_response(when="2026-02-30"))])
        self.assertIn("when", [f for f, _ in self.errors_for(valid_response(when="2026-13-01"))])
        self.assertEqual(self.errors_for(valid_response(when="2024-02-29")), [])

    def test_date_format(self):
        for bad in ("15/01/2026", "2026-1-5", "20260115", 20260115):
            self.assertIn("when", [f for f, _ in self.errors_for(valid_response(when=bad))], bad)


class TestNormalize(Base):
    def test_numeric_strings_converted(self):
        out = normalize_response(self.form, valid_response(age="30", price="9.50", score="4"))
        self.assertEqual(out["age"], 30)
        self.assertEqual(out["price"], 9.5)
        self.assertEqual(out["score"], 4)

    def test_missing_fields_omitted(self):
        out = normalize_response(self.form, {"name": "Ana", "email": "ana@example.com"})
        self.assertNotIn("age", out)


if __name__ == "__main__":
    unittest.main()
