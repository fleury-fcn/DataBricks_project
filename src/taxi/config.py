"""Names and calendar helpers shared by every notebook, job and pipeline.

Nothing here talks to Spark, so it can be tested in milliseconds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime

TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net"
FIRST_MONTH = "2024-01"
# Congestion Relief Zone tolling started on this date (TLC data dictionary).
CONGESTION_PRICING_START = date(2025, 1, 5)

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class Lakehouse:
    """Resolves every object name from one catalog name.

    `lab=True` points to the hand-written version of the medallion layers (lot B). The default points
    to the layers owned by the declarative pipeline, which is what production runs.
    """

    catalog: str
    lab: bool = False

    def __post_init__(self) -> None:
        if not _NAME_RE.match(self.catalog):
            raise ValueError(f"Invalid catalog name: {self.catalog!r}")

    def _layer(self, name: str) -> str:
        return f"{self.catalog}.{'lab_' if self.lab else ''}{name}"

    @property
    def bronze(self) -> str:
        return self._layer("bronze")

    @property
    def silver(self) -> str:
        return self._layer("silver")

    @property
    def gold(self) -> str:
        return self._layer("gold")

    @property
    def ops(self) -> str:
        return f"{self.catalog}.ops"

    @property
    def ml(self) -> str:
        return f"{self.catalog}.ml"

    @property
    def landing(self) -> str:
        return f"/Volumes/{self.catalog}/landing/raw_files"

    @property
    def congestion_zones_file(self) -> str:
        return f"{self.landing}/reference/congestion_zones.csv"

    @property
    def simulated_zone_changes(self) -> str:
        return f"{self.landing}/simulated/"

    @property
    def checkpoints(self) -> str:
        return f"/Volumes/{self.catalog}/landing/checkpoints"


def validate_month(month: str) -> str:
    """Return the month unchanged, or raise if it is not `YYYY-MM`."""
    if not _MONTH_RE.match(month):
        raise ValueError(f"Expected a month such as 2024-01, got {month!r}")
    return month


def month_range(first: str, last: str) -> list[str]:
    """Every month from `first` to `last`, both included."""
    validate_month(first)
    validate_month(last)
    start, end = (int(m[:4]) * 12 + int(m[5:]) - 1 for m in (first, last))
    if end < start:
        raise ValueError(f"{last} is before {first}")
    return [f"{i // 12:04d}-{i % 12 + 1:02d}" for i in range(start, end + 1)]


def parse_months(text: str, today: date | None = None) -> list[str]:
    """Read a job parameter: `2024-01,2024-03` is a list, `2024-01:2024-03` is a range.

    `2024-01:now` goes on until the current month. A month that is not published yet is simply reported as such.
    """
    months: list[str] = []
    for part in filter(None, (p.strip() for p in text.split(","))):
        if ":" in part:
            first, last = (p.strip() for p in part.split(":", 1))
            if last == "now":
                last = f"{today or datetime.now(UTC).date():%Y-%m}"
            months.extend(month_range(first, last))
        else:
            months.append(validate_month(part))
    if not months:
        raise ValueError("No month given")
    return sorted(set(months))
