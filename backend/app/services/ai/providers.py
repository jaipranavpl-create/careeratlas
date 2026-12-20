"""
LLM provider adapters: Gemini (primary), OpenAI (optional fallback), Mock (tests/dev).

Security:
  * API keys come only from environment variables and are sent in request HEADERS
    (never in URLs, so they cannot leak into access logs or exception messages).
  * Exceptions are re-raised as ProviderError with a short, key-free reason.
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from typing import Optional

import requests


class ProviderError(Exception):
    def __init__(self, reason: str, retryable: bool = False, status: str = "error"):
        super().__init__(reason)
        self.reason = reason
        self.retryable = retryable
        self.status = status  # error | timeout | rate_limited | invalid_output


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    attempts: int = 1
    meta: dict = field(default_factory=dict)


class BaseProvider:
    name = "base"

    def __init__(self, api_key: str, model: str, timeout: float = 30.0, max_retries: int = 2):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.model)

    def _request(self, system: str, user: str, schema: Optional[dict], max_tokens: int, temperature: float) -> LLMResult:
        raise NotImplementedError

    def generate(self, system: str, user: str, schema: Optional[dict] = None, max_tokens: int = 1200,
                 temperature: float = 0.3, deadline: Optional[float] = None) -> LLMResult:
        """Call the provider with retries (exponential backoff + jitter) on retryable failures.

        deadline: time.monotonic() value after which no new attempt starts; each attempt's HTTP
        timeout is also shortened so the whole call ends by then."""
        last: Optional[ProviderError] = None
        base_timeout = self.timeout
        for attempt in range(self.max_retries + 1):
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining < 2.0:
                    last = last or ProviderError("time budget exhausted", retryable=False, status="timeout")
                    break
                self.timeout = max(1.0, min(base_timeout, remaining))
            t0 = time.perf_counter()
            try:
                res = self._request(system, user, schema, max_tokens, temperature)
                res.latency_ms = int((time.perf_counter() - t0) * 1000)
                res.attempts = attempt + 1
                self.timeout = base_timeout
                return res
            except ProviderError as exc:
                last = exc
                if not exc.retryable or attempt == self.max_retries:
                    break
                wait = min(float(exc.__dict__.get("retry_after") or (0.6 * (2 ** attempt) + random.uniform(0, 0.3))), 8.0)
                if deadline is not None and time.monotonic() + wait > deadline - 2.0:
                    break  # waiting would blow the budget: let the caller fall back instead
                time.sleep(wait)
        self.timeout = base_timeout
        raise last or ProviderError("no attempt was made", retryable=False)


def _http_error(resp: requests.Response) -> ProviderError:
    code = resp.status_code
    if code == 429:
        err = ProviderError(f"HTTP 429 rate limited", retryable=True, status="rate_limited")
        ra = resp.headers.get("Retry-After")
        if ra and ra.isdigit():
            err.retry_after = int(ra)  # type: ignore[attr-defined]
        return err
    if code >= 500:
        return ProviderError(f"HTTP {code} server error", retryable=True)
    return ProviderError(f"HTTP {code}", retryable=False)


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    try:
        resp = requests.post(url, headers=headers, json=body, timeout=(5, timeout))
    except requests.Timeout:
        raise ProviderError("timeout", retryable=True, status="timeout") from None
    except requests.RequestException as exc:
        raise ProviderError(f"network error: {type(exc).__name__}", retryable=True) from None
    if not resp.ok:
        raise _http_error(resp)
    try:
        return resp.json()
    except ValueError:
        raise ProviderError("non-JSON response", retryable=True) from None


class GeminiProvider(BaseProvider):
    name = "gemini"
    BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def _request(self, system, user, schema, max_tokens, temperature):
        body: dict = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if schema is not None:
            body["generationConfig"]["responseMimeType"] = "application/json"
        data = _post(
            f"{self.BASE}/{self.model}:generateContent",
            {"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            body,
            self.timeout,
        )
        try:
            cand = data["candidates"][0]
            text = "".join(p.get("text", "") for p in cand["content"]["parts"]).strip()
        except (KeyError, IndexError, TypeError):
            reason = (data.get("promptFeedback") or {}).get("blockReason") or "empty candidate"
            raise ProviderError(f"no content ({reason})", retryable=False, status="invalid_output") from None
        usage = data.get("usageMetadata") or {}
        return LLMResult(
            text=text, provider=self.name, model=self.model,
            input_tokens=int(usage.get("promptTokenCount", 0) or 0),
            output_tokens=int(usage.get("candidatesTokenCount", 0) or 0),
            meta={"finishReason": cand.get("finishReason")},
        )


class OpenAIProvider(BaseProvider):
    name = "openai"
    URL = "https://api.openai.com/v1/chat/completions"

    def _request(self, system, user, schema, max_tokens, temperature):
        body: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if schema is not None:
            body["response_format"] = {"type": "json_object"}
        data = _post(self.URL, {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}, body, self.timeout)
        try:
            text = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            raise ProviderError("no content", retryable=False, status="invalid_output") from None
        usage = data.get("usage") or {}
        return LLMResult(
            text=text, provider=self.name, model=self.model,
            input_tokens=int(usage.get("prompt_tokens", 0) or 0),
            output_tokens=int(usage.get("completion_tokens", 0) or 0),
        )


class MockProvider(BaseProvider):
    """Deterministic offline provider for development and automated tests.
    Behaviour can be steered with markers in the user prompt (tests only):
      [[mock:invalid]] -> returns malformed JSON, [[mock:error]] -> raises, [[mock:invent]] -> invents a metric."""
    name = "mock"

    @property
    def configured(self) -> bool:
        return True

    def _request(self, system, user, schema, max_tokens, temperature):
        if "[[mock:error]]" in user:
            raise ProviderError("mock failure", retryable=True)
        if "[[mock:invalid]]" in user:
            return LLMResult(text="{not json", provider=self.name, model="mock-1")
        feature = ""
        if "FEATURE:" in user:
            feature = user.split("FEATURE:", 1)[1].split("\n", 1)[0].strip()
        invent = "[[mock:invent]]" in user
        payload = MOCK_RESPONSES.get(feature, {"reply": "Mock assistant reply grounded in the supplied context."})
        payload = json.loads(json.dumps(payload))
        if invent and feature == "resume_review":
            payload["improvements"][0]["suggested"] = "Increased revenue by 340% across 12 regions"
        text = json.dumps(payload) if schema is not None else payload.get("reply", json.dumps(payload))
        return LLMResult(text=text, provider=self.name, model="mock-1", input_tokens=len(user) // 4, output_tokens=len(text) // 4)


MOCK_RESPONSES = {
    "resume_review": {
        "summary": "Solid technical foundation; impact statements could be more specific.",
        "strengths": ["Relevant core skills are listed clearly", "Employment history is in reverse-chronological order"],
        "weaknesses": ["Few measurable outcomes", "No summary tailored to a target role"],
        "improvements": [
            {"section": "Experience", "issue": "Bullet describes duties, not outcomes", "original": "", "suggested": "Built REST APIs for the internal ticketing tool; reduced [metric] by [X]%"},
        ],
        "ats_suggestions": ["Use standard section headings", "Mirror keywords from the target job description"],
    },
    "match_explanation": {
        "headline": "Good overlap on core skills; a few tools are missing.",
        "why_it_fits": ["Most required skills are already on your profile"],
        "gaps": ["One or more required tools are not on your resume"],
        "next_steps": ["Add a project that uses the missing tool"],
    },
    "skill_gap_roadmap": {
        "target_role": "Target role",
        "phases": [
            {"title": "Foundations", "weeks": 4, "goals": ["Learn the missing core skill"], "resources": ["Official documentation"]},
            {"title": "Build", "weeks": 4, "goals": ["Ship one portfolio project"], "resources": ["Project-based course"]},
        ],
        "notes": "Timeline assumes about 8 hours per week.",
    },
    "interview_prep": {
        "role": "Target role",
        "technical_questions": ["Explain a project you built end to end."],
        "behavioural_questions": ["Tell me about a time you handled a deadline under pressure."],
        "topics_to_revise": ["Core fundamentals of the role"],
        "questions_to_ask": ["How is success measured in the first 90 days?"],
    },
}
