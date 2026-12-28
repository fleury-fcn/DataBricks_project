import os

import pytest

from taxi.ingestion import fetch_file, trips_landing_path, trips_url


class FakeResponse:
    def __init__(self, body=b"", status=200, announced=None):
        self.body, self.status_code = body, status
        self.headers = {"Content-Length": str(len(body) if announced is None else announced)}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def iter_content(self, _):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class FakeSession:
    def __init__(self, response):
        self.response, self.downloads = response, 0

    def head(self, *_, headers=None, **__):
        self.headers = headers
        return self.response

    def get(self, *_, **__):
        self.downloads += 1
        return self.response


def test_url_and_path():
    assert trips_url("2024-01").endswith("/trip-data/yellow_tripdata_2024-01.parquet")
    assert trips_landing_path("/v", "2024-01") == "/v/trips/2024/01/yellow_tripdata_2024-01.parquet"


def test_second_run_downloads_nothing(tmp_path):
    session, target = FakeSession(FakeResponse(b"abc")), str(tmp_path / "x" / "f.parquet")
    assert fetch_file(session, "u", target, "trips").status == "downloaded"
    assert fetch_file(session, "u", target, "trips").status == "already_present"
    assert session.downloads == 1


def test_unpublished_month_is_not_an_error(tmp_path):
    result = fetch_file(FakeSession(FakeResponse(status=403)), "u", str(tmp_path / "f"), "trips")
    assert result.status == "not_published"


def test_truncated_download_never_reaches_the_volume(tmp_path):
    target = str(tmp_path / "f.parquet")
    with pytest.raises(OSError):
        fetch_file(FakeSession(FakeResponse(b"abc", announced=10)), "u", target, "trips")
    assert not os.path.exists(target)


def test_the_server_is_asked_not_to_compress(tmp_path):
    session = FakeSession(FakeResponse(b"abc"))
    fetch_file(session, "u", str(tmp_path / "f"), "zones")
    assert session.headers == {"Accept-Encoding": "identity"}


def test_a_file_without_announced_size_is_refused(tmp_path):
    response = FakeResponse(b"abc")
    response.headers = {}
    with pytest.raises(OSError, match="did not announce"):
        fetch_file(FakeSession(response), "u", str(tmp_path / "f"), "zones")
