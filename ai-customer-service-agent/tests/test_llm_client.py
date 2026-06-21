import unittest
from unittest.mock import patch

from app.config import Settings


class LlmClientTest(unittest.TestCase):
    def test_build_chat_model_kwargs_uses_deepseek_configuration(self):
        from app.llm_client import build_chat_model_kwargs

        settings = Settings(
            openai_api_key="sk-test",
            openai_base_url="https://api.deepseek.com",
            llm_model="deepseek-v4-pro",
            llm_temperature=0.1,
            _env_file=None,
        )

        kwargs = build_chat_model_kwargs(settings)

        self.assertEqual(kwargs["model"], "deepseek-v4-pro")
        self.assertEqual(kwargs["temperature"], 0.1)
        self.assertEqual(kwargs["base_url"], "https://api.deepseek.com")
        self.assertEqual(kwargs["api_key"], "sk-test")

    def test_build_chat_model_kwargs_omits_blank_base_url(self):
        from app.llm_client import build_chat_model_kwargs

        settings = Settings(
            openai_api_key="sk-test",
            openai_base_url="",
            llm_model="demo-model",
            _env_file=None,
        )

        kwargs = build_chat_model_kwargs(settings)

        self.assertNotIn("base_url", kwargs)

    def test_build_chat_model_kwargs_includes_request_timeout(self):
        from app.llm_client import build_chat_model_kwargs

        settings = Settings(openai_api_key="sk-test", _env_file=None)

        kwargs = build_chat_model_kwargs(settings, timeout=2.5)

        self.assertEqual(kwargs["timeout"], 2.5)

    def test_build_llm_status_reports_disabled_without_api_key(self):
        from app.llm_client import build_llm_status

        settings = Settings(
            openai_api_key="",
            openai_base_url="https://api.deepseek.com",
            llm_model="deepseek-v4-pro",
            _env_file=None,
        )

        status = build_llm_status(settings)

        self.assertFalse(status.enabled)
        self.assertEqual(status.status, "disabled")
        self.assertEqual(status.model, "deepseek-v4-pro")
        self.assertEqual(status.base_url, "https://api.deepseek.com")

    def test_build_llm_status_reports_configured_with_api_key(self):
        from app.llm_client import build_llm_status

        settings = Settings(
            openai_api_key="sk-test",
            openai_base_url="https://api.deepseek.com",
            llm_model="deepseek-v4-pro",
            _env_file=None,
        )

        status = build_llm_status(settings)

        self.assertTrue(status.enabled)
        self.assertEqual(status.status, "configured")
        self.assertEqual(status.model, "deepseek-v4-pro")
        self.assertEqual(status.base_url, "https://api.deepseek.com")


class AsyncLlmClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_astream_llm_yields_provider_chunks(self):
        from app.llm_client import astream_llm

        class FakeChunk:
            def __init__(self, content: str):
                self.content = content

        class FakeChatModel:
            async def astream(self, prompt: str):
                self.prompt = prompt
                yield FakeChunk("你")
                yield FakeChunk("好")

        settings = Settings(openai_api_key="sk-test", _env_file=None)

        with patch("langchain_openai.ChatOpenAI", return_value=FakeChatModel()):
            chunks = [
                chunk
                async for chunk in astream_llm(
                    "prompt",
                    settings=settings,
                    timeout=1.0,
                )
            ]

        self.assertEqual(chunks, ["你", "好"])


if __name__ == "__main__":
    unittest.main()
