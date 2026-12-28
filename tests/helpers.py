"""Shared test fixtures."""


def make_form(**overrides):
    form = {
        "id": "survey",
        "title": "Survey",
        "description": "A test survey",
        "version": 1,
        "fields": [
            {"id": "name", "label": "Name", "type": "text", "required": True,
             "min_length": 2, "max_length": 10},
            {"id": "email", "label": "Email", "type": "email", "required": True},
            {"id": "age", "label": "Age", "type": "integer",
             "min_value": 0, "max_value": 120},
            {"id": "price", "label": "Price", "type": "decimal",
             "min_value": 0, "max_value": 1000},
            {"id": "score", "label": "Score", "type": "rating", "scale": 5},
            {"id": "color", "label": "Color", "type": "choice",
             "choices": ["red", "green", "blue"]},
            {"id": "tags", "label": "Tags", "type": "multichoice",
             "choices": ["a", "b", "c"]},
            {"id": "ok", "label": "OK?", "type": "boolean"},
            {"id": "when", "label": "When", "type": "date"},
            {"id": "notes", "label": "Notes", "type": "longtext", "max_length": 20},
        ],
    }
    form.update(overrides)
    return form


def valid_response(**overrides):
    data = {
        "name": "Ana",
        "email": "ana@example.com",
        "age": 30,
        "price": 9.5,
        "score": 4,
        "color": "red",
        "tags": ["a", "b"],
        "ok": True,
        "when": "2026-01-15",
        "notes": "fine",
    }
    data.update(overrides)
    return data
