from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from gist_api import (
    ApiError,
    AuthenticationError,
    BadRequestError,
    ConnectionError,
    Error,
    NotFoundError,
    PermissionError,
    RateLimitError,
    ServerError,
    UnprocessableEntityError,
)


def _from_response(
    status: int, body: str | bytes = "", headers: dict[str, str] | None = None
) -> ApiError:
    return ApiError.from_response(status=status, headers=headers or {}, body=body)


@pytest.mark.case("CORE-041")
def test_error_classes_form_expected_hierarchy(mode: str) -> None:
    assert issubclass(Error, Exception)
    assert issubclass(ConnectionError, Error)
    assert issubclass(ApiError, Error)


@pytest.mark.case("CORE-042")
def test_status_mapping_selects_documented_error_subclasses(mode: str) -> None:
    mappings = {
        400: BadRequestError,
        401: AuthenticationError,
        403: PermissionError,
        404: NotFoundError,
        422: UnprocessableEntityError,
        429: RateLimitError,
        500: ServerError,
        502: ServerError,
        503: ServerError,
    }
    for status, expected_class in mappings.items():
        error = _from_response(status)
        assert type(error) is expected_class
        assert isinstance(error, ApiError)
        assert error.status == status


@pytest.mark.case("CORE-043")
def test_other_non_2xx_status_returns_plain_api_error(mode: str) -> None:
    error = _from_response(409)

    assert type(error) is ApiError
    assert error.status == 409


@pytest.mark.case("CORE-044")
def test_error_parser_extracts_errors_code_message_and_lowercase_headers(mode: str) -> None:
    body = json.dumps(
        {
            "errors": [
                {
                    "code": "validation_error",
                    "message": "Email is invalid",
                    "field": "email",
                    "value": "bad",
                }
            ]
        }
    )

    error = _from_response(400, body, {"X-Request-Id": "req-123"})

    assert type(error) is BadRequestError
    assert error.status == 400
    assert error.headers == {"x-request-id": "req-123"}
    assert error.body == body
    assert error.code == "validation_error"
    assert str(error) == "Email is invalid"
    assert error.message == "Email is invalid"
    assert error.errors == [
        {
            "code": "validation_error",
            "message": "Email is invalid",
            "field": "email",
            "value": "bad",
        }
    ]


@pytest.mark.case("CORE-045")
def test_429_message_body_uses_message_field(mode: str) -> None:
    error = _from_response(429, json.dumps({"message": "Too many requests. Retry later."}))

    assert type(error) is RateLimitError
    assert str(error) == "Too many requests. Retry later."
    assert error.errors == []
    assert error.code is None


@pytest.mark.case("CORE-046")
def test_500_error_body_uses_error_field(mode: str) -> None:
    error = _from_response(500, json.dumps({"error": "Something went wrong"}))

    assert type(error) is ServerError
    assert str(error) == "Something went wrong"
    assert error.errors == []


@pytest.mark.case("CORE-047")
def test_503_string_errors_field_becomes_message(mode: str) -> None:
    error = _from_response(
        503, json.dumps({"status": "error", "errors": "Service temporarily unavailable"})
    )

    assert type(error) is ServerError
    assert str(error) == "Service temporarily unavailable"
    assert error.errors == []


@pytest.mark.case("CORE-048")
def test_empty_error_body_falls_back_to_http_status(mode: str) -> None:
    error = _from_response(401)

    assert type(error) is AuthenticationError
    assert str(error) == "HTTP 401"
    assert error.errors == []
    assert error.code is None
    assert error.body == ""


@pytest.mark.case("CORE-049")
def test_non_json_error_body_falls_back_to_http_status_and_keeps_raw_body(mode: str) -> None:
    html = "<html><body>Bad gateway</body></html>"

    error = _from_response(502, html)

    assert type(error) is ServerError
    assert str(error) == "HTTP 502"
    assert error.errors == []
    assert error.body == html


@pytest.mark.case("CORE-050")
def test_parsed_json_without_usable_message_falls_back_to_http_status(mode: str) -> None:
    body = json.dumps({"errors": [{"code": "bad", "message": ""}]})

    error = _from_response(422, body)

    assert str(error) == "HTTP 422"
    assert error.code == "bad"
    assert error.errors == [{"code": "bad", "message": ""}]


