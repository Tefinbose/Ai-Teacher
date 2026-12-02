"""Tiny HTTP helper used for health checks (no extra dependencies)."""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .models import ServiceStatus

DEGRADED_LATENCY_MS = 1500


@dataclass
class HttpResult:
    ok: bool
    status_code: int | None
    latency_ms: int
    data: Any = None
    error: str = ""


def http_json(
    url: str,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict | None = None,
    timeout: float = 5.0,
) -> HttpResult:
    """Call a JSON HTTP endpoint and measure latency. Never raises."""
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)

    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            latency = int((time.perf_counter() - start) * 1000)
            try:
                data = json.loads(raw) if raw else None
            except ValueError:
                data = raw.decode(errors="replace")
            return HttpResult(True, resp.status, latency, data)
    except urllib.error.HTTPError as exc:
        latency = int((time.perf_counter() - start) * 1000)
        return HttpResult(False, exc.code, latency, error=f"HTTP {exc.code}: {exc.reason}")
    except Exception as exc:  # connection refused, timeout, DNS...
        latency = int((time.perf_counter() - start) * 1000)
        return HttpResult(False, None, latency, error=str(exc))


def status_from_result(result: HttpResult) -> str:
    if not result.ok:
        return ServiceStatus.OFFLINE
    if result.latency_ms > DEGRADED_LATENCY_MS:
        return ServiceStatus.DEGRADED
    return ServiceStatus.ONLINE

