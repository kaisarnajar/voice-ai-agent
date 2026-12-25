"""Errors that more than one part of the server uses."""


class ServiceError(Exception):
    """An AI service did not give us an answer. The text says what went wrong."""
