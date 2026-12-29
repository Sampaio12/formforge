"""JSON file storage with atomic writes and corruption guards.

The whole store (forms, responses and the response sequence counter)
lives in a single JSON file. Writes go to a temporary file in the same
directory and are moved into place with ``os.replace`` so a crash can
never leave a half-written store. Before replacing an existing store,
its previous content is copied to ``<path>.bak``. A store file that
contains invalid JSON or an unexpected structure raises
:class:`~formforge.errors.StorageError` — it is never silently wiped.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from .errors import StorageError

EMPTY_STORE = {"forms": [], "responses": [], "next_response_seq": 1}


def empty_store():
    return {"forms": [], "responses": [], "next_response_seq": 1}


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @property
    def backup_path(self):
        return Path(str(self.path) + ".bak")

    def exists(self):
        return self.path.exists()

    def load(self):
        if not self.path.exists():
            return empty_store()
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"cannot read store {self.path}: {exc}") from exc
        if not text.strip():
            raise StorageError(f"store {self.path} is empty/corrupt; refusing to overwrite it")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StorageError(f"store {self.path} contains invalid JSON: {exc}") from exc
        if not isinstance(data, dict):
            raise StorageError(f"store {self.path} has an unexpected structure (not an object)")
        for key in ("forms", "responses"):
            if key in data and not isinstance(data[key], list):
                raise StorageError(f"store {self.path}: '{key}' must be a list")
        store = empty_store()
        store["forms"] = data.get("forms", [])
        store["responses"] = data.get("responses", [])
        seq = data.get("next_response_seq", 1)
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise StorageError(f"store {self.path}: 'next_response_seq' must be a positive integer")
        store["next_response_seq"] = seq
        return store

    def save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        if self.path.exists():
            try:
                shutil.copyfile(self.path, self.backup_path)
            except OSError as exc:
                raise StorageError(f"cannot back up store {self.path}: {exc}") from exc
        fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent),
                                        prefix=self.path.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        except OSError as exc:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise StorageError(f"cannot write store {self.path}: {exc}") from exc
