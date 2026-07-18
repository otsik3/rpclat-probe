# rpclat-probe

A small probe for comparing JSON-RPC endpoints. It sends `eth_blockNumber`
`--samples` times per URL, times each call with a monotonic clock, and prints
latency percentiles next to the highest block each endpoint returned.

## What it does

- reads one endpoint URL per line, skipping blank lines and `#` comments
- posts a JSON-RPC 2.0 request and parses the hex block number
- records every sample in SQLite so runs can be compared later
- prints a table sorted by median latency, or JSON with `--json`
- exits 1 when any endpoint failed at least once, 0 otherwise

## Usage

```
python -m rpclat.cli endpoints.txt --samples 5
```

`endpoints.txt`:

```
# local nodes
http://127.0.0.1:8545
http://127.0.0.1:8546
```

Typical output:

```text
endpoint                              ok      p50      p95      block
----------------------------------------------------------------------
http://127.0.0.1:8545                  5     12.4     18.9   20114421
http://127.0.0.1:8546                  4     41.0     77.2   20114419
```

## Caveats

- latency includes connection setup, so keep-alive clients will look faster
- freshness is the highest block seen, not head lag in seconds
- one method per run; `--method` swaps it for any hex-returning call
- failed calls store a null block and are skipped by the percentiles

## Tests

```
python -m unittest discover -s tests
```
