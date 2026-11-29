# -*- coding: utf-8 -*-
"""
Sevenseed hub - minimal, BYOK-aware LLM gateway for static feature pages & studios.

Key policy (the founder's model: everything is free, bring your own key):
  * If the visitor sends their own key (X-Groq-API-Key / X-Gemini-API-Key /
    X-OpenAI-API-Key / X-Anthropic-API-Key / X-Mistral-API-Key /
    X-OpenRouter-API-Key, stored only in their browser), it is used for that
    request and never stored or logged here. Generous per-IP limit.
  * Otherwise the studio's server key is used with a strict per-IP + global cap
    and a small max_tokens, so the public pages can't drain the shared quota.
"""
from __future__ import annotations

import os
from typing import List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.ratelimit import check_rate_limit

router = APIRouter(prefix="/api/llm", tags=["LLM Gateway"])

_OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_MODEL", "llama-3.3-70b-versatile"),
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_MODEL", "gpt-4o-mini"),
    "mistral": ("https://api.mistral.ai/v1/chat/completions", "MISTRAL_MODEL", "mistral-small-latest"),
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
}
_MAX_PROMPT_CHARS = 12000
_GATEWAY_PROVIDERS = {"groq", "gemini", "openai", "anthropic", "mistral", "openrouter"}


class Msg(BaseModel):
    role: str = "user"
    content: str = ""


class AskReq(BaseModel):
    prompt: str
    system: Optional[str] = None
    temperature: float = 0.6
    maxTokens: Optional[int] = Field(default=None, ge=16, le=4000)
    provider: Optional[str] = None
    model: Optional[str] = None


class ChatReq(BaseModel):
    messages: List[Msg]
    system: Optional[str] = None
    temperature: float = 0.6
    maxTokens: Optional[int] = Field(default=None, ge=16, le=4000)
    provider: Optional[str] = None
    model: Optional[str] = None


def user_keys(request: Request) -> list[tuple[str, str]]:
    h = request.headers
    keys = [
        ("groq", h.get("x-groq-api-key", "")),
        ("gemini", h.get("x-gemini-api-key", "")),
        ("openai", h.get("x-openai-api-key", "")),
        ("anthropic", h.get("x-anthropic-api-key", "")),
        ("mistral", h.get("x-mistral-api-key", "")),
        ("openrouter", h.get("x-openrouter-api-key", "")),
    ]
    found = [(p, k.strip()) for p, k in keys if k and k.strip()]
    # Then the signed-in user's saved keys, for providers the page didn't send.
    try:
        from auth.vault import keys_for_request
        have = {p for p, _ in found}
        found += [(p, k) for p, k in keys_for_request(request).items() if p not in have and p in _GATEWAY_PROVIDERS]
    except Exception:
        pass
    return found


def server_keys() -> list[tuple[str, str]]:
    order = [
        ("groq", "GROQ_API_KEY"),
        ("gemini", "GEMINI_API_KEY"),
        ("mistral", "MISTRAL_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("openrouter", "OPENROUTER_API_KEY"),
    ]
    return [(p, os.environ[e].strip()) for p, e in order if os.environ.get(e, "").strip()]


def _call(
    provider: str,
    key: str,
    messages: list[dict],
    temperature: float,
    max_tokens: int,
    user_key: bool,
    model_override: Optional[str] = None,
) -> str:
    if provider == "gemini":
        model = (model_override if user_key and model_override else None) or os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
            if m["role"] != "system"
        ]
        body: dict = {
            "contents": contents,
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        r = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            params={"key": key},
            json=body,
            timeout=45,
        )
        r.raise_for_status()
        text = (r.json()["candidates"][0]["content"]["parts"][0].get("text") or "").strip()
        if not text:
            raise ValueError("empty completion")
        return text

    if provider == "anthropic":
        model = (model_override if user_key and model_override else None) or os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        chat_msgs = [
            {"role": "assistant" if m["role"] == "assistant" else "user", "content": m["content"]}
            for m in messages
            if m["role"] != "system"
        ]
        body = {"model": model, "max_tokens": max_tokens, "temperature": min(1.0, temperature), "messages": chat_msgs}
        if system:
            body["system"] = system
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json=body,
            timeout=45,
        )
        r.raise_for_status()
        parts = r.json().get("content", [])
        text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not text:
            raise ValueError("empty completion")
        return text

    url, model_env, default_model = _OPENAI_COMPAT[provider]
    model = (model_override if user_key and model_override else None) or os.environ.get(model_env, default_model)
    if provider == "groq" and not user_key:
        model = os.environ.get("GROQ_DEMO_MODEL", "llama-3.1-8b-instant")  # cheaper model on the shared key
    body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if provider == "groq" and "gpt-oss" in model:
        # Reasoning models spend the token budget on hidden reasoning first; with the
        # small public cap that left the answer empty on every request.
        body.update(reasoning_effort="low", include_reasoning=False)
    headers = {"Authorization": f"Bearer {key}"}
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://sevenseed.onrender.com"
        headers["X-Title"] = "Sevenseed Studio"
    r = httpx.post(url, headers=headers, timeout=45, json=body)
    r.raise_for_status()
    text = (r.json()["choices"][0]["message"].get("content") or "").strip()
    if not text:
        raise ValueError("empty completion")  # let the next provider try
    return text


