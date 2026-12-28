"""Form definition model and validation.

A form is a plain JSON-compatible dict validated into :class:`Form` /
:class:`Field` objects. Validation is strict: unknown keys, wrong types,
duplicate field ids and inconsistent constraints are all rejected with
:class:`~formforge.errors.SchemaError` messages that name the problem.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field

from .errors import SchemaError

SLUG_RE = re.compile(r"^[a-z][a-z0-9_]*$")
FIELD_TYPES = (
    "text", "longtext", "integer", "decimal", "boolean",
    "choice", "multichoice", "rating", "date", "email",
)
FIELD_KEYS = {
    "id", "label", "type", "required", "help_text",
    "min_length", "max_length", "min_value", "max_value", "choices", "scale",
}
FORM_KEYS = {"id", "title", "description", "fields", "version"}
LENGTH_TYPES = {"text", "longtext", "email"}
VALUE_TYPES = {"integer", "decimal"}
CHOICE_TYPES = {"choice", "multichoice"}
MAX_FIELDS = 50


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool))


@dataclass
class Field:
    id: str
    label: str
    type: str
    required: bool = False
    help_text: str = ""
    min_length: int | None = None
    max_length: int | None = None
    min_value: int | float | None = None
    max_value: int | float | None = None
    choices: list | None = None
    scale: int | None = None

    def to_dict(self):
        data = {"id": self.id, "label": self.label, "type": self.type,
                "required": self.required, "help_text": self.help_text}
        if self.min_length is not None:
            data["min_length"] = self.min_length
        if self.max_length is not None:
            data["max_length"] = self.max_length
        if self.min_value is not None:
            data["min_value"] = self.min_value
        if self.max_value is not None:
            data["max_value"] = self.max_value
        if self.choices is not None:
            data["choices"] = list(self.choices)
        if self.scale is not None:
            data["scale"] = self.scale
        return data

    @classmethod
    def from_dict(cls, raw, position=0):
        where = f"field #{position}"
        if not isinstance(raw, dict):
            raise SchemaError(f"{where}: field definition must be an object")
        unknown = set(raw) - FIELD_KEYS
        if unknown:
            raise SchemaError(f"{where}: unknown keys: {', '.join(sorted(unknown))}")
        fid = raw.get("id")
        if not isinstance(fid, str) or not SLUG_RE.match(fid):
            raise SchemaError(
                f"{where}: id must match ^[a-z][a-z0-9_]*$, got {fid!r}")
        where = f"field '{fid}'"
        label = raw.get("label")
        if not isinstance(label, str) or not label.strip():
            raise SchemaError(f"{where}: label must be a non-empty string")
        ftype = raw.get("type")
        if ftype not in FIELD_TYPES:
            raise SchemaError(
                f"{where}: type must be one of {', '.join(FIELD_TYPES)}, got {ftype!r}")
        required = raw.get("required", False)
        if not isinstance(required, bool):
            raise SchemaError(f"{where}: required must be a boolean")
        help_text = raw.get("help_text", "")
        if not isinstance(help_text, str):
            raise SchemaError(f"{where}: help_text must be a string")

        min_length = raw.get("min_length")
        max_length = raw.get("max_length")
        for name, value in (("min_length", min_length), ("max_length", max_length)):
            if value is not None:
                if ftype not in LENGTH_TYPES:
                    raise SchemaError(f"{where}: {name} only applies to text/longtext/email fields")
                if not _is_int(value) or value < 0:
                    raise SchemaError(f"{where}: {name} must be a non-negative integer")
        if min_length is not None and max_length is not None and min_length > max_length:
            raise SchemaError(f"{where}: min_length must be <= max_length")

        min_value = raw.get("min_value")
        max_value = raw.get("max_value")
        for name, value in (("min_value", min_value), ("max_value", max_value)):
            if value is not None:
                if ftype not in VALUE_TYPES:
                    raise SchemaError(f"{where}: {name} only applies to integer/decimal fields")
                if not _is_number(value):
                    raise SchemaError(f"{where}: {name} must be a number")
                if ftype == "integer" and not _is_int(value):
                    raise SchemaError(f"{where}: {name} must be an integer for integer fields")
        if min_value is not None and max_value is not None and min_value > max_value:
            raise SchemaError(f"{where}: min_value must be <= max_value")

        choices = raw.get("choices")
        if ftype in CHOICE_TYPES:
            if not isinstance(choices, list) or not choices:
                raise SchemaError(f"{where}: choices must be a non-empty list for {ftype} fields")
            for choice in choices:
                if not isinstance(choice, str) or not choice.strip():
                    raise SchemaError(f"{where}: every choice must be a non-empty string")
            if len(set(choices)) != len(choices):
                raise SchemaError(f"{where}: choices must be unique")
        elif choices is not None:
            raise SchemaError(f"{where}: choices only applies to choice/multichoice fields")

        scale = raw.get("scale")
        if ftype == "rating":
            if scale is None:
                scale = 5
            if not _is_int(scale) or not (2 <= scale <= 10):
                raise SchemaError(f"{where}: scale must be an integer between 2 and 10")
        elif scale is not None:
            raise SchemaError(f"{where}: scale only applies to rating fields")

        return cls(id=fid, label=label, type=ftype, required=required,
                   help_text=help_text, min_length=min_length, max_length=max_length,
                   min_value=min_value, max_value=max_value,
                   choices=list(choices) if choices is not None else None, scale=scale)


@dataclass
class Form:
    id: str
    title: str
    fields: list
    description: str = ""
    version: int = 1

    def field_by_id(self, field_id):
        for f in self.fields:
            if f.id == field_id:
                return f
        return None

    def to_dict(self):
        return {"id": self.id, "title": self.title, "description": self.description,
                "version": self.version,
                "fields": [f.to_dict() for f in self.fields]}

    @classmethod
    def from_dict(cls, raw):
        if not isinstance(raw, dict):
            raise SchemaError("form definition must be an object")
        unknown = set(raw) - FORM_KEYS
        if unknown:
            raise SchemaError(f"form: unknown keys: {', '.join(sorted(unknown))}")
        fid = raw.get("id")
        if not isinstance(fid, str) or not SLUG_RE.match(fid):
            raise SchemaError(f"form: id must match ^[a-z][a-z0-9_]*$, got {fid!r}")
        title = raw.get("title")
        if not isinstance(title, str) or not title.strip():
            raise SchemaError("form: title must be a non-empty string")
        description = raw.get("description", "")
        if not isinstance(description, str):
            raise SchemaError("form: description must be a string")
        version = raw.get("version", 1)
        if not _is_int(version) or version < 1:
            raise SchemaError("form: version must be a positive integer")
        raw_fields = raw.get("fields")
        if not isinstance(raw_fields, list) or not (1 <= len(raw_fields) <= MAX_FIELDS):
            raise SchemaError(f"form: fields must be a list of 1 to {MAX_FIELDS} fields")
        fields = [Field.from_dict(item, i) for i, item in enumerate(raw_fields)]
        seen = set()
        for f in fields:
            if f.id in seen:
                raise SchemaError(f"form: duplicate field id '{f.id}'")
            seen.add(f.id)
        return cls(id=fid, title=title, description=description,
                   version=version, fields=fields)
