"""Probe JSON-RPC endpoints for latency and block freshness."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

BLOCK_NUMBER = "eth_blockNumber"
DEFAULT_TIMEOUT = 5.0


@dataclass
class Sample:
    endpoint: str
    ok: bool
    latency_ms: float
    block: int | None = None
    error: str | None = None


def build_request(method=BLOCK_NUMBER, params=None, request_id=1):
    """Return a JSON-RPC 2.0 request body as bytes."""
    payload = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
        "params": params or [],
    }
    return json.dumps(payload).encode("utf-8")


def parse_response(body):
    """Decode a response body into (block number, error message)."""
    try:
        message = json.loads(body)
    except json.JSONDecodeError as exc:
        return None, "bad json: {}".format(exc.msg)
    error = message.get("error")
    if error:
        return None, str(error.get("message", "rpc error"))
    result = message.get("result")
    if not isinstance(result, str):
        return None, "missing result"
    try:
        return int(result, 16), None
    except ValueError:
        return None, "result is not hex"


def http_transport(url, payload, timeout=DEFAULT_TIMEOUT):
    """POST the payload to url and return the raw response body."""
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def measure(endpoint, transport=http_transport, method=BLOCK_NUMBER, timeout=DEFAULT_TIMEOUT):
    """Send one request and time it with a monotonic clock."""
    payload = build_request(method=method)
    started = time.perf_counter()
    try:
        body = transport(endpoint, payload, timeout)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        elapsed = (time.perf_counter() - started) * 1000.0
        return Sample(endpoint, False, round(elapsed, 3), None, str(exc))
    elapsed = (time.perf_counter() - started) * 1000.0
    block, error = parse_response(body)
    return Sample(endpoint, error is None, round(elapsed, 3), block, error)


def percentile(values, fraction):
    """Nearest-rank percentile over a list of floats."""
    if not values:
        return None
    ordered = sorted(values)
    index = int(round(fraction * (len(ordered) - 1)))
    index = max(0, min(len(ordered) - 1, index))
    return ordered[index]


def summarize(samples):
    """Group samples per endpoint into latency and freshness rows."""
    grouped = {}
    for sample in samples:
        grouped.setdefault(sample.endpoint, []).append(sample)
    rows = []
    for endpoint, items in grouped.items():
        latencies = [item.latency_ms for item in items if item.ok]
        blocks = [item.block for item in items if item.block is not None]
        rows.append(
            {
                "endpoint": endpoint,
                "samples": len(items),
                "ok": len(latencies),
                "p50_ms": percentile(latencies, 0.5),
                "p95_ms": percentile(latencies, 0.95),
                "max_ms": max(latencies) if latencies else None,
                "block": max(blocks) if blocks else None,
                "errors": [item.error for item in items if item.error],
            }
        )
    rows.sort(key=lambda row: (row["p50_ms"] is None, row["p50_ms"] or 0.0))
    return rows
