"""Per-form statistics.

Completion rate — precise definition: for every stored response, count
how many of the form's *required* fields were answered (present and not
``None``); divide that total by ``number_of_responses * number_of_required_fields``.
The result is a float between 0.0 and 1.0. Edge cases: when there are no
responses the rate is ``0.0``; when the form has no required fields and
at least one response exists the rate is ``1.0`` (nothing was required).

Numeric means and medians are :class:`~decimal.Decimal` values quantized
to two decimal places.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from .validation import parse_decimal

TWO_DP = Decimal("0.01")


def _data_of(response):
    if isinstance(response, dict) and isinstance(response.get("data"), dict):
        return response["data"]
    return response if isinstance(response, dict) else {}


def _q(value):
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _numeric_stats(values):
    decimals = [d for d in (parse_decimal(v) for v in values) if d is not None]
    if not decimals:
        return {"count": 0, "mean": None, "min": None, "max": None, "median": None}
    ordered = sorted(decimals)
    n = len(ordered)
    mean = _q(sum(ordered) / Decimal(n))
    if n % 2:
        median = _q(ordered[n // 2])
    else:
        median = _q((ordered[n // 2 - 1] + ordered[n // 2]) / Decimal(2))
    return {"count": n, "mean": mean, "min": ordered[0], "max": ordered[-1],
            "median": median}


def compute_stats(form, responses):
    """Compute statistics for *form* over an iterable of stored responses."""
    rows = [_data_of(r) for r in responses]
    total = len(rows)
    field_stats = {}
    for f in form.fields:
        answered_values = [row[f.id] for row in rows
                           if f.id in row and row[f.id] is not None]
        answered = len(answered_values)
        if f.type in ("integer", "decimal", "rating"):
            stats = _numeric_stats(answered_values)
            stats["answered"] = answered
        elif f.type == "choice":
            counts = {choice: 0 for choice in f.choices}
            for value in answered_values:
                if value in counts:
                    counts[value] += 1
            percentages = {
                choice: (round(count * 100.0 / answered, 2) if answered else 0.0)
                for choice, count in counts.items()
            }
            stats = {"answered": answered, "counts": counts, "percentages": percentages}
        elif f.type == "multichoice":
            counts = {choice: 0 for choice in f.choices}
            for value in answered_values:
                if isinstance(value, list):
                    for item in value:
                        if item in counts:
                            counts[item] += 1
            stats = {"answered": answered, "counts": counts}
        elif f.type == "boolean":
            true_count = sum(1 for v in answered_values if v is True)
            false_count = sum(1 for v in answered_values if v is False)
            stats = {
                "answered": answered,
                "true_count": true_count,
                "false_count": false_count,
                "true_percentage": round(true_count * 100.0 / answered, 2) if answered else 0.0,
                "false_percentage": round(false_count * 100.0 / answered, 2) if answered else 0.0,
            }
        else:  # text, longtext, email, date
            stats = {"answered": answered,
                     "unique_count": len({str(v) for v in answered_values})}
        field_stats[f.id] = stats

    required_fields = [f for f in form.fields if f.required]
    if total == 0:
        completion_rate = 0.0
    elif not required_fields:
        completion_rate = 1.0
    else:
        answered_required = sum(
            1 for row in rows for f in required_fields
            if f.id in row and row[f.id] is not None)
        completion_rate = answered_required / (total * len(required_fields))

    return {
        "form_id": form.id,
        "title": form.title,
        "response_count": total,
        "completion_rate": round(completion_rate, 4),
        "fields": field_stats,
    }
