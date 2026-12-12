import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from twinrun.gateway import GeminiGateway, GeminiUnavailable


class GatewayTests(unittest.TestCase):
    def test_unknown_pricing_keeps_usage_and_reports_unknown_cost(self):
        from twinrun.ledger import Ledger
        with tempfile.TemporaryDirectory() as td:
            ledger = Ledger(Path(td) / "ledger.jsonl", "run", "M1", {})
            gateway = GeminiGateway("test-key", "test-model", pricing={
                "input_per_million": None, "output_per_million": None}, ledger=ledger,
                transport=lambda *args: {"candidates": [{"content": {"parts": [{"text": "ok"}]}}],
                                         "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 3}})
            self.assertEqual(gateway.generate("prompt"), "ok")
            row = json.loads(ledger.path.read_text().splitlines()[-1])
            self.assertEqual(row["input_tokens"], 12)
            self.assertIsNone(row["cost_usd"])
    def test_retries_transient_error_and_returns_text(self):
        calls = []

        def transport(url, headers, payload):
            calls.append((url, headers, payload))
            if len(calls) == 1:
                raise GeminiUnavailable("temporary")
            return {"candidates": [{"content": {"parts": [{"text": "hello"}]}}]}

        with patch("twinrun.gateway.time.sleep"):
            text = GeminiGateway("secret", "model-test", transport=transport).generate("prompt")
        self.assertEqual(text, "hello")
        self.assertEqual(len(calls), 2)
        self.assertNotIn("secret", calls[0][0])

    def test_missing_api_key_is_clear_error(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}), self.assertRaises(ValueError):
            GeminiGateway("", "model-test")

    def test_schema_cache_replay_and_identity(self):
        from twinrun.gateway import CacheMiss, SchemaValidationError
        schema = {"type": "object", "properties": {"value": {"type": "integer"}},
                  "required": ["value"], "additionalProperties": False}
        calls = []
        def transport(url, headers, payload):
            calls.append(payload)
            return {"candidates": [{"content": {"parts": [{"text": '{"value": 3}'}]}}],
                    "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 2}}
        with tempfile.TemporaryDirectory() as directory:
            gateway = GeminiGateway("secret", "test", transport=transport, cache_dir=directory)
            self.assertEqual(gateway.generate_json("p", system="s", schema=schema), {"value": 3})
            self.assertEqual(gateway.generate_json("p", system="s", schema=schema, replay=True), {"value": 3})
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["generationConfig"]["responseJsonSchema"], schema)
            with self.assertRaises(CacheMiss):
                gateway.generate("p", system="different", schema=schema, replay=True)
            self.assertNotIn("secret", "".join(p.read_text() for p in Path(directory).iterdir()))
        invalid = GeminiGateway("secret", "test", attempts=1, transport=lambda *args: {
            "candidates": [{"content": {"parts": [{"text": '{"value": true}'}]}}]})
        with self.assertRaises(SchemaValidationError):
            invalid.generate_json("p", schema=schema)

    def test_forced_failure_is_bounded_and_logged(self):
        from twinrun.ledger import Ledger
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "ledger.jsonl", "run", "M1", {})
            gateway = GeminiGateway("secret", "test", transport=lambda *a: self.fail("network"),
                                    ledger=ledger)
            with patch.dict("os.environ", {"TWINRUN_FORCE_429": "1"}), patch("twinrun.gateway.time.sleep"):
                with self.assertRaises(GeminiUnavailable):
                    gateway.generate("private prompt")
            rows = [json.loads(line) for line in ledger.path.read_text().splitlines()]
            self.assertEqual([r["status"] for r in rows], ["retry"] * 4 + ["failed"])
            self.assertNotIn("private prompt", ledger.path.read_text())

    def test_retry_after_and_usage_cost(self):
        from twinrun.ledger import Ledger
        calls = []
        def transport(*args):
            calls.append(1)
            if len(calls) == 1:
                raise GeminiUnavailable("rate limit", status_code=429, retry_after="2")
            return {"candidates": [{"content": {"parts": [{"text": "ok"}]}}],
                    "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 50}}
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "ledger.jsonl", "run", "M1", {})
            gateway = GeminiGateway("secret", "test", transport=transport, ledger=ledger,
                                    pricing={"input_per_million": 1, "output_per_million": 2})
            with patch("twinrun.gateway.time.sleep") as sleep:
                self.assertEqual(gateway.generate("p"), "ok")
            sleep.assert_called_once_with(2.0)
            row = json.loads(ledger.path.read_text().splitlines()[-1])
            self.assertAlmostEqual(row["cost_usd"], .0002)
            self.assertEqual(row["output_tokens"], 50)

    def test_every_request_dimension_changes_cache_key(self):
        from twinrun.gateway import CacheMiss
        response = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        with tempfile.TemporaryDirectory() as directory:
            gateway = GeminiGateway("secret", "test", transport=lambda *a: response, cache_dir=directory)
            gateway.generate("p", system="s", schema={"type": "object"}, generation_config={"temperature": 0})
            for changes in ({"prompt": "q"}, {"system": "other"}, {"schema": {"type": "object", "minProperties": 1}},
                            {"generation_config": {"temperature": 1}}):
                args = {"prompt": "p", "system": "s", "schema": {"type": "object"},
                        "generation_config": {"temperature": 0}, **changes}
                with self.subTest(changes=changes), self.assertRaises(CacheMiss):
                    gateway.generate(**args, replay=True)
            other = GeminiGateway("secret", "other", cache_dir=directory,
                                  transport=lambda *a: self.fail("replay network"))
            with self.assertRaises(CacheMiss):
                other.generate("p", replay=True)

    def test_timeout_retries_and_nonretryable_http_fails_fast(self):
        from urllib.error import HTTPError
        from twinrun.gateway import GeminiRequestError
        with patch("twinrun.gateway.time.sleep") as sleep:
            gateway = GeminiGateway("secret", "test", transport=lambda *a: (_ for _ in ()).throw(TimeoutError()))
            with self.assertRaises(GeminiUnavailable):
                gateway.generate("p")
            self.assertEqual(sleep.call_count, 4)
            self.assertTrue(all(0 <= call.args[0] <= min(30, 2 ** i)
                                for i, call in enumerate(sleep.call_args_list)))
        with patch("twinrun.gateway.time.sleep") as sleep:
            gateway = GeminiGateway("secret", "test", transport=lambda *a: (_ for _ in ()).throw(
                HTTPError("url", 400, "secret", {}, None)))
            with self.assertRaises(GeminiRequestError):
                gateway.generate("p")
            sleep.assert_not_called()

    def test_schema_failure_still_logs_usage(self):
        from twinrun.gateway import SchemaValidationError
        from twinrun.ledger import Ledger
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "ledger.jsonl", "r", "M", {})
            gateway = GeminiGateway("secret", "test", attempts=1, ledger=ledger, transport=lambda *a: {
                "candidates": [{"content": {"parts": [{"text": '{"x":false}'}]}}],
                "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}})
            with self.assertRaises(SchemaValidationError):
                gateway.generate_json("p", schema={"type": "object", "required": ["missing"]})
            row = json.loads(ledger.path.read_text())
            self.assertEqual(row["status"], "failed")
            self.assertEqual(row["input_tokens"], 7)
            self.assertEqual(row["output_tokens"], 3)

    def test_malformed_responses_are_typed_logged_failures(self):
        from twinrun.gateway import GeminiRequestError
        from twinrun.ledger import Ledger
        for response in ([], None, {}, {"candidates": []}, {"usageMetadata": None}):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as directory:
                ledger = Ledger(Path(directory) / "ledger.jsonl", "r", "M", {})
                gateway = GeminiGateway("secret", "test", ledger=ledger, transport=lambda *a: response)
                with self.assertRaises(GeminiRequestError):
                    gateway.generate("p")
                self.assertEqual(json.loads(ledger.path.read_text())["status"], "failed")

    def test_default_transport_timeout_is_configurable(self):
        import io
        with patch("twinrun.gateway.urlopen", return_value=io.StringIO(
                '{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}')) as urlopen:
            self.assertEqual(GeminiGateway("secret", "test", timeout=7).generate("p"), "ok")
            self.assertEqual(urlopen.call_args.kwargs["timeout"], 7)

    def test_constructor_replay_is_keyless_and_cannot_enable_network(self):
        from twinrun.gateway import CacheMiss
        response = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        with tempfile.TemporaryDirectory() as directory:
            GeminiGateway("secret", "test", transport=lambda *a: response,
                          cache_dir=directory).generate_json("p")
            with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
                gateway = GeminiGateway("", "test", replay=True, cache_dir=directory,
                                        transport=lambda *a: self.fail("replay network"))
            self.assertEqual(gateway.generate_json("p", replay=False), {})
            with self.assertRaises(CacheMiss):
                gateway.generate("missing", replay=False)

    def test_schema_and_json_failures_retry_with_usage_then_succeed(self):
        from twinrun.ledger import Ledger
        schema = {"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"]}
        for invalid in ('{"value":true}', "not JSON", ""):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as directory:
                texts = iter([invalid, '{"value":3}'])
                def transport(*args):
                    return {"candidates": [{"content": {"parts": [{"text": next(texts)}]}}],
                            "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}
                ledger = Ledger(Path(directory) / "ledger.jsonl", "r", "M", {})
                gateway = GeminiGateway("secret", "test", transport=transport, ledger=ledger)
                with patch("twinrun.gateway.time.sleep") as sleep:
                    self.assertEqual(gateway.generate_json("p", schema=schema), {"value": 3})
                rows = [json.loads(line) for line in ledger.path.read_text().splitlines()]
                self.assertEqual([row["status"] for row in rows], ["retry", "ok"])
                self.assertEqual([row["attempt"] for row in rows], [1, 2])
                self.assertEqual([(row["input_tokens"], row["output_tokens"]) for row in rows], [(7, 3)] * 2)
                self.assertEqual(rows[0]["error"], "SchemaValidationError")
                sleep.assert_called_once()

    def test_schema_exhaustion_is_typed_and_defaults_to_five_attempts(self):
        from twinrun.gateway import SchemaValidationError
        from twinrun.ledger import Ledger
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "ledger.jsonl", "r", "M", {})
            gateway = GeminiGateway("secret", "test", ledger=ledger, transport=lambda *a: {
                "candidates": [{"content": {"parts": [{"text": "not JSON"}]}}],
                "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}})
            with patch("twinrun.gateway.time.sleep") as sleep, self.assertRaises(SchemaValidationError):
                gateway.generate_json("p")
            rows = [json.loads(line) for line in ledger.path.read_text().splitlines()]
            self.assertEqual([row["status"] for row in rows], ["retry"] * 4 + ["failed"])
            self.assertEqual([row["attempt"] for row in rows], [1, 2, 3, 4, 5])
            self.assertTrue(all(row["input_tokens"] == 7 and row["output_tokens"] == 3 for row in rows))
            self.assertEqual(sleep.call_count, 4)

    def test_retry_after_is_capped_by_configured_max_delay(self):
        for header in ("999999", "Fri, 01 Jan 2100 00:00:00 GMT", "inf"):
            with self.subTest(header=header):
                gateway = GeminiGateway("secret", "test", attempts=2, max_delay=3,
                                        transport=lambda *a: (_ for _ in ()).throw(
                                            GeminiUnavailable(status_code=429, retry_after=header)))
                with patch("twinrun.gateway.time.sleep") as sleep, self.assertRaises(GeminiUnavailable):
                    gateway.generate("p")
                sleep.assert_called_once_with(3)

    def test_usage_counts_must_be_nonnegative_integers(self):
        from twinrun.gateway import GeminiRequestError
        from twinrun.ledger import Ledger
        for field in ("promptTokenCount", "candidatesTokenCount"):
            for value in (-1, True, 1.5, "3", None, float("nan")):
                with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as directory:
                    ledger = Ledger(Path(directory) / "ledger.jsonl", "r", "M", {})
                    gateway = GeminiGateway("secret", "test", ledger=ledger, transport=lambda *a: {
                        "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
                        "usageMetadata": {field: value}})
                    with patch("twinrun.gateway.time.sleep") as sleep, self.assertRaises(GeminiRequestError):
                        gateway.generate("p")
                    self.assertEqual(json.loads(ledger.path.read_text())["status"], "failed")
                    sleep.assert_not_called()


class DailyQuotaTests(unittest.TestCase):
    def test_per_day_quota_fails_fast_without_retrying(self):
        from twinrun.gateway import GeminiGateway, QuotaExhausted
        calls = []
        def transport(url, headers, payload):
            calls.append(1)
            raise QuotaExhausted("Gemini daily quota exhausted (HTTP 429, per-day limit)")
        gateway = GeminiGateway("k", "gemini-test", transport=transport, attempts=5, base_delay=0)
        with self.assertRaises(QuotaExhausted):
            gateway.generate("hi")
        self.assertEqual(len(calls), 1)
