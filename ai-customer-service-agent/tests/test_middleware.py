import unittest

from fastapi.testclient import TestClient

from app.main import app


class RequestIdMiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_generates_request_id_when_header_is_missing(self):
        response = self.client.get("/health")

        request_id = response.headers.get("X-Request-ID")

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(request_id)
        self.assertNotEqual(request_id, "")

    def test_reuses_request_id_from_request_header(self):
        response = self.client.get(
            "/health",
            headers={"X-Request-ID": "test-request-id"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Request-ID"], "test-request-id")


if __name__ == "__main__":
    unittest.main()
