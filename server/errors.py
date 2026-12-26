OUR_MISTAKE = "Something went wrong on the server."


class ServiceError(Exception):
    """An AI service did not give us an answer. The text says what went wrong."""


def find_first_error(error: Exception) -> Exception:
    # A TaskGroup puts errors into groups, even inside each other.
    while isinstance(error, ExceptionGroup):
        error = error.exceptions[0]
    return error
