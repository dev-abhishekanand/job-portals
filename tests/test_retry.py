import pytest

from discovery.retry import fetch_with_retry, is_retryable, status_from_error


def test_returns_first_success_without_sleeping():
    sleeps = []

    assert fetch_with_retry(lambda: "ok", sleep=sleeps.append) == "ok"
    assert sleeps == []


def test_retries_transient_failure_with_exponential_backoff():
    calls = {"count": 0}
    sleeps = []
    retries = []

    def fetch():
        calls["count"] += 1
        if calls["count"] < 3:
            raise RuntimeError("HTTP 503 Service Unavailable")
        return "jobs"

    result = fetch_with_retry(
        fetch,
        attempts=3,
        base_delay=2.0,
        sleep=sleeps.append,
        on_retry=lambda error, attempt, delay: retries.append((attempt, delay)),
    )

    assert result == "jobs"
    assert calls["count"] == 3
    assert sleeps == [2.0, 4.0]
    assert retries == [(2, 2.0), (3, 4.0)]


def test_permanent_error_is_not_retried():
    calls = {"count": 0}

    def fetch():
        calls["count"] += 1
        raise ValueError("Invalid board token")

    with pytest.raises(ValueError):
        fetch_with_retry(fetch, attempts=3, sleep=lambda _: None)

    assert calls["count"] == 1


def test_http_404_is_not_retried():
    calls = {"count": 0}

    def fetch():
        calls["count"] += 1
        raise RuntimeError("Greenhouse returned HTTP 404 for board 'gone'.")

    with pytest.raises(RuntimeError):
        fetch_with_retry(fetch, attempts=3, sleep=lambda _: None)

    assert calls["count"] == 1


def test_exhausted_retries_raise_the_last_error():
    calls = {"count": 0}

    def fetch():
        calls["count"] += 1
        raise RuntimeError("Could not connect to Lever: timed out")

    with pytest.raises(RuntimeError, match="timed out"):
        fetch_with_retry(fetch, attempts=3, base_delay=0, sleep=lambda _: None)

    assert calls["count"] == 3


def test_status_and_retry_classification():
    assert status_from_error(RuntimeError("HTTP 429 Too Many Requests")) == 429
    assert is_retryable(RuntimeError("HTTP 503")) is True
    assert is_retryable(RuntimeError("HTTP 404")) is False
    assert is_retryable(ValueError("bad board")) is False
    assert is_retryable(TimeoutError("timed out")) is True


def test_zero_delay_is_respected():
    sleeps = []
    calls = {"count": 0}

    def fetch():
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("HTTP 500")
        return "ok"

    fetch_with_retry(fetch, attempts=2, base_delay=0, sleep=sleeps.append)

    assert sleeps == []
