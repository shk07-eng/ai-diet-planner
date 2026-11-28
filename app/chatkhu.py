"""ChatKHU API Gateway client boundary."""

import os

import httpx


CHATKHU_ENDPOINT = "https://factchat-cloud.mindlogic.ai/v1/gateway/chat/completions/"


def call_chatkhu(prompt, api_key=None, http_client=None):
    """Call ChatKHU and return the assistant message content."""
    api_key = api_key or os.getenv("FACTCHAT_API_KEY")
    model = os.getenv("FACTCHAT_MODEL")

    if not api_key or not model:
        raise RuntimeError("ChatKHU configuration is missing")

    client = http_client or httpx.Client()
    try:
        response = client.post(
            CHATKHU_ENDPOINT,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    finally:
        if http_client is None:
            client.close()
