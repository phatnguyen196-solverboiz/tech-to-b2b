import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tech_to_b2b.model import ModelError, ResearchModel


def completion(content, finish_reason="stop"):
    payload = {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}]}
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


class ResearchModelTests(unittest.TestCase):
    def test_research_uses_configured_endpoint_and_json_mode(self):
        model = ResearchModel(api_key="placeholder", model="test-model", base_url="https://example.test/v1/")
        context = {"topic": "Tối ưu tuyến", "phase": "business_focus", "sources": []}
        with patch.object(model._opener, "open", return_value=completion('{"scope":"test"}')) as send:
            self.assertEqual(model.run("plan", context), {"scope": "test"})
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer placeholder")
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertEqual(json.loads(payload["messages"][1]["content"]), context)
        self.assertIn("business_focus", payload["messages"][0]["content"])

    def test_provider_errors_do_not_expose_upstream_response_body(self):
        model = ResearchModel(api_key="placeholder", model="test-model")
        url = "https://example.test/v1/chat/completions"
        error = HTTPError(url, 400, "Bad request", {}, io.BytesIO(b"input-contains-sensitive-data"))
        with patch.object(model._opener, "open", side_effect=error):
            with self.assertRaises(ModelError) as outcome:
                model.run("plan", {})
        self.assertIn("HTTP 400", str(outcome.exception))
        self.assertNotIn("input-contains-sensitive-data", str(outcome.exception))

    def test_refuses_unstructured_or_truncated_model_output(self):
        model = ResearchModel(api_key="", model="local-model", base_url="http://127.0.0.1:8000/v1")
        for content, reason, expected in [
            ("not json", "stop", "invalid JSON"),
            ("[]", "stop", "JSON object"),
            ('{"partial":', "length", "output space"),
        ]:
            with self.subTest(reason=reason, content=content):
                with patch.object(model._opener, "open", return_value=completion(content, reason)):
                    with self.assertRaisesRegex(ModelError, expected):
                        model.run("review", {})

    def test_rejects_embedded_secrets_and_insecure_remote_endpoint(self):
        for endpoint in ["https://name:secret@example.test/v1", "http://example.test/v1"]:
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ModelError):
                    ResearchModel(api_key="placeholder", model="test-model", base_url=endpoint)
