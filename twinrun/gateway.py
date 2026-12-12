"""The sole Gemini boundary: bounded requests, validated output and offline replay."""

import hashlib
import json
import math
import os
import random
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class GeminiUnavailable(Exception):
    """A transient service or network failure."""

    def __init__(self, message="Gemini unavailable", *, status_code=None, retry_after=None):
        super().__init__(message)
        self.status_code, self.retry_after = status_code, retry_after


class GeminiRequestError(ValueError):
    """A non-retryable request or response error."""


class SchemaValidationError(GeminiRequestError):
    """The proposed output does not meet the requested JSON schema."""


class QuotaExhausted(GeminiRequestError):
    """A daily (per-day) quota is spent: retrying before the reset only wastes time."""


class CacheMiss(GeminiRequestError):
    """Offline replay has no validated response for this exact request."""


def _anthropic_transport(url, headers, payload, *, timeout=30):
    """Claude Messages API through the official SDK. The gateway owns retries, so the SDK's are off."""
    try:
        import anthropic
    except ImportError:
        raise GeminiRequestError("The anthropic provider needs the 'anthropic' package (pip install anthropic)") from None
    client = anthropic.Anthropic(api_key=headers.get("x-api-key") or None, base_url=url or None,
                                 max_retries=0, timeout=timeout)
    try:
        message = client.messages.create(**payload)
    except anthropic.RateLimitError as exc:
        body = str(getattr(exc, "body", "") or exc)
        if _DAILY_QUOTA.search(body):
            raise QuotaExhausted("Anthropic daily quota exhausted (HTTP 429)") from None
        raise GeminiUnavailable("Anthropic HTTP 429", status_code=429,
                                retry_after=exc.response.headers.get("retry-after")) from None
    except anthropic.APIStatusError as exc:
        if exc.status_code >= 500:
            raise GeminiUnavailable(f"Anthropic HTTP {exc.status_code}", status_code=exc.status_code) from None
        raise GeminiRequestError(f"Anthropic HTTP {exc.status_code}") from None
    except anthropic.APIConnectionError:
        raise GeminiUnavailable("Anthropic network unavailable") from None
    if message.stop_reason == "refusal":
        raise GeminiRequestError("Anthropic declined the request (stop_reason: refusal)")
    return {"text": "".join(block.text for block in message.content if block.type == "text"),
            "usage": {"input_tokens": message.usage.input_tokens, "output_tokens": message.usage.output_tokens}}


def _transport(url, headers, payload, *, timeout=30):
    request = Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code == 429:
            try:
                body = exc.read(4096).decode("utf-8", "replace")
            except Exception:
                body = ""
            if _DAILY_QUOTA.search(body):
                raise QuotaExhausted("Gemini daily quota exhausted (HTTP 429, per-day limit)") from None
        if exc.code == 429 or 500 <= exc.code <= 599:
            raise GeminiUnavailable(f"Gemini HTTP {exc.code}", status_code=exc.code,
                                    retry_after=exc.headers.get("Retry-After") if exc.headers else None) from None
        raise GeminiRequestError(f"Gemini HTTP {exc.code}") from None
    except URLError as exc:
        raise GeminiUnavailable("Gemini network unavailable") from None