@pytest.mark.case("CORE-051")
def test_invalid_utf8_in_error_message_body_is_scrubbed(mode: str) -> None:
    error = _from_response(400, b'{"message":"bad \xff"}')

    assert type(error) is BadRequestError
    assert str(error).encode("utf-8").decode("utf-8") == str(error)
    assert "\ufffd" in str(error)


@pytest.mark.case("CORE-052")
def test_invalid_utf8_in_binary_error_body_is_scrubbed(mode: str) -> None:
    error = _from_response(422, b'{"errors":[{"code":"x","message":"bad \xff"}]}')

    assert type(error) is UnprocessableEntityError
    assert str(error).encode("utf-8").decode("utf-8") == str(error)
    assert error.errors[0]["message"].encode("utf-8").decode("utf-8") == error.errors[0]["message"]


@pytest.mark.case("CORE-053")
def test_invalid_utf8_in_string_errors_field_is_scrubbed(mode: str) -> None:
    error = _from_response(503, b'{"errors":"\xff "}')

    assert type(error) is ServerError
    assert str(error).encode("utf-8").decode("utf-8") == str(error)


@pytest.mark.case("CORE-054")
def test_errors_keeps_only_object_entries_and_reads_first_object(mode: str) -> None:
    body = json.dumps({"errors": [None, 5, {"code": "x", "message": "Bad input"}]})

    error = _from_response(400, body)

    assert error.errors == [{"code": "x", "message": "Bad input"}]
    assert error.code == "x"
    assert str(error) == "Bad input"


@pytest.mark.case("CORE-055")
def test_direct_api_error_construction_stores_only_object_errors(mode: str) -> None:
    error = ApiError("failed", errors=[None, 5, {"code": "x"}])

    assert error.errors == [{"code": "x"}]
    assert str(error) == "failed"


@pytest.mark.case("CORE-056")
def test_http_200_error_body_builder_keeps_real_status_and_headers(mode: str) -> None:
    body = json.dumps({"errors": ["Failed to create article for en locale."]})

    error = ApiError.from_error_body(status=200, headers={"X-Id": "1"}, body=body)

    assert type(error) is UnprocessableEntityError
    assert error.status == 200
    assert str(error) == "Failed to create article for en locale."
    assert error.headers == {"x-id": "1"}


@pytest.mark.case("CORE-057")
def test_http_200_error_body_builder_falls_back_to_generic_message(mode: str) -> None:
    body = json.dumps({"errors": [422, ""]})

    error = ApiError.from_error_body(status=200, headers={}, body=body)

    assert str(error) == "The API returned errors with HTTP 200"


@pytest.mark.case("CORE-058")
def test_first_non_empty_string_error_is_message_when_no_object_entries(mode: str) -> None:
    body = json.dumps({"errors": ["", "Invalid email"]})

    error = _from_response(422, body)

    assert str(error) == "Invalid email"
    assert error.errors == []


@pytest.mark.case("CORE-059")
def test_rate_limit_error_parses_limit_and_reset_at_from_headers(mode: str) -> None:
    epoch = 1800000000
    error = _from_response(
        429,
        headers={"x-ratelimit-limit": "100", "x-ratelimit-reset": str(epoch)},
    )

    assert type(error) is RateLimitError
    assert error.limit == 100
    assert error.reset_at == datetime.fromtimestamp(epoch, tz=timezone.utc)
    assert error.reset_at is not None
    assert error.reset_at.tzinfo is not None
    assert error.reset_at.utcoffset() is not None
    assert error.reset_at.tzinfo.utcoffset(error.reset_at) == timezone.utc.utcoffset(None)


@pytest.mark.case("CORE-060")
def test_rate_limit_error_leaves_invalid_headers_null(mode: str) -> None:
    error = _from_response(
        429,
        headers={"x-ratelimit-limit": "nope", "x-ratelimit-reset": "soon"},
    )

    assert type(error) is RateLimitError
    assert error.limit is None
    assert error.reset_at is None
