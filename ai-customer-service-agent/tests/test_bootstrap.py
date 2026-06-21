import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.config import Settings


class BootstrapTest(unittest.TestCase):
    def test_ensure_vector_store_skips_existing_index(self):
        from app.bootstrap import ensure_vector_store

        with tempfile.TemporaryDirectory() as temp_dir:
            store_path = Path(temp_dir)
            (store_path / "index.faiss").write_bytes(b"index")
            (store_path / "index.pkl").write_bytes(b"metadata")
            settings = Settings(vector_store_path=store_path, _env_file=None)

            with patch("app.bootstrap.build_index_command") as builder:
                built = ensure_vector_store(settings)

        self.assertFalse(built)
        builder.assert_not_called()

    def test_ensure_vector_store_builds_missing_index(self):
        from app.bootstrap import ensure_vector_store

        with tempfile.TemporaryDirectory() as temp_dir:
            store_path = Path(temp_dir) / "faiss_index"
            knowledge_path = Path(temp_dir) / "knowledge.txt"
            settings = Settings(
                vector_store_path=store_path,
                knowledge_base_path=knowledge_path,
                _env_file=None,
            )

            with patch(
                "app.bootstrap.build_index_command",
                return_value="built",
            ) as builder:
                built = ensure_vector_store(settings)

        self.assertTrue(built)
        builder.assert_called_once_with(
            knowledge_base_path=knowledge_path,
            vector_store_path=store_path,
        )

    def test_bootstrap_initializes_database_before_vector_store(self):
        from app.bootstrap import bootstrap

        settings = Settings(_env_file=None)
        calls = []

        with patch(
            "app.bootstrap.init_db",
            side_effect=lambda: calls.append("database"),
        ), patch(
            "app.bootstrap.ensure_vector_store",
            side_effect=lambda current: calls.append("vector"),
        ):
            bootstrap(settings)

        self.assertEqual(calls, ["database", "vector"])


if __name__ == "__main__":
    unittest.main()