def validate_schema(value, schema, root=None):
    """Validate the structured-output JSON Schema vocabulary locally.

    Unknown validation keywords fail closed rather than silently weakening checks.
    Local references are supported; remote references are never fetched.
    """
    root = schema if root is None else root
    if isinstance(schema, bool):
        if not schema:
            raise SchemaValidationError("JSON schema rejected value")
        return
    if not isinstance(schema, dict):
        raise SchemaValidationError("Invalid JSON schema")
    annotations = {"title", "description", "default", "examples", "$schema", "$id", "$defs",
                   "definitions", "$comment", "readOnly", "writeOnly", "deprecated"}
    keywords = {"type", "enum", "const", "properties", "required", "additionalProperties",
                "items", "prefixItems", "minItems", "maxItems", "uniqueItems", "minLength",
                "maxLength", "pattern", "minimum", "maximum", "exclusiveMinimum",
                "exclusiveMaximum", "multipleOf", "anyOf", "oneOf", "allOf", "not", "$ref",
                "minProperties", "maxProperties"}
    if set(schema) - annotations - keywords:
        raise SchemaValidationError("Unsupported JSON schema keyword")
    if "$ref" in schema:
        reference = schema["$ref"]
        if not isinstance(reference, str) or not reference.startswith("#/"):
            raise SchemaValidationError("Only local schema references are supported")
        target = root
        try:
            for part in reference[2:].split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
            validate_schema(value, target, root)
        except (KeyError, TypeError, RecursionError):
            raise SchemaValidationError("Invalid or recursive schema reference") from None
    def matches(candidate):
        try:
            validate_schema(value, candidate, root)
            return True
        except SchemaValidationError:
            return False
    for keyword in ("allOf", "anyOf", "oneOf"):
        if keyword in schema:
            count = sum(matches(candidate) for candidate in schema[keyword])
            if (keyword == "allOf" and count != len(schema[keyword])
                    or keyword == "anyOf" and count == 0 or keyword == "oneOf" and count != 1):
                raise SchemaValidationError("JSON schema alternatives failed")
    if "not" in schema and matches(schema["not"]):
        raise SchemaValidationError("JSON schema negation failed")
    types = {"object": lambda v: isinstance(v, dict), "array": lambda v: isinstance(v, list),
             "string": lambda v: isinstance(v, str), "boolean": lambda v: type(v) is bool,
             "integer": lambda v: type(v) is int or type(v) is float and math.isfinite(v) and v.is_integer(),
             "number": lambda v: type(v) in (int, float) and math.isfinite(v),
             "null": lambda v: v is None}
    if "type" in schema:
        expected = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if any(kind not in types for kind in expected) or not any(types[kind](value) for kind in expected):
            raise SchemaValidationError("JSON schema type mismatch")
    def equal(left, right):
        # JSON booleans are not numeric enum values.
        return type(left) is type(right) and left == right if isinstance(left, bool) or isinstance(right, bool) else left == right
    if "enum" in schema and not any(equal(value, candidate) for candidate in schema["enum"]):
        raise SchemaValidationError("JSON schema enum mismatch")
    if "const" in schema and not equal(value, schema["const"]):
        raise SchemaValidationError("JSON schema constant mismatch")
    if isinstance(value, dict):
        if any(key not in value for key in schema.get("required", [])):
            raise SchemaValidationError("JSON schema required property missing")
        for key, item in value.items():
            definition = schema.get("properties", {}).get(key, schema.get("additionalProperties", True))
            validate_schema(item, definition, root)
        if len(value) < schema.get("minProperties", 0) or len(value) > schema.get("maxProperties", math.inf):
            raise SchemaValidationError("JSON schema property count mismatch")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", math.inf):
            raise SchemaValidationError("JSON schema array length mismatch")
        if schema.get("uniqueItems") and any(value[i] == value[j] for i in range(len(value)) for j in range(i)):
            raise SchemaValidationError("JSON schema duplicate item")
        prefix = schema.get("prefixItems", [])
        for index, item in enumerate(value):
            validate_schema(item, prefix[index] if index < len(prefix) else schema.get("items", True), root)
    if isinstance(value, str):
        if (len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", math.inf)
                or "pattern" in schema and not re.search(schema["pattern"], value)):
            raise SchemaValidationError("JSON schema string constraint failed")
    if type(value) in (int, float):
        if (not math.isfinite(value) or value < schema.get("minimum", -math.inf)
                or value > schema.get("maximum", math.inf)
                or "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]
                or "exclusiveMaximum" in schema and value >= schema["exclusiveMaximum"]
                or "multipleOf" in schema and not math.isclose(value / schema["multipleOf"], round(value / schema["multipleOf"]))):
            raise SchemaValidationError("JSON schema numeric constraint failed")


