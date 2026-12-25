from collections.abc import Iterable


def one_of(column: str, *groups: Iterable[str]) -> str:
    values = [value for group in groups for value in group]
    return f"{column} IN ({', '.join(f"'{value}'" for value in values)})"


def plain_date(column: str) -> str:
    return f"{column} ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}$'"


def magnitude(column: str) -> str:
    """Postgres sorts NaN above Infinity, so NaN fails too."""
    return f"{column} >= 0 AND {column} < 'Infinity'"


def positive(column: str) -> str:
    return f"{column} > 0 AND {column} < 'Infinity'"


def together(*columns: str) -> str:
    """All of `columns` are set, or none is."""
    first, *rest = columns
    return " AND ".join(f"({first} IS NULL) = ({column} IS NULL)" for column in rest)
