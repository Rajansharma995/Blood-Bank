import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions, serializers
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    """
    Return every error in one predictable shape so the frontend can show it:

        {"detail": "<summary>", "errors": {"field": ["message", ...], ...}}
    """
    if isinstance(exc, DjangoValidationError):
        exc = serializers.ValidationError(getattr(exc, "message_dict", None) or exc.messages)

    response = exception_handler(exc, context)
    if response is None:
        # Unhandled error -> Django returns a 500; log it with context.
        logger.exception("Unhandled API error in %s", context.get("view"))
        return None

    data = response.data
    explicit_code = None
    if isinstance(data, dict) and "code" in data:
        explicit_code = data["code"][0] if isinstance(data["code"], (list, tuple)) else data["code"]
    if isinstance(exc, exceptions.Throttled):
        wait = f" Please wait {int(exc.wait)} seconds and try again." if exc.wait else " Please try again later."
        response.data = {"detail": "Too many attempts." + wait, "errors": {}}
        return response

    if isinstance(data, dict) and set(data.keys()) <= {"detail", "code", "messages"}:
        detail = data.get("detail", "Request failed.")
        if isinstance(detail, (list, tuple)):
            detail = detail[0] if detail else "Request failed."
        detail = str(detail)
        errors = {}
    else:
        errors = data if isinstance(data, dict) else {"non_field_errors": data}
        field_errors = {k: v for k, v in errors.items() if k not in ("non_field_errors", "detail")}
        if field_errors:
            detail = "Please correct the highlighted fields."
        else:
            detail = _first_message(errors) or "Request failed."

    response.data = {"detail": detail, "errors": errors}
    # A machine-readable code lets the frontend react (e.g. offer "resend verification email").
    if isinstance(exc, exceptions.APIException):
        codes = exc.get_codes()
        if isinstance(codes, str):
            response.data["code"] = codes
    if explicit_code:
        response.data["code"] = str(explicit_code)
    return response


def _first_message(errors):
    for value in errors.values():
        if isinstance(value, (list, tuple)) and value:
            first = value[0]
            return _first_message(first) if isinstance(first, dict) else str(first)
        if isinstance(value, dict):
            return _first_message(value)
        if value:
            return str(value)
    return None
