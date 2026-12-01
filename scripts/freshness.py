"""Declared-source age checks; these helpers never fetch source content.

freshness verification confirms the age of the declared source only, not its content or correctness, and anyone who can write the source can write a false one.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit

FRESHNESS_VERIFIED = "FRESHNESS_VERIFIED"
STRUCTURAL_ONLY = "STRUCTURAL_ONLY"
STALE = "stale"

_DURATION_TOKEN = re.compile(
    r"(?P<amount>\d+)\s*(?P<unit>weeks?|w|days?|d|hours?|h|minutes?|mins?|m|seconds?|secs?|s)",
    re.IGNORECASE,
)
_DURATION_SECONDS = {
    "w": 7 * 24 * 60 * 60,
    "week": 7 * 24 * 60 * 60,
    "weeks": 7 * 24 * 60 * 60,
    "d": 24 * 60 * 60,
    "day": 24 * 60 * 60,
    "days": 24 * 60 * 60,
    "h": 60 * 60,
    "hour": 60 * 60,
    "hours": 60 * 60,
    "m": 60,
    "min": 60,
    "mins": 60,
    "minute": 60,
    "minutes": 60,
    "s": 1,
    "sec": 1,
    "secs": 1,
    "second": 1,
    "seconds": 1,
}


def parse_max_age(value: str) -> int:
    """Convert a positive duration such as ``7d`` or ``1h 30m`` to seconds.

    Accepted units are seconds, minutes, hours, days, and weeks; unit names
    may be abbreviated to ``s``, ``m``, ``h``, ``d``, or ``w``. Adjacent
    tokens and tokens separated by whitespace are both accepted.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("max_age must be a non-empty duration string")

    text = value.strip()
    cursor = 0
    total = 0
    token_count = 0
    while cursor < len(text):
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor == len(text):
            break
        match = _DURATION_TOKEN.match(text, cursor)
        if match is None:
            raise ValueError(f"invalid max_age duration: {value!r}")
        amount = int(match.group("amount"))
        unit = match.group("unit").lower()
        total += amount * _DURATION_SECONDS[unit]
        token_count += 1
        cursor = match.end()

    if not token_count or total <= 0:
        raise ValueError("max_age must be a positive duration")
    return total


