"""AI provider protocol and Gemini implementation."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Protocol, Type

from pydantic import BaseModel

logger = logging.getLogger(__name__)


@dataclass
class AIResult:
    provider: str
    model: str
    raw_output: str
    parsed_output: Any
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None


class AIProvider(Protocol):
    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[BaseModel],
        temperature: float = 0.2,
        max_output_tokens: int = 8192,
    ) -> AIResult: ...


class GeminiProvider:
    """Wraps google-genai SDK. SDK usage stays entirely inside this class."""

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash") -> None:
        self._api_key = api_key
        self._model = model

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[BaseModel],
        temperature: float = 0.2,
        max_output_tokens: int = 8192,
    ) -> AIResult:
        import asyncio
        import time
        start = time.monotonic()
        result = await asyncio.get_event_loop().run_in_executor(
            None,
            self._sync_generate,
            system_prompt,
            user_prompt,
            response_model,
            temperature,
            max_output_tokens,
        )
        latency_ms = int((time.monotonic() - start) * 1000)
        result.latency_ms = latency_ms
        return result

    def _sync_generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[BaseModel],
        temperature: float,
        max_output_tokens: int,
    ) -> AIResult:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self._api_key)
        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        response = client.models.generate_content(
            model=self._model,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                response_mime_type="application/json",
            ),
        )

        raw = response.text or ""
        parsed = self._parse(raw, response_model)

        usage = getattr(response, "usage_metadata", None)
        return AIResult(
            provider="gemini",
            model=self._model,
            raw_output=raw,
            parsed_output=parsed,
            input_tokens=getattr(usage, "prompt_token_count", None) if usage else None,
            output_tokens=getattr(usage, "candidates_token_count", None) if usage else None,
        )

    def _parse(self, raw: str, response_model: Type[BaseModel]) -> BaseModel | None:
        try:
            # Strip markdown code fences if present
            text = raw.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text
                text = text.rsplit("```", 1)[0]
            data = json.loads(text)
            return response_model.model_validate(data)
        except Exception as exc:
            logger.error("Failed to parse Gemini response: %s\nRaw: %s", exc, raw[:500])
            return None
