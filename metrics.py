"""Aggregate parsed log records into the numbers you actually page on."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from parser import LEVELS, Record

NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
HEX_RE = re.compile(r"\b[0-9a-f]{8,}\b", re.I)


def template(message: str) -> str:
    """Collapse variable parts so similar errors group together."""
    m = HEX_RE.sub("<id>", message)
    m = NUMBER_RE.sub("<n>", m)
    return m


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile; p in (0, 100]."""
    if not values:
        return None
    if not 0 < p <= 100:
        raise ValueError("p must be in (0, 100]")
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, math.ceil(p / 100 * len(ordered)) - 1))
    return ordered[idx]


@dataclass
class Report:
    total: int
    unparsed: int
    window_seconds: float
    level_counts: dict[str, int]
    error_rate: float
    per_logger: dict[str, int]
    top_errors: list[tuple[str, int]]
    latency: dict[str, float | None]
    events_per_minute: float


def summarize(records: list[Record], unparsed: int = 0) -> Report:
    if not records:
        return Report(0, unparsed, 0.0, {}, 0.0, {}, [], {"p50": None, "p95": None, "p99": None}, 0.0)

    counts = Counter(r.level for r in records)
    level_counts = {lvl: counts.get(lvl, 0) for lvl in LEVELS}
    errors = counts.get("ERROR", 0) + counts.get("CRITICAL", 0)
    error_rate = errors / len(records)

    per_logger = dict(Counter(r.logger for r in records).most_common())

    err_templates = Counter(
        template(r.message) for r in records if r.level in ("ERROR", "CRITICAL") and r.message
    )

    latencies = [r.latency_ms for r in records if r.latency_ms is not None]
    latency = {
        "p50": percentile(latencies, 50),
        "p95": percentile(latencies, 95),
        "p99": percentile(latencies, 99),
    }

    span = (max(r.ts for r in records) - min(r.ts for r in records)).total_seconds()
    epm = (len(records) / span * 60) if span > 0 else float(len(records))

    return Report(
        total=len(records),
        unparsed=unparsed,
        window_seconds=round(span, 3),
        level_counts=level_counts,
        error_rate=error_rate,
        per_logger=per_logger,
        top_errors=err_templates.most_common(5),
        latency=latency,
        events_per_minute=epm,
    )


def render(report: Report) -> str:
    lines = [
        f"records={report.total}  unparsed={report.unparsed}  window={report.window_seconds:.1f}s  "
        f"throughput={report.events_per_minute:.1f}/min",
        "levels: " + "  ".join(f"{k}={v}" for k, v in report.level_counts.items()),
        f"error rate: {report.error_rate:.2%}",
        "latency ms: " + "  ".join(
            f"{k}={'n/a' if v is None else f'{v:.0f}'}" for k, v in report.latency.items()
        ),
        "per logger: " + "  ".join(f"{k}={v}" for k, v in report.per_logger.items()),
    ]
    if report.top_errors:
        lines.append("top errors:")
        for tpl, n in report.top_errors:
            lines.append(f"  {n:>4}x  {tpl}")
    return "\n".join(lines)
