"""
llm_client.py — Optional LLM adapter.

Not used in the main pipeline (scenes come directly from the JSON).
Reserved for future scene enrichment, prompt enhancement, or dialogue
translation features.
"""
import logging
from typing import Any

import requests

import config

logger = logging.getLogger("orangino")


def call_llm(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> str:
    """Call a chat-completion compatible LLM endpoint and return the text response."""
    if not config.LLM_API_ENDPOINT or not config.LLM_API_KEY:
        raise EnvironmentError("LLM_API_ENDPOINT and LLM_API_KEY must be set to use the LLM client.")

    payload: dict[str, Any] = {
        "model": model or config.LLM_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {config.LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    logger.info("Calling LLM: %s tokens, model=%s", max_tokens, payload["model"])
    resp = requests.post(config.LLM_API_ENDPOINT, json=payload, headers=headers, timeout=60)
    resp.raise_for_status()

    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise RuntimeError(f"Unexpected LLM response shape: {data}") from exc


def enrich_scene_prompt(scene: dict[str, Any]) -> str:
    """
    Example use case: ask LLM to expand the visual image prompt.
    Returns the enriched prompt string.
    """
    original = scene.get("image_prompt", "")
    if not original:
        raise ValueError("Scene has no image_prompt to enrich.")

    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert AI image prompt writer for a Moroccan animated cartoon series "
                "called Orangino. Improve the given prompt to be more vivid, cinematically detailed, "
                "and consistent with the 3D glossy cartoon style. Keep it under 400 words. "
                "Return only the improved prompt, nothing else."
            ),
        },
        {"role": "user", "content": original},
    ]
    return call_llm(messages, max_tokens=512, temperature=0.5)
