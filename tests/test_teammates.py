from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, NotFoundError


@pytest.fixture
def teammates(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").teammates


@pytest.mark.case("RES-297")
@pytest.mark.operation("teammates.list")
def test_teammates_list_unwraps_teammates_into_list_without_next_page(
    mode: str,
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teammates").mock(
        return_value=httpx.Response(
            200,
            json={"teammates": [{"id": 3, "name": "Ada"}], "pages": {}},
        )
    )

    page = run(teammates.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 3, "name": "Ada"}]
    assert page.has_next_page is False
    assert len(route.calls) == 1


@pytest.mark.case("RES-298")
@pytest.mark.operation("teammates.find")
def test_teammates_find_fetches_by_id_and_unwraps_teammate_envelope(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teammates/5").mock(
        return_value=httpx.Response(200, json={"teammate": {"id": 5, "name": "Ada"}})
    )

    result = run(teammates.find(5))

    assert result == {"id": 5, "name": "Ada"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-299")
@pytest.mark.operation("teammates.find")
def test_teammates_find_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(teammates.find(None))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-300")
@pytest.mark.operation("teammates.find")
def test_teammates_find_rejects_blank_id_before_io(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(teammates.find(" "))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-301")
@pytest.mark.operation("teammates.find")
def test_teammates_find_percent_encodes_id_in_path(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teammates/a%2Fb").mock(
        return_value=httpx.Response(200, json={"teammate": {"id": "a/b"}})
    )

    result = run(teammates.find("a/b"))

    assert result == {"id": "a/b"}
    assert route.calls[0].request.url.raw_path == b"/teammates/a%2Fb"
    assert len(route.calls) == 1


@pytest.mark.case("RES-302")
@pytest.mark.operation("teammates.find_by")
def test_teammates_find_by_fetches_by_email_and_unwraps_teammate_envelope(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teammates?email=a%40example.com").mock(
        return_value=httpx.Response(
            200,
            json={"teammate": {"id": 5, "email": "a@example.com"}},
        )
    )

    result = run(teammates.find_by(email="a@example.com"))

    assert result == {"id": 5, "email": "a@example.com"}
    assert route.calls[0].request.url.raw_path == b"/teammates?email=a%40example.com"
    assert len(route.calls) == 1


@pytest.mark.case("RES-303")
@pytest.mark.operation("teammates.find_by")
def test_teammates_find_by_raises_not_found_error_when_no_teammate_matches(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teammates?email=missing%40example.com").mock(
        return_value=httpx.Response(
            404,
            json={"errors": [{"code": "not_found", "message": "Couldn't find Teammate"}]},
        )
    )

    with pytest.raises(NotFoundError) as exc_info:
        run(teammates.find_by(email="missing@example.com"))

    assert str(exc_info.value) == "Couldn't find Teammate"
    assert len(route.calls) == 1


@pytest.mark.case("RES-304")
@pytest.mark.operation("teammates.find_by")
def test_teammates_find_by_rejects_blank_email_before_io(
    run: Callable[[Any], Any],
    teammates: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for email in (None, "", "   "):
        with pytest.raises(ValueError, match="^email must not be blank$"):
            run(teammates.find_by(email=email))

    assert len(respx_mock.calls) == 0


def test_teammate_email_type_rejected_before_request(teammates, run, respx_mock):
    with pytest.raises(TypeError):
        run(teammates.find_by(email=["a@example.com"]))
    assert not respx_mock.calls
