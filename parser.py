"""Parse structured application logs into records.

Expected line format (one record per line):

    2026-11-29T10:00:01Z ERROR auth service=api status=500 latency_ms=132 msg="failed login for user 41"

The timestamp and level are required. Everything after the logger name is
`key=value`, and a value may be double-quoted to contain spaces. Lines that do
not match are counted as unparsed instead of crashing the pipeline, because real
logs always contain stack traces and half-written lines.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?)\s+"
    r"(?P<level>DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL)\s+"
    r"(?P<logger>[\w.\-]+)\s*"
    r"(?P<rest>.*)$"
)
KV_RE = re.compile(r'(\w+)=("([^"]*)"|\S+)')

LEVELS = ("DEBUG", "INFO", "WARN", "ERROR", "CRITICAL")


@dataclass
class Record:
    ts: datetime
    level: str
    logger: str
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def latency_ms(self) -> float | None:
        raw = self.fields.get("latency_ms")
        try:
            return float(raw) if raw is not None else None
        except ValueError:
            return None

    @property
    def message(self) -> str:
        return self.fields.get("msg", "")


def parse_line(line: str) -> Record | None:
    m = LINE_RE.match(line.strip())
    if not m:
        return None
    level = m.group("level")
    if level == "WARNING":
        level = "WARN"
    rest = m.group("rest") or ""
    fields = {}
    for key, raw, quoted in KV_RE.findall(rest):
        fields[key] = quoted if quoted else raw
    ts_raw = m.group("ts").replace("Z", "+00:00")
    try:
        ts = datetime.fromisoformat(ts_raw)
    except ValueError:
        return None
    if ts.tzinfo is None:          # logs without a zone are treated as UTC
        ts = ts.replace(tzinfo=timezone.utc)
    return Record(ts=ts, level=level, logger=m.group("logger"), fields=fields)


def parse_lines(lines) -> tuple[list[Record], int]:
    records, bad = [], 0
    for line in lines:
        if not line.strip():
            continue
        rec = parse_line(line)
        if rec is None:
            bad += 1
        else:
            records.append(rec)
    return records, bad
