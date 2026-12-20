"""Local model backend: OpenAI-compatible chat endpoint on THIS machine only.

Works with llama.cpp's ``llama-server`` (default http://127.0.0.1:8080) and with
Ollama's compatibility endpoint (http://127.0.0.1:11434). Security rules:

* loopback only: any other host is refused, so prompts never leave the machine;
* proxies are bypassed explicitly (environment proxy variables are ignored);
* no API key is sent, no tool calls are offered to the model;
* a timeout bounds every call.

This is the EXPERIMENTAL path the creator may authorise before G0/G1 as a
recorded exception. It is not the production model gateway (Document 6, 5.4).
"""

from __future__ import annotations

import json
import re
import urllib.request
from urllib.parse import urlparse

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class BackendError(Exception):
    pass


class LocalChatBackend:
    def __init__(self, base_url: str = "http://127.0.0.1:8080", model: str = "local",
                 timeout_s: float = 180.0):
        u = urlparse(base_url)
        if u.scheme != "http" or u.hostname not in LOOPBACK:
            raise BackendError("local backend must be http on 127.0.0.1, localhost or ::1")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_s = timeout_s
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def chat(self, messages: list[dict], max_tokens: int = 512) -> dict:
        body = json.dumps({"model": self.model, "messages": messages, "max_tokens": max_tokens,
                           "temperature": 0.2, "stream": False}).encode()
        req = urllib.request.Request(self.base_url + "/v1/chat/completions", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with self._opener.open(req, timeout=self.timeout_s) as r:
                data = json.loads(r.read().decode())
        except Exception as e:  # noqa: BLE001 - any transport failure is a backend error
            raise BackendError(f"local model unreachable or failed: {e}") from e
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise BackendError("unexpected response from local model") from e
        # Reasoning models (e.g. Qwen3) may emit a <think>...</think> block: keep only the answer.
        text = re.sub(r"<think>.*?(</think>|$)", "", text or "", flags=re.S).strip()
        if not text:
            raise BackendError("local model returned no answer (only reasoning or empty)")
        usage = data.get("usage") or {}
        return {"text": text, "model": data.get("model", self.model),
                "tokens_in": int(usage.get("prompt_tokens", 0)),
                "tokens_out": int(usage.get("completion_tokens", 0))}
