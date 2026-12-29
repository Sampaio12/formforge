"""Exception hierarchy for FormForge."""


class FormForgeError(Exception):
    """Base class for all FormForge domain errors."""


class SchemaError(FormForgeError):
    """Raised when a form definition is invalid."""


class StorageError(FormForgeError):
    """Raised when the store file cannot be read or written safely."""


class NotFoundError(FormForgeError):
    """Raised when a form or response does not exist."""


class ConflictError(FormForgeError):
    """Raised when an operation conflicts with existing data."""


class ResponseValidationError(FormForgeError):
    """Raised when a single response fails validation.

    ``errors`` is a list of ``(field, message)`` tuples.
    """

    def __init__(self, errors):
        self.errors = list(errors)
        detail = "; ".join(f"{f}: {m}" for f, m in self.errors)
        super().__init__(f"response validation failed: {detail}")


class ImportValidationError(FormForgeError):
    """Raised when a bulk import fails validation (nothing is stored).

    ``errors_by_index`` maps the index of each invalid item to its
    list of ``(field, message)`` tuples.
    """

    def __init__(self, errors_by_index):
        self.errors_by_index = dict(errors_by_index)
        parts = []
        for index in sorted(self.errors_by_index):
            for field, message in self.errors_by_index[index]:
                parts.append(f"[{index}] {field}: {message}")
        super().__init__("import validation failed: " + "; ".join(parts))