def _json(text):
    try:
        return json.loads(text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (ValueError, TypeError):
        raise SchemaValidationError("Gemini response is not valid JSON") from None


# OpenAI-compatible providers: (base URL, API-key variable). Gemini keeps its native API.
PROVIDERS = {
    "gemini": (None, "GEMINI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "omniroute": ("http://localhost:20128/v1", "OMNIROUTE_API_KEY"),
    "openai-compatible": (None, "LLM_API_KEY"),
    "anthropic": ("https://api.anthropic.com", "ANTHROPIC_API_KEY"),
}
KEY_VARIABLES = tuple(variable for _, variable in PROVIDERS.values())
_DAILY_QUOTA = re.compile(r"per[\s_-]?day|daily|\bRPD\b|\bTPD\b", re.IGNORECASE)


def provider_settings(environ=None):
    """Resolve (provider, base_url, key_variable, model) from TWINRUN_* / GEMINI_* variables."""
    environ = os.environ if environ is None else environ
    provider = (environ.get("TWINRUN_PROVIDER") or "gemini").strip().lower()
    if provider not in PROVIDERS:
        raise ValueError(f"unknown TWINRUN_PROVIDER {provider!r}; choose one of {', '.join(PROVIDERS)}")
    base_url, key_variable = PROVIDERS[provider]
    base_url = (environ.get("TWINRUN_BASE_URL") or base_url or "").rstrip("/")
    if provider not in {"gemini", "anthropic"} and not base_url:
        raise ValueError("TWINRUN_BASE_URL is required for the openai-compatible provider")
    model = environ.get("TWINRUN_MODEL") or (environ.get("GEMINI_MODEL") if provider == "gemini" else "") or ""
    return provider, base_url, key_variable, model.strip()


def _strip_fences(text):
    match = re.fullmatch(r"\s*```(?:json)?\s*\n?(.*?)\n?```\s*", text, re.DOTALL)
    return match.group(1) if match else text


class GeminiGateway:
    def __init__(self, api_key, model, *, transport=_transport, attempts=5, cache_dir=None,
                 ledger=None, pricing=None, timeout=120, base_delay=1, max_delay=30,
                 max_attempts=None, replay=False, provider="gemini", base_url=None):
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider {provider!r}")
        api_key = api_key or os.environ.get(PROVIDERS[provider][1])
        # Gemini puts the model in the URL path; the others take ids like "org/model:free" in the body.
        pattern = r"[A-Za-z0-9.-]+" if provider == "gemini" else r"[A-Za-z0-9._:/-]+"
        resolved = (base_url or PROVIDERS[provider][0] or "")
        # A local proxy (OmniRoute, Ollama) may run without a key.
        local = provider != "gemini" and re.match(r"https?://(localhost|127\.0\.0\.1)[:/]", resolved) is not None
        if (not api_key and not replay and not local) or not model or not re.fullmatch(pattern, model):
            raise ValueError("API key and valid model are required")
        self.provider = provider
        self.base_url = (base_url or PROVIDERS[provider][0] or "").rstrip("/")
        attempts = attempts if max_attempts is None else max_attempts
        if type(attempts) is not int or attempts < 1 or timeout <= 0 or base_delay < 0 or max_delay < 0:
            raise ValueError("invalid retry or timeout settings")
        self.api_key, self.model, self.transport, self.attempts = api_key, model, transport, attempts
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.ledger, self.pricing = ledger, pricing or {}
        self.timeout, self.base_delay, self.max_delay = timeout, base_delay, max_delay
        self.replay = bool(replay)

    def _record(self, stage, **fields):
        if self.ledger is not None:
            self.ledger.record(stage, **fields)

    def generate(self, prompt, *, system="", schema=None, generation_config=None,
                 replay=False, stage="translate", unit=""):
        replay = bool(replay or self.replay)
        config = dict(generation_config or {})
        identity = [self.model, system, prompt, config, schema]
        if self.provider != "gemini":
            identity = [self.provider, *identity]   # Gemini keeps its existing cache keys
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":"),
                                          allow_nan=False).encode()).hexdigest()
        path = self.cache_dir / f"{digest}.json" if self.cache_dir else None
        common = {"model_id": self.model, "prompt_hash": digest, "unit": unit}
        if path is not None and path.exists():
            try:
                cached = json.loads(path.read_text())
                text = cached["text"]
                if not isinstance(text, str):
                    raise ValueError()
                if schema is not None:
                    validate_schema(_json(text), schema)
            except (ValueError, KeyError, TypeError):
                self._record(stage, **common, attempt=0, status="failed", error="InvalidCache")
                raise SchemaValidationError("Cached response is invalid") from None
            self._record(stage, **common, attempt=0, status="replayed" if replay else "cached",
                         prerecorded=bool(replay), input_tokens=0, output_tokens=0, cost_usd=0, latency_ms=0,
                         original_input_tokens=cached.get("input_tokens", 0),
                         original_output_tokens=cached.get("output_tokens", 0))
            return text
        if replay:
            self._record(stage, **common, attempt=0, status="failed", error="CacheMiss", prerecorded=True)
            raise CacheMiss("No cached response for offline replay")
        if self.provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            if system:
                payload["systemInstruction"] = {"parts": [{"text": system}]}
            if schema is not None:
                config.update(responseMimeType="application/json", responseJsonSchema=schema)
            if config:
                payload["generationConfig"] = config
        elif self.provider == "anthropic":
            url, headers, payload = self._anthropic_request(prompt, system, schema, config)
        else:
            url, headers, payload = self._openai_request(prompt, system, schema, config)
        transport = self.transport
        if transport is _transport and self.provider == "anthropic":
            transport = _anthropic_transport
        for attempt in range(self.attempts):
            started = time.monotonic()
            usage_fields = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0}
            try:
                if os.environ.get("TWINRUN_FORCE_429") == "1":
                    raise GeminiUnavailable("Gemini HTTP 429", status_code=429)
                result = (transport(url, headers, payload, timeout=self.timeout)
                          if transport in (_transport, _anthropic_transport) else transport(url, headers, payload))
                if self.provider == "gemini":
                    usage = result.get("usageMetadata", {})
                    inputs, outputs = usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0)
                elif self.provider == "anthropic":
                    usage = result.get("usage") or {}
                    inputs, outputs = usage.get("input_tokens", 0) or 0, usage.get("output_tokens", 0) or 0
                else:
                    usage = result.get("usage") or {}
                    inputs, outputs = usage.get("prompt_tokens", 0) or 0, usage.get("completion_tokens", 0) or 0
                if any(type(count) is not int or count < 0 for count in (inputs, outputs)):
                    raise GeminiRequestError("Gemini usage counts must be nonnegative integers")
                rates = [self.pricing.get("input_per_million"), self.pricing.get("output_per_million")]
                cost = ((inputs * rates[0] + outputs * rates[1]) / 1_000_000
                        if all(type(rate) in (int, float) and math.isfinite(rate) and rate >= 0 for rate in rates) else None)
                usage_fields = {"input_tokens": inputs, "output_tokens": outputs, "cost_usd": cost}
                try:
                    if self.provider == "gemini":
                        text = "".join(part["text"] for part in result["candidates"][0]["content"]["parts"]
                                       if "text" in part)
                    elif self.provider == "anthropic":
                        text = _strip_fences(result["text"])
                    else:
                        text = _strip_fences(result["choices"][0]["message"]["content"] or "")
                    if not text and schema is None:
                        raise ValueError()
                except (KeyError, IndexError, TypeError) as exc:
                    raise GeminiRequestError("Gemini response did not contain text") from None
                if schema is not None:
                    validate_schema(_json(text), schema)
                self._record(stage, **common, attempt=attempt + 1, status="ok",
                             **usage_fields,
                             latency_ms=(time.monotonic() - started) * 1000)
                if path is not None and (not self.api_key or self.api_key not in text):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    # Atomic rename prevents a concurrent reader observing half a response.
                    import tempfile
                    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
                        json.dump({"text": text, "input_tokens": usage_fields["input_tokens"],
                                   "output_tokens": usage_fields["output_tokens"]}, stream)
                        temporary = stream.name
                    os.replace(temporary, path)
                return text
            except QuotaExhausted:
                self._record(stage, **common, attempt=attempt + 1, status="failed",
                             error="QuotaExhausted:HTTP 429 per-day", latency_ms=(time.monotonic() - started) * 1000)
                raise
            except SchemaValidationError:
                exhausted = attempt + 1 == self.attempts
                self._record(stage, **common, attempt=attempt + 1,
                             status="failed" if exhausted else "retry", **usage_fields,
                             error="SchemaValidationError", latency_ms=(time.monotonic() - started) * 1000)
                if exhausted:
                    raise
                time.sleep(random.uniform(0, min(self.max_delay, self.base_delay * 2 ** attempt)))
            except (GeminiUnavailable, TimeoutError, ConnectionError, URLError, HTTPError) as exc:
                status_code = getattr(exc, "status_code", getattr(exc, "code", None))
                retryable = status_code is None or status_code == 429 or 500 <= status_code <= 599
                exhausted = attempt + 1 == self.attempts or not retryable
                self._record(stage, **common, attempt=attempt + 1,
                             **usage_fields,
                             status="failed" if exhausted else "retry",
                             error=f"{type(exc).__name__}" + (f":HTTP {status_code}" if status_code else ""),
                             latency_ms=(time.monotonic() - started) * 1000)
                if exhausted:
                    if isinstance(exc, HTTPError):
                        exc.close()
                    if not retryable:
                        raise GeminiRequestError(f"Gemini HTTP {status_code}") from None
                    raise GeminiUnavailable("Gemini unavailable after bounded retries",
                                            status_code=status_code) from None
                retry_after = getattr(exc, "retry_after", None)
                if retry_after is None and isinstance(exc, HTTPError) and exc.headers:
                    retry_after = exc.headers.get("Retry-After")
                if isinstance(exc, HTTPError):
                    exc.close()
                delay = random.uniform(0, min(self.max_delay, self.base_delay * 2 ** attempt))
                if retry_after is not None:
                    try:
                        delay = max(0, float(retry_after))
                    except (TypeError, ValueError):
                        try:
                            delay = max(0, (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds())
                        except (TypeError, ValueError, OverflowError):
                            pass
                time.sleep(min(self.max_delay, delay))
            except (ValueError, TypeError, AttributeError, KeyError, IndexError, ArithmeticError, re.error) as exc:
                self._record(stage, **common, attempt=attempt + 1, status="failed",
                             **usage_fields,
                             error=type(exc).__name__, latency_ms=(time.monotonic() - started) * 1000)
                if isinstance(exc, GeminiRequestError):
                    raise
                raise GeminiRequestError("Gemini response was invalid") from None

    def _anthropic_request(self, prompt, system, schema, config):
        """Claude Messages request. The schema is stated in the instructions and validated locally,
        as for the OpenAI-compatible providers. Sampling parameters are not sent: current Claude
        models reject temperature/top_p, and thinking depth is the model's own default."""
        if schema is not None:
            system = (system + "\n\n" if system else "") + (
                "Reply with one JSON object only, no prose or code fences, matching this JSON Schema:\n"
                + json.dumps(schema, separators=(",", ":")))
        payload = {"model": self.model, "max_tokens": max(16000, int(config.get("maxOutputTokens") or 0)),
                   "messages": [{"role": "user", "content": prompt}]}
        if system:
            payload["system"] = system
        return self.base_url, {"x-api-key": self.api_key or ""}, payload

    def _openai_request(self, prompt, system, schema, config):
        """Chat-completions request for Groq, OpenRouter, OmniRoute or any compatible endpoint."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if self.provider == "openrouter":
            headers["X-Title"] = "TwinRun"
        if schema is not None:
            # Not every model enforces response_format, so the schema is also stated in the
            # instructions; the response is validated locally either way.
            system = (system + "\n\n" if system else "") + (
                "Reply with one JSON object only, no prose or code fences, matching this JSON Schema:\n"
                + json.dumps(schema, separators=(",", ":")))
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        payload = {"model": self.model, "messages": messages}
        names = {"temperature": "temperature", "topP": "top_p", "maxOutputTokens": "max_tokens", "seed": "seed"}
        payload.update({names[key]: value for key, value in config.items() if key in names})
        if schema is not None:
            payload["response_format"] = {"type": "json_schema",
                                          "json_schema": {"name": "twinrun", "schema": schema, "strict": False}}
        return f"{self.base_url}/chat/completions", headers, payload

    def generate_json(self, prompt, *, system="", schema=None, generation_config=None,
                      replay=False, stage="translate", unit=""):
        schema = {"type": "object"} if schema is None else schema
        text = self.generate(prompt, system=system, schema=schema, generation_config=generation_config,
                             replay=replay, stage=stage, unit=unit)
        result = _json(text)
        if not isinstance(result, dict):
            raise SchemaValidationError("JSON response must be an object")
        return result
