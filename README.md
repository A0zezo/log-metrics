# log-metrics

Turn structured application logs into the numbers you page on: level counts, error rate,
latency percentiles, per-logger volume, and the top error templates with variable parts
collapsed.

```
python cli.py data/sample.log
cat app.log | python cli.py -
python -m pytest -q      # 8 passed in 0.01s
```

## Log format it expects

```
2026-11-29T10:00:01Z ERROR auth service=api status=500 latency_ms=132 msg="failed login for user 41"
```

ISO-8601 timestamp, level, logger, then `key=value` pairs where a value may be double-quoted.
Lines that do not match (stack traces, blank lines, half-written records) are counted as
unparsed rather than crashing the run, which matters because that is what real log files
look like at 3am.

## Real output (`python cli.py data/sample.log`)

```
records=30  unparsed=4  window=24.0s  throughput=75.0/min
levels: DEBUG=0  INFO=16  WARN=2  ERROR=11  CRITICAL=1
error rate: 40.00%
latency ms: p50=88  p95=30012  p99=60050
per logger: search=9  auth=8  api=6  db=4  billing=3
top errors:
     3x  failed login for user <n>
     3x  connection pool exhausted after <n>s
     3x  query timeout on shard <n>
     1x  payment gateway timeout for <n>
     1x  replica lag above <n>s, reads degraded
```

The sample file contains a real multi-line Python traceback, which is why `unparsed=4`. The
three `top errors` lines with `3x` each are the same three failures repeating with different
shard numbers and timeouts: template collapsing is what makes them countable.

## Why templates instead of raw messages

`failed login for user 41` and `failed login for user 128` are the same incident. Replacing
numbers and long hex ids with `<n>` / `<id>` groups them, so the ranking reflects frequency of
the failure mode instead of the frequency of individual values.

## API

`parse_line`, `parse_lines`, `template`, `percentile`, `summarize(records, unparsed)`, `render(report)`.
`percentile` is nearest-rank on the exact values, so it is exact for a window you hold in memory
and needs no estimator.

## Limits

- One log format. A second format means a second regex, not a config file.
- Percentiles are over the whole parsed file; for a rolling window, feed a slice or run it per
  interval. Nothing here holds state between runs.
- `latency_ms` is whatever the logger wrote; no unit conversion.
- Template collapsing is deliberately dumb (numbers and hex only) and will over-merge messages
  that differ only by a number.

## Files

| file | purpose |
| --- | --- |
| `parser.py` | line parsing into `Record` objects |
| `metrics.py` | aggregation, templating, percentiles, text report |
| `cli.py` | command line entry point |
| `data/sample.log` | 30 real-looking lines including a traceback |
| `tests/test_metrics.py` | parsing, unparsed counting, templating, percentile ranks, summarization |
