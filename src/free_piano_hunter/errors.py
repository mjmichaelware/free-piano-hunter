"""Shared exception types."""


class HunterError(Exception):
    """Base error for Free Piano Hunter."""


class ConfigError(HunterError):
    """Invalid or missing configuration."""


class SourceError(HunterError):
    """A listing source failed."""


class Blocked(SourceError):
    """A source denied access or rate-limited the client."""


class Unavailable(SourceError):
    """A source is optional and currently unavailable."""
