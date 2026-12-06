"""Client for Colibri (`JustVugg/colibri`, Apache-2.0), the local inference engine.

Colibri ships ``coli serve``, an OpenAI-compatible HTTP gateway whose documented
address is ``http://127.0.0.1:8000/v1``. We never link its C code and never ship
its weights: the user installs the engine and a model themselves, the backend
only talks HTTP to that process.

Two rules are enforced here, in code rather than in a settings screen:

* the endpoint must be on **this computer** (loopback only), so a "local" engine
  cannot silently become a network or paid call;
* when nothing answers, the caller gets :class:`EngineUnavailable` with the real
  reason. There is no fallback provider to switch to, because none is registered.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

ENV_URL = "ACD_COLIBRI_URL"
DEFAULT_URL = "http://127.0.0.1:8000"
PROBE_TIMEOUT = 2.0
# A cold mixture-of-experts model on a laptop can take minutes for its first
# token, so the request ceiling is generous; the probe above stays short.
REQUEST_TIMEOUT = float(os.environ.get("ACD_COLIBRI_TIMEOUT", "300"))
PROBE_TTL = 20.0

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "0:0:0:0:0:0:0:1"}
_cache: tuple[float, dict] | None = None


class EngineUnavailable(RuntimeError):
    """The local engine is not reachable; the caller must stop, not reroute."""


def base_url() -> str:
    raw = (os.environ.get(ENV_URL) or DEFAULT_URL).strip().rstrip("/")
    if raw.endswith("/v1"):
        raw = raw[:-3]
    return raw


def _checked() -> str:
    url = base_url()
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in _LOOPBACK_HOSTS:
        raise EngineUnavailable(
            f"{ENV_URL} points at {host or 'an unparsable host'}. The local engine must run "
            "on this computer (127.0.0.1, localhost or ::1); paid or remote endpoints are not "
            "part of Zero-Cost Mode."
        )
    return url


def _get(path: str, timeout: float) -> dict:
    url = _checked() + path
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b"{}")


def probe(force: bool = False) -> dict:
    """Report whether a local model server is answering. Never raises."""
    global _cache
    now = time.monotonic()
    if not force and _cache and now - _cache[0] < PROBE_TTL:
        return _cache[1]

    result: dict
    try:
        url = _checked()
    except EngineUnavailable as exc:
        result = {"available": False, "base_url": base_url(), "model": None,
                  "detail": str(exc), "engine": "colibri"}
    else:
        try:
            payload = _get("/v1/models", PROBE_TIMEOUT)
            models = payload.get("data") or []
            model = (models[0].get("id") if models else None) or None
            result = {
                "available": True, "base_url": url, "model": model,
                "detail": "Colibri is answering on this computer; copy is written by the local model.",
                "engine": "colibri",
            }
        except (urllib.error.URLError, OSError, ValueError) as exc:
            reason = getattr(exc, "reason", exc)
            result = {
                "available": False, "base_url": url, "model": None,
                "detail": (
                    f"No local model server answered at {url} ({reason}). Start it with "
                    "`coli serve --model <your model directory>`; the studio keeps writing "
                    "with the deterministic rules engine until then, and no paid API is called."
                ),
                "engine": "colibri",
            }
    _cache = (now, result)
    return result


def chat(messages: list[dict], temperature: float = 0.6, max_tokens: int = 400,
         stop: list[str] | None = None) -> str:
    """One non-streaming completion from the local engine. Raises EngineUnavailable."""
    url = _checked() + "/v1/chat/completions"
    status = probe()
    if not status["available"]:
        raise EngineUnavailable(status["detail"])
    body = {
        "model": status.get("model") or "local",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if stop:
        body["stop"] = stop
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            payload = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", "replace")
        raise EngineUnavailable(f"The local engine rejected the request ({exc.code}): {detail}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise EngineUnavailable(
            f"The local engine stopped answering ({getattr(exc, 'reason', exc)}). "
            "No paid API was called."
        ) from exc
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise EngineUnavailable("The local engine returned an unexpected reply shape.") from exc
