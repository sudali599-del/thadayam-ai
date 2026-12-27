from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings


class LocalLLMClient:
    """Local Ollama LLM client respecting ALLOW_THIRD_PARTY_AI privacy control."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def check_health(self) -> Dict[str, Any]:
        if self.settings.allow_third_party_ai:
            ai_policy = "Third-party AI allowed (operator configured)"
        else:
            ai_policy = "Local-only AI enforced (zero external data transmission)"

        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self.settings.ollama_base_url}/api/tags")
                if resp.status_code == 200:
                    data = resp.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    return {
                        "available": True,
                        "backend": "ollama",
                        "base_url": self.settings.ollama_base_url,
                        "configured_model": self.settings.ollama_model,
                        "installed_models": models,
                        "policy": ai_policy,
                    }
        except Exception as exc:
            return {
                "available": False,
                "backend": "deterministic_fallback",
                "base_url": self.settings.ollama_base_url,
                "configured_model": self.settings.ollama_model,
                "installed_models": [],
                "policy": ai_policy,
                "note": f"Local Ollama unreachable ({type(exc).__name__}); using deterministic explainable agent engine.",
            }

        return {
            "available": False,
            "backend": "deterministic_fallback",
            "base_url": self.settings.ollama_base_url,
            "configured_model": self.settings.ollama_model,
            "installed_models": [],
            "policy": ai_policy,
        }

    async def generate_chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.25,
    ) -> Dict[str, Any]:
        """Try local Ollama first; gracefully signal fallback if unavailable."""
        start = time.perf_counter()
        try:
            payload = {
                "model": self.settings.ollama_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "options": {"temperature": temperature},
            }
            timeout = httpx.Timeout(self.settings.ollama_timeout_seconds, connect=1.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self.settings.ollama_base_url}/api/chat", json=payload)
                if resp.status_code == 200:
                    content = resp.json().get("message", {}).get("content", "").strip()
                    if content:
                        return {
                            "text": content,
                            "backend": f"ollama:{self.settings.ollama_model}",
                            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
                        }
        except Exception:
            pass

        return {
            "text": "",
            "backend": "rule_agent",
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        }

    def generate_chat_sync(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.25,
    ) -> Dict[str, Any]:
        """Synchronous local Ollama chat call (safe inside LangGraph sync nodes on Windows)."""
        start = time.perf_counter()
        try:
            payload = {
                "model": self.settings.ollama_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "options": {"temperature": temperature},
            }
            timeout = httpx.Timeout(self.settings.ollama_timeout_seconds, connect=0.8)
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(f"{self.settings.ollama_base_url}/api/chat", json=payload)
                if resp.status_code == 200:
                    content = resp.json().get("message", {}).get("content", "").strip()
                    if content:
                        return {
                            "text": content,
                            "backend": f"ollama:{self.settings.ollama_model}",
                            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
                        }
        except Exception:
            pass

        return {
            "text": "",
            "backend": "rule_agent",
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        }


llm_client = LocalLLMClient()