def try_complete(
    request: Request,
    messages: list[dict],
    temperature: float = 0.5,
    max_tokens: Optional[int] = None,
    preferred_provider: Optional[str] = None,
    model_override: Optional[str] = None,
) -> Optional[dict]:
    """Best-effort BYOK/shared LLM helper for internal backend routes; returns None if offline/unavailable."""
    user = user_keys(request)
    if user:
        check_rate_limit(request, bucket="llm_byok", limit=120, window_s=3600)
        candidates, cap = user, max_tokens or 2000
    else:
        candidates = server_keys()
        if not candidates:
            return None
        check_rate_limit(request, bucket="llm_shared", limit=15, window_s=3600, global_limit=400)
        cap = min(max_tokens or 700, 900)

    if preferred_provider:
        pref = preferred_provider.strip().lower()
        candidates = sorted(candidates, key=lambda item: 0 if item[0] == pref else 1)

    temperature = max(0.0, min(1.5, temperature))
    for provider, key in candidates:
        try:
            text = _call(provider, key, messages, temperature, cap, bool(user), model_override=model_override)
            return {"text": text, "provider": provider, "byok": bool(user)}
        except Exception:
            continue
    return None


def _complete(
    request: Request,
    messages: list[dict],
    temperature: float,
    max_tokens: Optional[int],
    preferred_provider: Optional[str] = None,
    model_override: Optional[str] = None,
) -> dict:
    if sum(len(m["content"]) for m in messages) > _MAX_PROMPT_CHARS:
        raise HTTPException(status_code=400, detail=f"Input too long ({_MAX_PROMPT_CHARS} character limit).")
    user = user_keys(request)
    if user:
        check_rate_limit(request, bucket="llm_byok", limit=120, window_s=3600)
        candidates, cap = user, max_tokens or 2000
    else:
        check_rate_limit(request, bucket="llm_shared", limit=15, window_s=3600, global_limit=400)
        candidates, cap = server_keys(), min(max_tokens or 700, 900)
    if preferred_provider:
        pref = preferred_provider.strip().lower()
        candidates = sorted(candidates, key=lambda item: 0 if item[0] == pref else 1)
    temperature = max(0.0, min(1.5, temperature))
    errors = []
    for provider, key in candidates:
        try:
            text = _call(provider, key, messages, temperature, cap, bool(user), model_override=model_override)
            return {"text": text, "provider": provider, "byok": bool(user)}
        except httpx.HTTPStatusError as e:
            errors.append(f"{provider}: HTTP {e.response.status_code}")
        except Exception as e:  # network / parse
            errors.append(f"{provider}: {type(e).__name__}")
    if user:
        raise HTTPException(
            status_code=502,
            detail="Your API key was rejected or the provider is unavailable (" + "; ".join(errors) + ").",
        )
    raise HTTPException(
        status_code=503,
        detail="AI is temporarily unavailable. Add your own free Groq/Gemini key in BYOK settings to keep going.",
    )


@router.get("/health")
def llm_health(request: Request):
    uk = user_keys(request)
    sk = server_keys()
    return {
        "ok": bool(uk or sk),
        "byok": bool(uk),
        "providers": [p for p, _ in (uk or sk)],
        "supported_providers": ["groq", "gemini", "openai", "anthropic", "mistral", "openrouter"],
    }


@router.post("/ask")
def llm_ask(req: AskReq, request: Request):
    msgs = ([{"role": "system", "content": req.system}] if req.system else []) + [{"role": "user", "content": req.prompt}]
    return _complete(request, msgs, req.temperature, req.maxTokens, req.provider, req.model)


@router.post("/chat")
def llm_chat(req: ChatReq, request: Request):
    msgs = [{"role": "system", "content": req.system}] if req.system else []
    msgs += [
        {"role": m.role if m.role in ("user", "assistant", "system") else "user", "content": m.content}
        for m in req.messages[-20:]
    ]
    return _complete(request, msgs, req.temperature, req.maxTokens, req.provider, req.model)
