import json
import tempfile
import unittest
from pathlib import Path

from formforge.errors import StorageError
from formforge.storage import Store, empty_store


class TestStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "store.json"
        self.store = Store(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_returns_empty_store(self):
        self.assertEqual(self.store.load(), empty_store())

    def test_save_and_load_roundtrip(self):
        data = empty_store()
        data["forms"] = [{"id": "a"}]
        self.store.save(data)
        self.assertEqual(self.store.load()["forms"], [{"id": "a"}])

    def test_save_creates_parent_dirs(self):
        store = Store(Path(self.tmp.name) / "deep" / "nested" / "s.json")
        store.save(empty_store())
        self.assertTrue(store.exists())

    def test_backup_created_on_second_write(self):
        self.store.save(empty_store())
        self.assertFalse(self.store.backup_path.exists())
        data = empty_store()
        data["next_response_seq"] = 7
        self.store.save(data)
        self.assertTrue(self.store.backup_path.exists())
        backup = json.loads(self.store.backup_path.read_text(encoding="utf-8"))
        self.assertEqual(backup["next_response_seq"], 1)

    def test_corrupt_json_raises(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_empty_file_raises(self):
        self.path.write_text("", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_non_object_json_raises(self):
        self.path.write_text("[1, 2]", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_wrong_collection_type_raises(self):
        self.path.write_text(json.dumps({"forms": {}}), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_bad_sequence_raises(self):
        self.path.write_text(json.dumps({"next_response_seq": 0}), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_corrupt_store_not_wiped_by_failed_load(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_no_temp_files_left_after_save(self):
        self.store.save(empty_store())
        leftovers = [p for p in Path(self.tmp.name).iterdir() if p.suffix == ".tmp"]
        self.assertEqual(leftovers, [])

    def test_backup_can_restore_previous_state(self):
        first = empty_store()
        first["forms"] = [{"id": "keep"}]
        self.store.save(first)
        self.store.save(empty_store())
        restored = Store(self.store.backup_path).load()
        self.assertEqual(restored["forms"], [{"id": "keep"}])


if __name__ == "__main__":
    unittest.main()
