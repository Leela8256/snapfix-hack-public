"""Butterbase AI Gateway client (OpenAI-compatible).

ALL LLM + vision calls route through Butterbase — one key for GPT-4o, Claude, etc.
Verified from docs: base_url = https://api.butterbase.ai/v1, Authorization: Bearer bb_sk_...,
models are provider-prefixed (e.g. "openai/gpt-4o", "anthropic/claude-sonnet-4.6").
"""
from __future__ import annotations
import os
import base64
from openai import OpenAI

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url=os.getenv("BUTTERBASE_GATEWAY_URL", "https://api.butterbase.ai/v1"),
            api_key=os.getenv("BUTTERBASE_KEY", ""),
        )
    return _client


def chat(messages: list[dict], model: str | None = None, max_tokens: int = 800,
         temperature: float = 0.2) -> str:
    """Plain chat completion via the Butterbase gateway."""
    client = get_client()
    m = model or os.getenv("TEXT_MODEL", "openai/gpt-4o")
    resp = client.chat.completions.create(
        model=m, messages=messages, max_tokens=max_tokens, temperature=temperature
    )
    return resp.choices[0].message.content or ""


def vision(image_bytes: bytes, prompt: str, mime_type: str = "image/jpeg",
           model: str | None = None, max_tokens: int = 1000) -> str:
    """Vision completion (image + prompt) via the Butterbase gateway."""
    client = get_client()
    m = model or os.getenv("VISION_MODEL", "openai/gpt-4o")
    b64 = base64.b64encode(image_bytes).decode()
    resp = client.chat.completions.create(
        model=m,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url",
                 "image_url": {"url": f"data:{mime_type};base64,{b64}", "detail": "high"}},
                {"type": "text", "text": prompt},
            ],
        }],
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content or ""