def calculate_source_age(repo_root: str | Path, source: str, *, now: float | None = None) -> float:
    """Return the age in seconds of a repository-relative local source file.

    For a tracked path, the timestamp of its latest git commit is used. For an
    untracked path (or when git is unavailable), filesystem modification time
    is used. Git commands are passed as argument lists and never use a shell.
    Absolute paths, paths escaping the repository, directories, and future
    timestamps are rejected.
    """
    current = time.time() if now is None else float(now)
    if not isinstance(source, str) or not source.strip() or "\\" in source:
        raise ValueError("source must be a repo-relative POSIX file path")

    relative = Path(source)
    if relative.is_absolute() or any(part in {".", ".."} for part in relative.parts):
        raise ValueError("source must stay within the repository")

    root = Path(repo_root).resolve(strict=True)
    file_path = (root / relative).resolve(strict=True)
    try:
        file_path.relative_to(root)
    except ValueError as exc:
        raise ValueError("source must stay within the repository") from exc
    if not file_path.is_file():
        raise ValueError("source must name a file")

    git_prefix = ["git", "-C", str(root)]
    tracked = False
    try:
        listing = subprocess.run(
            git_prefix + ["ls-files", "--error-unmatch", "--", ":(literal)" + relative.as_posix()],
            capture_output=True,
            text=True,
            check=False,
        )
        tracked = listing.returncode == 0
    except OSError:
        # A non-git environment is treated like an untracked source.
        tracked = False

    if tracked:
        try:
            logged = subprocess.run(
                git_prefix + ["log", "-1", "--format=%ct", "--", ":(literal)" + relative.as_posix()],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            raise ValueError("could not read the tracked source commit timestamp") from exc
        if logged.returncode != 0 or not logged.stdout.strip():
            raise ValueError("could not read the tracked source commit timestamp")
        try:
            timestamp = float(logged.stdout.strip())
        except ValueError as exc:
            raise ValueError("git returned an invalid source timestamp") from exc
    else:
        timestamp = file_path.stat().st_mtime

    age = current - timestamp
    if age < 0:
        raise ValueError("source timestamp is in the future")
    return age


def _current_timestamp(now: float | None) -> float:
    """Normalize an optional Unix timestamp for one evaluation."""
    return time.time() if now is None else float(now)


def _parse_last_updated(value: object) -> float:
    """Parse a timezone-aware ISO-8601 timestamp without making a request."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("URL source requires a timezone-aware last_updated timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("last_updated must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("last_updated must include a timezone")
    return parsed.timestamp()


def evaluate_freshness(
    row: Mapping,
    repo_root: str | Path,
    *,
    strict: bool = False,
    now: float | None = None,
) -> dict[str, object]:
    """Evaluate a ``source``/``max_age`` row and return its state and age.

    The result has ``state``, ``actual_age_seconds``, and ``source_checked``
    fields. Local source timestamps compared against a limit return
    ``FRESHNESS_VERIFIED`` when fresh; URL timestamps are only caller-provided
    metadata and return ``STRUCTURAL_ONLY`` when within limit. Any compared
    source older than its limit returns the distinct ``stale`` state. URL
    sources are never fetched. In strict mode, a max_age without a source and
    a source without max_age are validation errors.
    """
    if not isinstance(row, Mapping):
        raise ValueError("freshness row must be a mapping")
    unknown = set(row) - {"source", "max_age", "last_updated"}
    if unknown:
        raise ValueError(f"unknown freshness fields: {sorted(unknown)!r}")

    raw_source = row.get("source")
    if raw_source is not None and not isinstance(raw_source, str):
        raise ValueError("source must be a string")
    source = raw_source.strip() if isinstance(raw_source, str) else ""
    has_source = bool(source)

    raw_max_age = row.get("max_age")
    has_max_age = raw_max_age is not None and raw_max_age != ""
    if strict and has_max_age and not has_source:
        raise ValueError("strict freshness requires source when max_age is declared")
    if strict and has_source and not has_max_age:
        raise ValueError("strict freshness requires max_age when source is declared")

    if not has_source:
        if row.get("last_updated") not in (None, ""):
            raise ValueError("last_updated requires a URL source")
        return {
            "state": STRUCTURAL_ONLY,
            "actual_age_seconds": None,
            "source_checked": None,
        }

    parsed_url = urlsplit(source)
    is_url = parsed_url.scheme.lower() in {"http", "https"}
    if parsed_url.scheme and not is_url:
        raise ValueError("only HTTP(S) URL sources are supported")
    current = _current_timestamp(now)

    if is_url:
        if not parsed_url.netloc:
            raise ValueError("URL source must include a host")
        if row.get("last_updated") in (None, ""):
            raise ValueError("URL source requires last_updated; URL sources are never fetched")
        timestamp = _parse_last_updated(row["last_updated"])
        age = current - timestamp
        if age < 0:
            raise ValueError("last_updated timestamp is in the future")
    else:
        if row.get("last_updated") not in (None, ""):
            raise ValueError("last_updated is only valid for a URL source")
        age = calculate_source_age(repo_root, source, now=current)

    if not has_max_age:
        return {
            "state": STRUCTURAL_ONLY,
            "actual_age_seconds": age,
            "source_checked": source,
        }

    limit = parse_max_age(raw_max_age)
    if age > limit:
        state = STALE
    elif is_url:
        # A caller-supplied URL date does not verify the remote source itself.
        state = STRUCTURAL_ONLY
    else:
        state = FRESHNESS_VERIFIED
    return {
        "state": state,
        "actual_age_seconds": age,
        "source_checked": source,
    }
