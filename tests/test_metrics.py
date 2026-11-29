from datetime import datetime, timedelta, timezone

import pytest

from metrics import percentile, summarize, template
from parser import parse_line, parse_lines

LINE = '2026-11-29T10:00:01Z ERROR auth service=api status=500 latency_ms=132 msg="failed login for user 41"'


def test_parse_full_line():
    r = parse_line(LINE)
    assert r.level == "ERROR" and r.logger == "auth"
    assert r.latency_ms == 132.0
    assert r.fields["msg"] == "failed login for user 41"
    assert r.fields["status"] == "500"
    assert r.ts == datetime(2026, 11, 29, 10, 0, 1, tzinfo=timezone.utc)


def test_warning_normalized():
    r = parse_line('2026-11-29T10:00:01Z WARNING api msg="slow"')
    assert r.level == "WARN"


def test_unparsable_lines_counted():
    records, bad = parse_lines([LINE, "Traceback (most recent call last):", "", "    raise RuntimeError"])
    assert len(records) == 1 and bad == 2


def test_missing_latency_is_none():
    r = parse_line('2026-11-29T10:00:01Z INFO api msg="ok"')
    assert r.latency_ms is None


def test_template_groups_numbers():
    a = template("failed login for user 41")
    b = template("failed login for user 128")
    assert a == b == "failed login for user <n>"


def test_percentile_nearest_rank():
    vals = list(range(1, 101))
    assert percentile(vals, 50) == 50
    assert percentile(vals, 95) == 95
    assert percentile([], 50) is None
    with pytest.raises(ValueError):
        percentile([1, 2], 0)


def test_summarize_counts():
    t0 = datetime(2026, 11, 29, 10, 0, 0)
    lines = [
        f'2026-11-29T10:00:0{i}Z INFO api msg="ok" latency_ms={i * 10}' for i in range(1, 5)
    ] + [
        '2026-11-29T10:00:09Z ERROR db msg="connection pool exhausted after 30s" latency_ms=30000',
        '2026-11-29T10:00:10Z ERROR db msg="connection pool exhausted after 31s" latency_ms=31000',
    ]
    records, bad = parse_lines(lines)
    rep = summarize(records, bad)
    assert rep.total == 6 and rep.unparsed == 0
    assert rep.level_counts["ERROR"] == 2
    assert rep.error_rate == pytest.approx(2 / 6)
    assert rep.per_logger["db"] == 2
    assert rep.top_errors[0][1] == 2
    assert rep.latency["p50"] is not None and rep.latency["p95"] >= rep.latency["p50"]
    assert rep.window_seconds == pytest.approx(9.0)


def test_empty_input():
    rep = summarize([], 3)
    assert rep.total == 0 and rep.unparsed == 3 and rep.error_rate == 0.0
