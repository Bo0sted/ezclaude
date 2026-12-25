"""Errors that are shown to the user as a plain message."""


class EzError(Exception):
    """Something the user should read. Never retried on its own."""


class NetworkError(EzError):
    """The download server could not be reached. Worth trying again later."""


class VerificationError(EzError):
    """A download did not match what Anthropic signed. Nothing was installed."""
