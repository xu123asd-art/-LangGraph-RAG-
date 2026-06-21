import tempfile
import unittest
from pathlib import Path


class SettingsTest(unittest.TestCase):
    def test_defaults_resolve_project_paths(self):
        from app.config import PROJECT_ROOT, Settings

        settings = Settings(_env_file=None)

        self.assertEqual(
            settings.knowledge_base_path,
            PROJECT_ROOT / "data" / "knowledge_base.txt",
        )
        self.assertEqual(
            settings.vector_store_path,
            PROJECT_ROOT / "storage" / "faiss_index",
        )
        self.assertEqual(settings.static_dir, PROJECT_ROOT / "static")
        self.assertEqual(settings.top_k, 3)
        self.assertFalse(settings.llm_enabled)

    def test_openai_api_key_enables_llm(self):
        from app.config import Settings

        settings = Settings(openai_api_key="sk-test", _env_file=None)

        self.assertTrue(settings.llm_enabled)

    def test_env_file_can_override_values(self):
        from app.config import Settings

        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text(
                "\n".join(
                    [
                        "OPENAI_API_KEY=sk-from-env",
                        "LLM_MODEL=demo-model",
                        "TOP_K=5",
                        "APP_DEBUG=false",
                    ]
                ),
                encoding="utf-8",
            )

            settings = Settings(_env_file=env_path)

        self.assertTrue(settings.llm_enabled)
        self.assertEqual(settings.openai_api_key, "sk-from-env")
        self.assertEqual(settings.llm_model, "demo-model")
        self.assertEqual(settings.top_k, 5)
        self.assertFalse(settings.debug)


if __name__ == "__main__":
    unittest.main()