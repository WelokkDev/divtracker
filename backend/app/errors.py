class NotFound(LookupError):
    """The message names what is missing."""


class Refused(Exception):
    """The request conflicts with what is recorded. The message says why."""
