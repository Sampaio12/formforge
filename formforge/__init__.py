"""FormForge — a local form & survey engine (standard library only)."""

from .errors import (
    ConflictError,
    FormForgeError,
    ImportValidationError,
    NotFoundError,
    ResponseValidationError,
    SchemaError,
    StorageError,
)
from .schema import Field, Form
from .service import FormService

__version__ = "1.0.0"
__author__ = "Marcelo Sampaio"

__all__ = [
    "__version__",
    "Form",
    "Field",
    "FormService",
    "FormForgeError",
    "SchemaError",
    "StorageError",
    "NotFoundError",
    "ConflictError",
    "ResponseValidationError",
    "ImportValidationError",
]
