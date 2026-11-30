import json
import logging
from collections.abc import Iterator

import openai
from openai import OpenAI

from ..ports import LanguageModel, ModelUnavailableError

logger = logging.getLogger(__name__)


class GatewayLanguageModel(LanguageModel):
    """The only component that talks to the AI gateway (OpenAI-compatible API, logical capability names).

    Retries and fallbacks belong to the gateway, so the client never retries: retries configured
    in more than one layer multiply each other.
    """

    def __init__(self, base_url: str, api_key: str, max_output_tokens: int, client: OpenAI | None = None):
        self._client = client or OpenAI(base_url=f"{base_url}/v1", api_key=api_key, max_retries=0)
        self._max_output_tokens = max_output_tokens

    def complete(self, capability: str, task: str, content: str, timeout_seconds: float) -> str:
        try:
            response = self._client.chat.completions.create(
                **self._request(capability, task, content), timeout=timeout_seconds)
        except openai.OpenAIError as error:
            raise self._unavailable(capability, error) from error
        return response.choices[0].message.content

    def stream(self, capability: str, task: str, content: str, timeout_seconds: float) -> Iterator[str]:
        try:
            chunks = self._client.chat.completions.create(
                **self._request(capability, task, content), stream=True, timeout=timeout_seconds)
            for chunk in chunks:
                text = chunk.choices[0].delta.content if chunk.choices else None
                if text:
                    yield text
        except openai.OpenAIError as error:
            raise self._unavailable(capability, error) from error

    def _request(self, capability: str, task: str, content: str) -> dict:
        return {
            "model": capability,
            "max_tokens": self._max_output_tokens,
            "messages": [{"role": "user", "content": f"TASK: {task}\n{content}"}],
        }

    @staticmethod
    def _unavailable(capability: str, error: openai.OpenAIError) -> ModelUnavailableError:
        status = getattr(error, "status_code", None)
        logger.warning(json.dumps({"event": "gateway_call_failed", "capability": capability,
                                   "error": type(error).__name__, "status": status}))
        return ModelUnavailableError(f"{capability}: {type(error).__name__}" + (f" ({status})" if status else ""))
