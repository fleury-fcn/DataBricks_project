"""Download TLC files into a Unity Catalog volume, safely and only once."""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from taxi.config import TLC_BASE_URL, validate_month

CHUNK_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 60
# Without this header the server compresses text files on the fly and no longer announces their size.
HEADERS = {"Accept-Encoding": "identity"}


@dataclass
class DownloadResult:
    dataset: str
    source_month: str | None
    file_name: str
    source_url: str
    landing_path: str
    size_bytes: int
    row_count: int | None
    status: str  # downloaded | already_present | not_published
    checked_at: datetime

    def as_dict(self) -> dict:
        return asdict(self)


def trips_file_name(month: str) -> str:
    return f"yellow_tripdata_{validate_month(month)}.parquet"


def trips_url(month: str) -> str:
    return f"{TLC_BASE_URL}/trip-data/{trips_file_name(month)}"


def trips_landing_path(landing: str, month: str) -> str:
    validate_month(month)
    return f"{landing}/trips/{month[:4]}/{month[5:]}/{trips_file_name(month)}"


def zones_url() -> str:
    return f"{TLC_BASE_URL}/misc/taxi_zone_lookup.csv"


def zones_landing_path(landing: str) -> str:
    return f"{landing}/zones/taxi_zone_lookup.csv"


def _parquet_rows(path: str) -> int:
    import pyarrow.parquet as pq

    return pq.ParquetFile(path).metadata.num_rows


def fetch_file(
    session,
    url: str,
    target: str,
    dataset: str,
    source_month: str | None = None,
    count_rows: Callable[[str], int] | None = None,
) -> DownloadResult:
    """Bring one remote file to `target`.

    The file is first written to local disk and its size compared with what the server announced. Only
    then is it copied to the volume, so Auto Loader never sees a half-written file. A file that is
    already there with the same size is left alone: running the job twice changes nothing.
    """

    def result(status: str, size: int, rows: int | None) -> DownloadResult:
        return DownloadResult(
            dataset, source_month, os.path.basename(target), url, target, size, rows, status, datetime.now(UTC)
        )

    head = session.head(url, headers=HEADERS, timeout=TIMEOUT_SECONDS, allow_redirects=True)
    # CloudFront answers 403, not 404, for a file that does not exist yet.
    if head.status_code in (403, 404):
        return result("not_published", 0, None)
    head.raise_for_status()
    if "Content-Length" not in head.headers:
        raise OSError(f"{url}: the server did not announce a size, the download cannot be checked")
    expected = int(head.headers["Content-Length"])

    if os.path.exists(target) and os.path.getsize(target) == expected:
        return result("already_present", expected, count_rows(target) if count_rows else None)

    with tempfile.TemporaryDirectory() as folder:
        local = os.path.join(folder, os.path.basename(target))
        with session.get(url, headers=HEADERS, stream=True, timeout=TIMEOUT_SECONDS) as response:
            response.raise_for_status()
            with open(local, "wb") as out:
                for chunk in response.iter_content(CHUNK_BYTES):
                    out.write(chunk)
        size = os.path.getsize(local)
        if size != expected:
            raise OSError(f"{url}: received {size} bytes, expected {expected}")
        rows = count_rows(local) if count_rows else None
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(local, target)
    return result("downloaded", size, rows)


def fetch_trips(session, landing: str, month: str) -> DownloadResult:
    return fetch_file(
        session, trips_url(month), trips_landing_path(landing, month), "trips", month, count_rows=_parquet_rows
    )


def fetch_zones(session, landing: str) -> DownloadResult:
    return fetch_file(session, zones_url(), zones_landing_path(landing), "zones")
