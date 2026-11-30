import openai
from openai import OpenAI

from ..ports import LanguageModel, ModelUnavailableError


class GatewayLanguageModel(LanguageModel):
    """The only component that talks to the AI gateway (OpenAI-compatible API, logical capability names)."""

    def __init__(self, base_url: str, api_key: str, timeout_seconds: float, max_output_tokens: int):
        self._client = OpenAI(base_url=f"{base_url}/v1", api_key=api_key, timeout=timeout_seconds, max_retries=0)
        self._max_output_tokens = max_output_tokens

    def complete(self, capability: str, task: str, content: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=capability,
                max_tokens=self._max_output_tokens,
                messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
            )
        except openai.OpenAIError as error:
            raise ModelUnavailableError(f"{capability}: {type(error).__name__}") from error
        return response.choices[0].message.content
