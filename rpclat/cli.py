"""Command line entry point for the JSON-RPC latency probe."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import probe, store


def read_endpoints(path):
    """Read one URL per line, skipping blank lines and comments."""
    endpoints = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        endpoints.append(stripped)
    return endpoints


def build_parser():
    parser = argparse.ArgumentParser(
        prog="rpclat",
        description="Measure JSON-RPC latency and block freshness per endpoint.",
    )
    parser.add_argument("endpoints", help="file with one JSON-RPC URL per line")
    parser.add_argument("--samples", type=int, default=5, help="requests per endpoint")
    parser.add_argument("--method", default=probe.BLOCK_NUMBER)
    parser.add_argument("--timeout", type=float, default=probe.DEFAULT_TIMEOUT)
    parser.add_argument("--db", default="rpclat.sqlite3", help="sqlite file for samples")
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser


def collect(endpoints, samples, method, timeout):
    """Run the requested number of probes per endpoint."""
    results = []
    for endpoint in endpoints:
        for _ in range(max(1, samples)):
            results.append(probe.measure(endpoint, method=method, timeout=timeout))
    return results


def format_table(rows):
    """Render summary rows as a fixed width table."""
    header = "{:<32} {:>4} {:>8} {:>8} {:>10}".format(
        "endpoint", "ok", "p50", "p95", "block"
    )
    lines = [header, "-" * len(header)]
    for row in rows:
        p50 = "-" if row["p50_ms"] is None else "{:.1f}".format(row["p50_ms"])
        p95 = "-" if row["p95_ms"] is None else "{:.1f}".format(row["p95_ms"])
        block = "-" if row["block"] is None else str(row["block"])
        lines.append(
            "{:<32} {:>4} {:>8} {:>8} {:>10}".format(
                row["endpoint"], row["ok"], p50, p95, block
            )
        )
    return "\n".join(lines)


def main(argv=None):
    args = build_parser().parse_args(argv)
    endpoints = read_endpoints(args.endpoints)
    if not endpoints:
        raise SystemExit("no endpoints listed in {}".format(args.endpoints))
    results = collect(endpoints, args.samples, args.method, args.timeout)
    rows = probe.summarize(results)
    connection = store.connect(args.db)
    store.init_db(connection)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run_id = store.start_run(connection, started)
    store.save_samples(connection, run_id, results)
    connection.close()
    print(json.dumps(rows, indent=2) if args.as_json else format_table(rows))
    return 1 if any(row["ok"] == 0 for row in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
