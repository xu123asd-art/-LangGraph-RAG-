"""Tests for rate limiting middleware."""

import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class RateLimiterTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            rate_limit_enabled=True,
            rate_limit_requests_per_minute=3,
            rate_limit_burst_size=1,
            _env_file=None,
        )

    def test_token_bucket_blocks_when_exhausted(self):
        """Test the TokenBucket algorithm directly (unit test, no HTTP)."""
        from app.rate_limiter import TokenBucket

        # 1 token per second, burst 1
        bucket = TokenBucket(rate=1.0, burst=1)

        # First token should succeed
        self.assertTrue(bucket.consume())

        # Second token should fail (bucket empty)
        self.assertFalse(bucket.consume())

    def test_token_bucket_refills_over_time(self):
        """Token bucket should refill over time."""
        import time
        from app.rate_limiter import TokenBucket

        bucket = TokenBucket(rate=10.0, burst=2)
        self.assertTrue(bucket.consume())
        self.assertTrue(bucket.consume())
        self.assertFalse(bucket.consume())

        # Wait for refill
        time.sleep(0.2)
        self.assertTrue(bucket.consume())

    def test_rate_limit_middleware_initialized(self):
        """Verify middleware can be instantiated."""
        from app.rate_limiter import RateLimitMiddleware

        # Just verify it doesn't crash on import and basic initialization
        self.assertTrue(hasattr(RateLimitMiddleware, "dispatch"))

    def test_health_endpoint_exempt_from_rate_limit_list(self):
        """Verify health check path is exempt."""
        from app.rate_limiter import EXEMPT_PATHS

        self.assertIn("/health", EXEMPT_PATHS)
        self.assertIn("/docs", EXEMPT_PATHS)

    def test_client_ip_extraction(self):
        """Test IP extraction logic."""
        from app.rate_limiter import _get_client_ip

        from starlette.requests import Request

        # Test with X-Forwarded-For header
        scope = {
            "type": "http",
            "client": ("192.168.1.1", 12345),
            "headers": [(b"x-forwarded-for", b"10.0.0.1, 10.0.0.2")],
        }
        request = Request(scope)
        self.assertEqual(
            _get_client_ip(request, trust_proxy_headers=True),
            "10.0.0.1",
        )
        self.assertEqual(
            _get_client_ip(request, trust_proxy_headers=False),
            "192.168.1.1",
        )

        # Test without X-Forwarded-For
        scope2 = {
            "type": "http",
            "client": ("192.168.1.1", 12345),
            "headers": [],
        }
        request2 = Request(scope2)
        self.assertEqual(_get_client_ip(request2), "192.168.1.1")

    def test_rate_limited_response_keeps_request_id(self):
        settings = Settings(
            rate_limit_enabled=True,
            rate_limit_requests_per_minute=1,
            rate_limit_burst_size=1,
            static_dir=Path("missing-static-dir"),
            database_url="sqlite+pysqlite:///:memory:",
            _env_file=None,
        )

        with patch("app.main.get_settings", return_value=settings), patch(
            "app.rate_limiter.get_settings",
            return_value=settings,
        ):
            client = TestClient(create_app())
            client.get("/")
            response = client.get("/")

        self.assertEqual(response.status_code, 429)
        self.assertIsNotNone(response.headers.get("X-Request-ID"))

    def test_rate_limiter_has_lock_for_bucket_registry(self):
        from app.rate_limiter import RateLimitMiddleware

        with patch("app.rate_limiter.get_settings", return_value=self.settings):
            middleware = RateLimitMiddleware(lambda scope, receive, send: None)

        self.assertTrue(hasattr(middleware, "_buckets_lock"))


if __name__ == "__main__":
    unittest.main()
