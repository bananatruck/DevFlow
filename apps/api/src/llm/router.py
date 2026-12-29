"""Asks DeepSeek or Kimi, both through the OpenAI chat format, and checks the answer's shape."""

import json
import logging
from dataclasses import dataclass
from typing import Literal, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from src.agent.prompts import SYSTEM
from src.config import Settings, get_settings

logger = logging.getLogger(__name__)
Answer = TypeVar("Answer", bound=BaseModel)
Profile = Literal["default", "fast", "quality"]
STRONG_STEPS = {"EXECUTE", "REPAIR"}  # writing code, unless the profile says otherwise


class ModelError(Exception):
    """No usable answer from any provider."""


@dataclass
class Provider:
    name: str
    url: str
    key: str
    fast: str
    strong: str


class ModelRouter:
    def __init__(
        self, settings: Settings, profile: Profile = "default", transport: httpx.AsyncBaseTransport | None = None
    ):
        self.settings = settings
        self.profile = profile
        self.tokens = 0
        self._transport = transport
        s = settings
        providers = [
            Provider(
                "deepseek", s.deepseek_base_url, s.deepseek_api_key, s.deepseek_model_fast, s.deepseek_model_strong
            ),
            Provider("kimi", s.kimi_base_url, s.kimi_api_key, s.kimi_model_fast, s.kimi_model_strong),
        ]
        providers.sort(key=lambda provider: provider.name != s.primary_provider)
        self.providers = [provider for provider in providers if provider.key]

    def _model(self, provider: Provider, step: str) -> str:
        strong = self.profile == "quality" or (self.profile == "default" and step in STRONG_STEPS)
        return provider.strong if strong else provider.fast

    async def _call(self, provider: Provider, step: str, messages: list[dict]) -> str:
        # Kimi refuses a temperature, and both think well with their own defaults.
        body = {"model": self._model(provider, step), "messages": messages}
        async with httpx.AsyncClient(transport=self._transport, timeout=self.settings.model_timeout_seconds) as client:
            answer = await client.post(
                f"{provider.url}/chat/completions", json=body, headers={"Authorization": f"Bearer {provider.key}"}
            )
        answer.raise_for_status()
        data = answer.json()
        self.tokens += (data.get("usage") or {}).get("total_tokens", 0)
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ModelError("the answer was cut off")
        return choice["message"].get("content") or ""

    async def ask(self, step: str, prompt: str, shape: type[Answer]) -> Answer:
        """Ask each provider with a key in turn. A malformed answer is sent back once for correction."""
        if not self.providers:
            raise ModelError("No model key. Set DEEPSEEK_API_KEY or KIMI_API_KEY in .env")
        problems = []
        for provider in self.providers:
            messages = [
                {"role": "system", "content": f"{SYSTEM}\n\nStep: {step}"},
                {"role": "user", "content": prompt},
            ]
            try:
                text = await self._call(provider, step, messages)
                try:
                    return _read(text, shape)
                except ValueError as error:
                    messages += [
                        {"role": "assistant", "content": text or "(empty)"},
                        {
                            "role": "user",
                            "content": f"That is not valid: {error}\nAnswer again with only the JSON object.",
                        },
                    ]
                    return _read(await self._call(provider, step, messages), shape)
            except httpx.HTTPStatusError as error:
                problems.append(f"{provider.name} answered {error.response.status_code}")
            except (httpx.HTTPError, ModelError, ValueError, KeyError, IndexError) as error:
                problems.append(f"{provider.name}: {error or type(error).__name__}")
            logger.warning("%s: %s", step, problems[-1])
        raise ModelError(f"No usable answer for {step.lower()}: {'; '.join(problems)}")


def _read[Answer: BaseModel](text: str, shape: type[Answer]) -> Answer:
    """The JSON object in an answer, with or without a code fence or words around it."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("there is no JSON object in it")
    try:
        return shape.model_validate(json.loads(text[start : end + 1], strict=False))
    except ValidationError as error:
        raise ValueError("; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())) from None


def make_router(profile: Profile = "default") -> ModelRouter:
    return ModelRouter(get_settings(), profile)
