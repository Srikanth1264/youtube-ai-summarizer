"""Provider failure handling with no external dependencies."""
from time import sleep


class TranscriptError(RuntimeError):
    """Caption retrieval errors with a safe message for the UI."""


def classify_error(error):
    seen = set()
    first = None
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        if isinstance(error, TranscriptError):
            return "transcript"
        for attr in ("code", "status_code", "status"):
            value = getattr(error, attr, None)
            if callable(value):
                try:
                    value = value()
                except Exception:
                    continue
            name = str(getattr(value, "name", value)).upper()
            if name in {"502", "503", "504", "UNAVAILABLE", "BAD_GATEWAY", "GATEWAY_TIMEOUT"}:
                return "overload"
            if name in {"429", "RESOURCE_EXHAUSTED", "TOO_MANY_REQUESTS"}:
                return "quota"
            if name in {"401", "403", "UNAUTHENTICATED", "PERMISSION_DENIED", "API_KEY_INVALID"}:
                return "auth"
            if name in {"404", "NOT_FOUND"}:
                return "model"
            if name in {"400", "INVALID_ARGUMENT", "FAILED_PRECONDITION"}:
                first = first or "configuration"
        if isinstance(error, TimeoutError) or type(error).__name__ in {
            "ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout", "DeadlineExceeded"
        }:
            first = first or "timeout"
        error = error.__cause__ or error.__context__
    return first or "unknown"


def user_message(error, stage):
    if isinstance(error, TranscriptError):
        return str(error)
    detail = {
        "overload": "Gemini is temporarily overloaded. Try again shortly.",
        "quota": "Gemini reached a rate or quota limit. Check your Google project quota.",
        "auth": "Check your Google API key and its project's Gemini permissions.",
        "model": "The configured Gemini model was not found or is unavailable to your project.",
        "configuration": "Gemini rejected the request. Check the API key and configured model.",
        "timeout": "The request timed out. You can retry it.",
    }.get(classify_error(error), "Something went wrong. You can retry it.")
    return f"{stage}: {detail}"


def stream_with_retry(make_stream, pause=sleep):
    """Retry one temporary outage only if no visible text has been yielded."""
    for attempt in range(2):
        visible = False
        prefix = []
        try:
            for chunk in make_stream():
                if not visible:
                    if not chunk.strip():
                        prefix.append(chunk)
                        continue
                    visible = True
                    yield from prefix
                yield chunk
            if not visible:
                yield from prefix
            return
        except Exception as error:
            if visible or attempt or classify_error(error) != "overload":
                raise
            pause(1)
