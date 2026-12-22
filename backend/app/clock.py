from datetime import UTC, datetime


def utc_today() -> str:
    return datetime.now(UTC).date().isoformat()
