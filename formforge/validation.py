"""Response validation against a form definition.

:func:`validate_response` collects *all* problems and returns them as a
list of :class:`ValidationIssue` (``field``, ``message``) — it never
stops at the first error. Number parsing is strict: integers must match
``-?(0|[1-9][0-9]*)`` and decimals ``-?(0|[1-9][0-9]*)(\\.[0-9]+)?``,
so strings such as ``"1e3"``, ``"1_000"``, ``".5"`` or ``"5."`` are
rejected, and JSON booleans are never accepted as numbers.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

INT_RE = re.compile(r"^-?(0|[1-9][0-9]*)$")
DECIMAL_RE = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass
class ValidationIssue:
    field: str
    message: str

    def __iter__(self):
        yield self.field
        yield self.message


def parse_integer(value):
    """Return the int value or ``None`` when *value* is not a strict integer."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and INT_RE.match(value):
        return int(value)
    return None


def parse_decimal(value):
    """Return a :class:`Decimal` or ``None`` when *value* is not a strict decimal."""
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(str(value))
    if isinstance(value, str) and DECIMAL_RE.match(value):
        try:
            return Decimal(value)
        except InvalidOperation:
            return None
    return None


def _check_length(field, value, errors):
    if field.min_length is not None and len(value) < field.min_length:
        errors.append(ValidationIssue(field.id, f"must be at least {field.min_length} characters"))
    if field.max_length is not None and len(value) > field.max_length:
        errors.append(ValidationIssue(field.id, f"must be at most {field.max_length} characters"))


def _check_value_bounds(field, number, errors):
    if field.min_value is not None and number < Decimal(str(field.min_value)):
        errors.append(ValidationIssue(field.id, f"must be >= {field.min_value}"))
    if field.max_value is not None and number > Decimal(str(field.max_value)):
        errors.append(ValidationIssue(field.id, f"must be <= {field.max_value}"))


def validate_response(form, data):
    """Validate *data* (a dict) against *form*. Returns a list of issues."""
    errors: list[ValidationIssue] = []
    if not isinstance(data, dict):
        return [ValidationIssue("", "response must be a JSON object")]
    known = {f.id for f in form.fields}
    for key in data:
        if key not in known:
            errors.append(ValidationIssue(str(key), "unknown field"))
    for f in form.fields:
        present = f.id in data and data[f.id] is not None
        if not present:
            if f.required:
                errors.append(ValidationIssue(f.id, "is required"))
            continue
        value = data[f.id]
        if f.type in ("text", "longtext"):
            if not isinstance(value, str):
                errors.append(ValidationIssue(f.id, "must be a string"))
            else:
                if f.required and not value.strip():
                    errors.append(ValidationIssue(f.id, "must not be empty"))
                _check_length(f, value, errors)
        elif f.type == "email":
            if not isinstance(value, str):
                errors.append(ValidationIssue(f.id, "must be a string"))
            else:
                if not EMAIL_RE.match(value):
                    errors.append(ValidationIssue(f.id, "must be a valid email address"))
                _check_length(f, value, errors)
        elif f.type == "integer":
            number = parse_integer(value)
            if number is None:
                errors.append(ValidationIssue(f.id, "must be an integer"))
            else:
                _check_value_bounds(f, Decimal(number), errors)
        elif f.type == "decimal":
            number = parse_decimal(value)
            if number is None:
                errors.append(ValidationIssue(f.id, "must be a decimal number"))
            else:
                _check_value_bounds(f, number, errors)
        elif f.type == "boolean":
            if not isinstance(value, bool):
                errors.append(ValidationIssue(f.id, "must be a boolean"))
        elif f.type == "choice":
            if not isinstance(value, str) or value not in f.choices:
                errors.append(ValidationIssue(f.id, f"must be one of: {', '.join(f.choices)}"))
        elif f.type == "multichoice":
            if not isinstance(value, list):
                errors.append(ValidationIssue(f.id, "must be a list of choices"))
            else:
                if f.required and not value:
                    errors.append(ValidationIssue(f.id, "must not be empty"))
                if all(isinstance(v, str) for v in value) and len(set(value)) != len(value):
                    errors.append(ValidationIssue(f.id, "choices must be unique"))
                for item in value:
                    if not isinstance(item, str) or item not in f.choices:
                        errors.append(ValidationIssue(f.id, f"invalid choice: {item!r}"))
        elif f.type == "rating":
            number = parse_integer(value)
            if number is None:
                errors.append(ValidationIssue(f.id, "must be an integer rating"))
            elif not (1 <= number <= f.scale):
                errors.append(ValidationIssue(f.id, f"must be between 1 and {f.scale}"))
        elif f.type == "date":
            if not isinstance(value, str) or not DATE_RE.match(value):
                errors.append(ValidationIssue(f.id, "must be a date in YYYY-MM-DD format"))
            else:
                try:
                    date.fromisoformat(value)
                except ValueError:
                    errors.append(ValidationIssue(f.id, "must be a real calendar date"))
    return errors


def normalize_response(form, data):
    """Return a copy of *data* with numeric strings converted to numbers.

    Assumes the response already validated. Decimal values become floats
    so the stored JSON stays plain JSON numbers.
    """
    out = {}
    for f in form.fields:
        if f.id not in data or data[f.id] is None:
            continue
        value = data[f.id]
        if f.type in ("integer", "rating"):
            out[f.id] = parse_integer(value)
        elif f.type == "decimal":
            out[f.id] = float(parse_decimal(value))
        elif f.type == "multichoice":
            out[f.id] = list(value)
        else:
            out[f.id] = value
    return out
