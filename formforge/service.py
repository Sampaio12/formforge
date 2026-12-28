"""FormService — the application layer over the JSON store."""
from __future__ import annotations

from datetime import datetime, timezone

from .errors import ConflictError, ImportValidationError, NotFoundError, ResponseValidationError
from .schema import Form
from .storage import Store
from .validation import normalize_response, validate_response


def _utc_now():
    return datetime.now(timezone.utc)


class FormService:
    def __init__(self, store, clock=None):
        """*store* is a path or a :class:`~formforge.storage.Store`.

        *clock* is an injectable callable returning a ``datetime`` (or an
        ISO string); defaults to the current UTC time.
        """
        self.store = store if isinstance(store, Store) else Store(store)
        self.clock = clock or _utc_now

    # -- internal helpers -------------------------------------------------
    def _load(self):
        return self.store.load()

    def _timestamp(self):
        value = self.clock()
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        return str(value)

    @staticmethod
    def _find_form(data, form_id):
        for raw in data["forms"]:
            if raw.get("id") == form_id:
                return raw
        return None

    def _responses_for(self, data, form_id):
        return [r for r in data["responses"] if r.get("form_id") == form_id]

    # -- forms -------------------------------------------------------------
    def create_form(self, form_data):
        form = form_data if isinstance(form_data, Form) else Form.from_dict(form_data)
        data = self._load()
        if self._find_form(data, form.id) is not None:
            raise ConflictError(f"form '{form.id}' already exists")
        data["forms"].append(form.to_dict())
        self.store.save(data)
        return form

    def get_form(self, form_id):
        data = self._load()
        raw = self._find_form(data, form_id)
        if raw is None:
            raise NotFoundError(f"form '{form_id}' not found")
        return Form.from_dict(raw)

    def list_forms(self):
        data = self._load()
        return [Form.from_dict(raw) for raw in data["forms"]]

    def update_form(self, form_id, updates):
        """Update a form.

        When the form already has responses, only ``title`` and
        ``description`` may change; any change to ``fields``, ``id`` or
        ``version`` raises :class:`ConflictError`. With no responses, any
        valid change is allowed.
        """
        if not isinstance(updates, dict):
            raise ConflictError("updates must be an object")
        data = self._load()
        raw = self._find_form(data, form_id)
        if raw is None:
            raise NotFoundError(f"form '{form_id}' not found")
        has_responses = bool(self._responses_for(data, form_id))
        merged = dict(raw)
        if has_responses:
            blocked = []
            if "version" in updates and updates["version"] != raw.get("version"):
                blocked.append("version")
            if "fields" in updates:
                from .schema import Field as _Field
                try:
                    incoming = [_Field.from_dict(f, i).to_dict()
                                for i, f in enumerate(updates["fields"])]
                    current = [_Field.from_dict(f, i).to_dict()
                               for i, f in enumerate(raw.get("fields", []))]
                except Exception:
                    incoming, current = updates["fields"], raw.get("fields")
                if incoming != current:
                    blocked.append("fields")
            if "id" in updates and updates["id"] != form_id:
                blocked.append("id")
            if blocked:
                raise ConflictError(
                    f"form '{form_id}' has responses; cannot change: {', '.join(blocked)}")
            for key in ("title", "description"):
                if key in updates:
                    merged[key] = updates[key]
            unknown = set(updates) - {"title", "description", "fields", "version", "id"}
            if unknown:
                raise ConflictError(f"unknown update keys: {', '.join(sorted(unknown))}")
        else:
            if "id" in updates and updates["id"] != form_id:
                raise ConflictError("form id cannot be changed")
            merged.update({k: v for k, v in updates.items() if k != "id"})
        form = Form.from_dict(merged)  # validates the result
        data["forms"][data["forms"].index(raw)] = form.to_dict()
        self.store.save(data)
        return form

    def delete_form(self, form_id, force=False):
        data = self._load()
        raw = self._find_form(data, form_id)
        if raw is None:
            raise NotFoundError(f"form '{form_id}' not found")
        responses = self._responses_for(data, form_id)
        if responses and not force:
            raise ConflictError(
                f"form '{form_id}' has {len(responses)} response(s); use force to delete")
        data["forms"].remove(raw)
        if responses:
            data["responses"] = [r for r in data["responses"] if r.get("form_id") != form_id]
        self.store.save(data)

    # -- responses ----------------------------------------------------------
    def submit_response(self, form_id, response_data):
        data = self._load()
        raw = self._find_form(data, form_id)
        if raw is None:
            raise NotFoundError(f"form '{form_id}' not found")
        form = Form.from_dict(raw)
        errors = validate_response(form, response_data)
        if errors:
            raise ResponseValidationError([(e.field, e.message) for e in errors])
        seq = data["next_response_seq"]
        record = {
            "id": f"resp-{seq:06d}",
            "form_id": form_id,
            "submitted_at": self._timestamp(),
            "data": normalize_response(form, response_data),
        }
        data["next_response_seq"] = seq + 1
        data["responses"].append(record)
        self.store.save(data)
        return record

    def list_responses(self, form_id, limit=None, offset=0):
        data = self._load()
        if self._find_form(data, form_id) is None:
            raise NotFoundError(f"form '{form_id}' not found")
        if offset < 0:
            raise ConflictError("offset must be >= 0")
        if limit is not None and limit < 0:
            raise ConflictError("limit must be >= 0")
        rows = self._responses_for(data, form_id)
        rows = rows[offset:]
        if limit is not None:
            rows = rows[:limit]
        return rows

    def get_response(self, response_id):
        data = self._load()
        for record in data["responses"]:
            if record.get("id") == response_id:
                return record
        raise NotFoundError(f"response '{response_id}' not found")

    def delete_response(self, response_id):
        data = self._load()
        for record in data["responses"]:
            if record.get("id") == response_id:
                data["responses"].remove(record)
                self.store.save(data)
                return
        raise NotFoundError(f"response '{response_id}' not found")

    def import_responses(self, form_id, items):
        """Import a list of response dicts atomically (all-or-nothing)."""
        if not isinstance(items, list):
            raise ImportValidationError({0: [("", "import payload must be a list")]})
        form = self.get_form(form_id)
        errors_by_index = {}
        for index, item in enumerate(items):
            issues = validate_response(form, item)
            if issues:
                errors_by_index[index] = [(e.field, e.message) for e in issues]
        if errors_by_index:
            raise ImportValidationError(errors_by_index)
        created = []
        for item in items:
            created.append(self.submit_response(form_id, item))
        return created
