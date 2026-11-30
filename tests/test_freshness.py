import subprocess

import pytest

from scripts.freshness import (
    FRESHNESS_VERIFIED,
    STALE,
    STRUCTURAL_ONLY,
    calculate_source_age,
    evaluate_freshness,
    parse_max_age,
)


@pytest.mark.parametrize(
    ("value", "seconds"),
    [("7d", 604800), ("24h", 86400), ("30m", 1800), ("45s", 45)],
)
def test_parses_max_age_duration_strings(value, seconds):
    assert parse_max_age(value) == seconds


def test_fresh_local_source_is_verified(tmp_path):
    source = tmp_path / "source.txt"
    source.write_text("fictional fixture\n", encoding="utf-8")
    now = 2_000_000_000.0
    source_age = 120.0
    source.touch()
    import os

    os.utime(source, (now - source_age, now - source_age))

    result = evaluate_freshness(
        {"source": "source.txt", "max_age": "7d"}, tmp_path, now=now
    )

    assert result["state"] == FRESHNESS_VERIFIED
    assert result["actual_age_seconds"] == pytest.approx(source_age)
    assert result["source_checked"] == "source.txt"


def test_stale_local_source_returns_distinct_stale_state(tmp_path, monkeypatch):
    source = tmp_path / "source.txt"
    source.write_text("fictional fixture\n", encoding="utf-8")
    now = 2_000_000_000.0
    source_age = 3600.0
    import os

    os.utime(source, (now - source_age, now - source_age))
    monkeypatch.setattr(
        "scripts.freshness.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 1, "", ""),
    )

    result = evaluate_freshness(
        {"source": "source.txt", "max_age": "30m"}, tmp_path, now=now
    )

    assert result["state"] == STALE
    assert result["actual_age_seconds"] == pytest.approx(source_age)


def test_strict_mode_rejects_source_without_max_age(tmp_path):
    with pytest.raises(ValueError, match="requires max_age"):
        evaluate_freshness({"source": "source.txt"}, tmp_path, strict=True)


def test_strict_mode_rejects_max_age_without_source(tmp_path):
    with pytest.raises(ValueError, match="requires source"):
        evaluate_freshness({"max_age": "7d"}, tmp_path, strict=True)


def test_url_without_last_updated_is_a_validation_error(tmp_path):
    with pytest.raises(ValueError, match="requires last_updated"):
        evaluate_freshness(
            {"source": "https://example.invalid/data", "max_age": "7d"},
            tmp_path,
            now=2_000_000_000.0,
        )


def test_url_with_caller_timestamp_is_compared_locally_only(tmp_path):
    result = evaluate_freshness(
        {
            "source": "https://example.invalid/data",
            "last_updated": "2033-05-18T03:33:20Z",
            "max_age": "7d",
        },
        tmp_path,
        now=2_000_000_000.0,
    )

    assert result["state"] == STRUCTURAL_ONLY
    assert result["actual_age_seconds"] == pytest.approx(0.0)
    assert result["source_checked"] == "https://example.invalid/data"


def test_untracked_file_age_falls_back_to_modification_time(tmp_path, monkeypatch):
    source = tmp_path / "source.txt"
    source.write_text("fictional fixture\n", encoding="utf-8")
    now = 2_000_000_000.0
    source_age = 90.0
    import os

    os.utime(source, (now - source_age, now - source_age))
    calls = []

    def report_untracked(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 1, "", "not tracked")

    monkeypatch.setattr("scripts.freshness.subprocess.run", report_untracked)
    age = calculate_source_age(tmp_path, "source.txt", now=now)

    assert age == pytest.approx(source_age)
    assert len(calls) == 1
    assert isinstance(calls[0][0], list)
    assert "shell" not in calls[0][1]
