from __future__ import annotations

import platform
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

import gist_api
from gist_api import AsyncClient, Client


def _construct(mode: str, **kwargs: Any) -> Client | AsyncClient:
    cls: type[Client] | type[AsyncClient] = Client if mode == "sync" else AsyncClient
    return cls(**kwargs)


@pytest.mark.case("CORE-001")
def test_client_defaults_to_public_api_base_url(mode: str) -> None:
    client = _construct(mode, access_token="tok")

    assert gist_api.DEFAULT_BASE_URL == "https://api.getgist.com"
    assert client.base_url == gist_api.DEFAULT_BASE_URL


@pytest.mark.case("CORE-002")
def test_client_rejects_null_token(mode: str) -> None:
    with pytest.raises(ValueError, match="^access_token is required$"):
        _construct(mode, access_token=None)


@pytest.mark.case("CORE-003")
def test_client_rejects_blank_token(mode: str) -> None:
    for token in ("", "   "):
        with pytest.raises(ValueError, match="^access_token is required$"):
            _construct(mode, access_token=token)


@pytest.mark.case("CORE-004")
@pytest.mark.operation("teams.list")
def test_client_normalizes_tokens_with_or_without_bearer_prefix(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, json={"teams": []})
    )

    for index, token in enumerate(("tok", "Bearer tok", "bearer  tok"), start=1):
        client = make_client(access_token=token)

        result = run(client.teams.list())

        assert len(result) == 0
        assert len(route.calls) == index
        assert route.calls[-1].request.headers["authorization"] == "Bearer tok"


@pytest.mark.case("CORE-005")
def test_client_rejects_control_characters_without_echoing_token(mode: str) -> None:
    token = "secret-value\r\nX-Injected: evil"

    with pytest.raises(ValueError) as exc_info:
        _construct(mode, access_token=token)

    message = str(exc_info.value)
    assert message == "access_token contains invalid characters"
    assert "secret-value" not in message
    assert "Injected" not in message


@pytest.mark.case("CORE-006")
def test_client_strips_trailing_slash_from_base_url(mode: str) -> None:
    client = _construct(mode, access_token="tok", base_url="https://example.test/")

    assert client.base_url == "https://example.test"


@pytest.mark.case("CORE-007")
@pytest.mark.operation("teams.list")
def test_client_requests_use_base_url_with_or_without_trailing_slash(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://example.test/teams").mock(
        return_value=httpx.Response(200, json={"teams": []})
    )

    for index, base_url in enumerate(("https://example.test/", "https://example.test"), start=1):
        client = make_client(access_token="tok", base_url=base_url)

        run(client.teams.list())

        assert len(route.calls) == index


@pytest.mark.case("CORE-008")
def test_client_rejects_invalid_base_url(mode: str) -> None:
    for base_url in ("ftp://x", "nope"):
        with pytest.raises(ValueError, match="^base_url must be an http\\(s\\) URL$"):
            _construct(mode, access_token="tok", base_url=base_url)


@pytest.mark.case("CORE-009")
def test_client_rejects_base_url_with_credentials_query_or_fragment(mode: str) -> None:
    message = "base_url must be an http(s) URL without credentials, query or fragment"

    for base_url in ("https://u:p@x.test", "https://x.test?a=1", "https://x.test#f"):
        with pytest.raises(ValueError) as exc_info:
            _construct(mode, access_token="tok", base_url=base_url)
        assert str(exc_info.value) == message


@pytest.mark.case("CORE-010")
def test_client_rejects_negative_max_retries(mode: str) -> None:
    with pytest.raises(ValueError):
        _construct(mode, access_token="tok", max_retries=-1)


@pytest.mark.case("CORE-011")
def test_client_rejects_non_integer_max_retries(mode: str) -> None:
    for value in ("2", 1.5, True):
        with pytest.raises(TypeError):
            _construct(mode, access_token="tok", max_retries=value)


@pytest.mark.case("CORE-012")
def test_client_accepts_zero_max_retries(mode: str) -> None:
    client = _construct(mode, access_token="tok", max_retries=0)

    assert client.base_url == "https://api.getgist.com"


@pytest.mark.case("CORE-013")
def test_client_rejects_non_positive_or_non_numeric_timeouts(mode: str) -> None:
    for value in (0, -1, 0.0, -0.5):
        for option in ("open_timeout", "read_timeout"):
            with pytest.raises(ValueError):
                _construct(mode, access_token="tok", **{option: value})

    for value in ("5", None):
        for option in ("open_timeout", "read_timeout"):
            with pytest.raises(TypeError):
                _construct(mode, access_token="tok", **{option: value})


@pytest.mark.case("CORE-014")
def test_client_representation_hides_access_token(mode: str) -> None:
    client = _construct(mode, access_token="tok")

    text = repr(client)

    assert "https://api.getgist.com" in text
    assert "tok" not in text


@pytest.mark.case("CORE-015")
def test_client_representation_shows_custom_base_url(mode: str) -> None:
    client = _construct(mode, access_token="tok", base_url="https://example.test")

    text = repr(client)

    assert "https://example.test" in text
    assert "tok" not in text


@pytest.mark.case("CORE-016")
def test_client_exposes_no_token_reader(mode: str) -> None:
    client = _construct(mode, access_token="tok")

    assert not hasattr(client, "access_token")
    assert not hasattr(client, "token")


@pytest.mark.case("CORE-017")
@pytest.mark.operation("client.token_info")
def test_token_info_gets_and_returns_whole_body(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    body = {"workspace_id": "abc", "token_type": "api_key", "expires_in": 0}
    route = respx_mock.get("https://api.getgist.com/token/info").mock(
        return_value=httpx.Response(200, json=body)
    )
    client = make_client(access_token="tok")

    result = run(client.token_info())

    assert result == body
    assert len(route.calls) == 1


@pytest.mark.case("CORE-018")
@pytest.mark.operation("client.token_info")
def test_token_info_raises_unprocessable_entity_on_http_200_errors_body(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/token/info").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )
    client = make_client(access_token="tok")

    with pytest.raises(gist_api.UnprocessableEntityError) as exc_info:
        run(client.token_info())

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("CORE-019")
@pytest.mark.operation("teams.list")
def test_requests_send_accept_and_user_agent_without_content_type_on_get(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, json={"teams": []})
    )
    client = make_client(access_token="tok")

    run(client.teams.list())

    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["accept"] == "application/json"
    assert (
        request.headers["user-agent"] == f"gist-api-python/1.0.0 python/{platform.python_version()}"
    )
    assert "content-type" not in request.headers
