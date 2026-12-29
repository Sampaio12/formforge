import unittest
from decimal import Decimal

from formforge.schema import Form
from formforge.stats import compute_stats
from tests.helpers import make_form, valid_response


def wrap(data_list):
    return [{"id": f"resp-{i:06d}", "form_id": "survey",
             "submitted_at": "2026-01-01T00:00:00Z", "data": d}
            for i, d in enumerate(data_list, 1)]


class TestStats(unittest.TestCase):
    def setUp(self):
        self.form = Form.from_dict(make_form())

    def test_empty_responses(self):
        stats = compute_stats(self.form, [])
        self.assertEqual(stats["response_count"], 0)
        self.assertEqual(stats["completion_rate"], 0.0)
        self.assertEqual(stats["fields"]["age"]["count"], 0)
        self.assertIsNone(stats["fields"]["age"]["mean"])

    def test_numeric_stats(self):
        rows = wrap([valid_response(age=10, price=10, score=2),
                     valid_response(age=20, price=20, score=4),
                     valid_response(age=30, price=30, score=3)])
        stats = compute_stats(self.form, rows)
        age = stats["fields"]["age"]
        self.assertEqual(age["count"], 3)
        self.assertEqual(age["mean"], Decimal("20.00"))
        self.assertEqual(age["min"], Decimal("10"))
        self.assertEqual(age["max"], Decimal("30"))
        self.assertEqual(age["median"], Decimal("20.00"))

    def test_median_even_count(self):
        rows = wrap([valid_response(age=10), valid_response(age=20)])
        self.assertEqual(compute_stats(self.form, rows)["fields"]["age"]["median"],
                         Decimal("15.00"))

    def test_mean_rounding(self):
        rows = wrap([valid_response(price=1), valid_response(price=2),
                     valid_response(price=2)])
        self.assertEqual(compute_stats(self.form, rows)["fields"]["price"]["mean"],
                         Decimal("1.67"))

    def test_choice_counts_and_percentages(self):
        rows = wrap([valid_response(color="red"), valid_response(color="red"),
                     valid_response(color="blue"), valid_response(color="green")])
        color = compute_stats(self.form, rows)["fields"]["color"]
        self.assertEqual(color["counts"], {"red": 2, "green": 1, "blue": 1})
        self.assertEqual(color["percentages"]["red"], 50.0)

    def test_multichoice_counts(self):
        rows = wrap([valid_response(tags=["a", "b"]), valid_response(tags=["a"])])
        tags = compute_stats(self.form, rows)["fields"]["tags"]
        self.assertEqual(tags["counts"], {"a": 2, "b": 1, "c": 0})

    def test_boolean_counts(self):
        rows = wrap([valid_response(ok=True), valid_response(ok=True),
                     valid_response(ok=False), valid_response(ok=False)])
        ok = compute_stats(self.form, rows)["fields"]["ok"]
        self.assertEqual(ok["true_count"], 2)
        self.assertEqual(ok["false_count"], 2)
        self.assertEqual(ok["true_percentage"], 50.0)

    def test_text_answered_and_unique(self):
        rows = wrap([valid_response(name="Ana"), valid_response(name="Ana"),
                     valid_response(name="Bob")])
        name = compute_stats(self.form, rows)["fields"]["name"]
        self.assertEqual(name["answered"], 3)
        self.assertEqual(name["unique_count"], 2)

    def test_completion_rate_full(self):
        rows = wrap([valid_response(), valid_response()])
        self.assertEqual(compute_stats(self.form, rows)["completion_rate"], 1.0)

    def test_completion_rate_partial(self):
        # name+email are required; second response answers only name.
        rows = wrap([valid_response(), {"name": "Ana"}])
        self.assertEqual(compute_stats(self.form, rows)["completion_rate"], 0.75)

    def test_completion_rate_no_required_fields(self):
        form = Form.from_dict({"id": "free", "title": "Free",
                               "fields": [{"id": "a", "label": "A", "type": "text"}]})
        stats = compute_stats(form, wrap([{"a": "x"}]))
        self.assertEqual(stats["completion_rate"], 1.0)

    def test_plain_data_dicts_accepted(self):
        stats = compute_stats(self.form, [valid_response(age=5)])
        self.assertEqual(stats["fields"]["age"]["count"], 1)

    def test_missing_values_skipped_in_numeric(self):
        rows = wrap([valid_response(age=10), {"name": "Ana", "email": "a@b.co"}])
        age = compute_stats(self.form, rows)["fields"]["age"]
        self.assertEqual(age["count"], 1)
        self.assertEqual(age["answered"], 1)


if __name__ == "__main__":
    unittest.main()
