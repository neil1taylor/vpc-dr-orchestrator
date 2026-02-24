"""IBM watsonx.ai provider — text generation and chat via watsonx.ai REST API."""

import logging

from app.config import settings
from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

# Default generation parameters
DEFAULT_PARAMS = {
    "max_new_tokens": 2048,
    "temperature": 0.3,
    "top_p": 0.9,
    "top_k": 50,
    "repetition_penalty": 1.1,
}


class WatsonxProvider:
    """IBM watsonx.ai integration for AI-powered features.

    Wraps the watsonx.ai /ml/v1/text/generation and /ml/v1/text/chat endpoints
    using the shared IBMCloudClient for IAM authentication and retry logic.
    """

    def __init__(self, client: IBMCloudClient | None = None):
        self.client = client or IBMCloudClient()
        self.api_url = settings.watsonx_api_url
        self.project_id = settings.watsonx_project_id
        self.default_model_id = settings.watsonx_model_id

    async def generate_text(
        self,
        prompt: str,
        model_id: str | None = None,
        params: dict | None = None,
        project_id: str | None = None,
    ) -> str:
        """Generate text using watsonx.ai /ml/v1/text/generation endpoint.

        Args:
            prompt: The input prompt for text generation.
            model_id: Override model ID (defaults to settings.watsonx_model_id).
            params: Override generation parameters.
            project_id: Override project ID (defaults to settings.watsonx_project_id).

        Returns:
            Generated text string.
        """
        url = f"{self.api_url}/ml/v1/text/generation?version=2024-05-31"
        body = {
            "model_id": model_id or self.default_model_id,
            "input": prompt,
            "project_id": project_id or self.project_id,
            "parameters": {**DEFAULT_PARAMS, **(params or {})},
        }

        logger.info(
            "watsonx generate_text: model=%s, prompt_len=%d",
            body["model_id"],
            len(prompt),
        )

        data = await self.client.request("POST", url, json=body)
        results = data.get("results", [])
        if not results:
            logger.warning("watsonx generate_text returned empty results")
            return ""
        return results[0].get("generated_text", "")

    async def generate_chat(
        self,
        messages: list[dict],
        model_id: str | None = None,
        params: dict | None = None,
        project_id: str | None = None,
    ) -> str:
        """Generate chat response using watsonx.ai /ml/v1/text/chat endpoint.

        Args:
            messages: List of message dicts with "role" and "content" keys.
            model_id: Override model ID.
            params: Override generation parameters.
            project_id: Override project ID.

        Returns:
            Generated assistant message text.
        """
        url = f"{self.api_url}/ml/v1/text/chat?version=2024-05-31"
        body = {
            "model_id": model_id or self.default_model_id,
            "messages": messages,
            "project_id": project_id or self.project_id,
            "parameters": {**DEFAULT_PARAMS, **(params or {})},
        }

        logger.info(
            "watsonx generate_chat: model=%s, messages=%d",
            body["model_id"],
            len(messages),
        )

        data = await self.client.request("POST", url, json=body)
        choices = data.get("choices", [])
        if not choices:
            logger.warning("watsonx generate_chat returned empty choices")
            return ""
        return choices[0].get("message", {}).get("content", "")

    async def close(self):
        """Close the underlying HTTP client."""
        await self.client.close()
