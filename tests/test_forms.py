from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List
from gist_api.resources.forms import AsyncForms, Forms


@pytest.fixture
def forms(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (Forms if mode == "sync" else AsyncForms)(client._transport)


@pytest.mark.case("RES-206")
@pytest.mark.operation("forms.list")
def test_forms_list_passes_list_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/forms?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"forms": [{"id": 3, "title": "Contact us"}], "pages": {}},
        )
    )

    page = run(forms.list(page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 3, "title": "Contact us"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-207")
@pytest.mark.operation("forms.find")
def test_forms_find_looks_up_by_form_id_and_unwraps_form_envelope(
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/forms?form_id=12").mock(
        return_value=httpx.Response(200, json={"form": {"id": 12, "title": "Contact us"}})
    )

    result = run(forms.find(12))

    assert result == {"id": 12, "title": "Contact us"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-208")
@pytest.mark.operation("forms.find")
def test_forms_find_encodes_form_id_with_spaces_in_query(
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/forms?form_id=abc+1").mock(
        return_value=httpx.Response(200, json={"form": {"id": "abc 1"}})
    )

    result = run(forms.find("abc 1"))

    assert result == {"id": "abc 1"}
    assert route.calls[0].request.url.raw_path == b"/forms?form_id=abc+1"
    assert len(route.calls) == 1


@pytest.mark.case("RES-209")
@pytest.mark.operation("forms.submissions")
def test_forms_submissions_returns_list_and_follows_next_page(
    mode: str,
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    second_route = respx_mock.get("https://api.getgist.com/forms/5/submissions?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"form_subscriptions": [{"id": 102, "email": "b@x.com"}]},
        )
    )
    first_route = respx_mock.get("https://api.getgist.com/forms/5/submissions").mock(
        return_value=httpx.Response(
            200,
            json={
                "form_subscriptions": [{"id": 101, "email": "a@x.com"}],
                "page": {"next": "https://api.getgist.com/forms/5/submissions?page=2"},
            },
        )
    )

    page = run(forms.submissions(5))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 101, "email": "a@x.com"}]
    assert page.has_next_page is True

    next_page = run(page.next_page())

    assert next_page is not None
    assert next_page.to_list() == [{"id": 102, "email": "b@x.com"}]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1


@pytest.mark.case("RES-210")
@pytest.mark.operation("forms.submissions")
def test_forms_submissions_passes_query_params(
    mode: str,
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/forms/5/submissions?per_page=10").mock(
        return_value=httpx.Response(200, json={"form_subscriptions": [{"id": 101}]})
    )

    page = run(forms.submissions(5, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 101}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-211")
@pytest.mark.operation("forms.subscribe")
def test_forms_subscribe_posts_attributes_and_returns_whole_body(
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 101, "email": "a@x.com"}
    route = respx_mock.post("https://api.getgist.com/forms/5/subscribe").mock(
        return_value=httpx.Response(200, json=response_body)
    )
    attrs = {"email": "a@x.com"}

    result = run(forms.subscribe(5, attrs))

    assert result == response_body
    assert json.loads(route.calls[0].request.content) == {"email": "a@x.com"}
    assert attrs == {"email": "a@x.com"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-212")
@pytest.mark.operation("forms.find")
@pytest.mark.operation("forms.subscribe")
@pytest.mark.operation("forms.submissions")
def test_forms_id_validation_rejects_null_and_blank_ids_before_io(
    run: Callable[[Any], Any],
    forms: Any,
    respx_mock: respx.MockRouter,
) -> None:
    calls = (
        lambda: forms.find(None),
        lambda: forms.find(" "),
        lambda: forms.subscribe(None, email="a@x.com"),
        lambda: forms.submissions(None),
    )
    for call in calls:
        with pytest.raises(ValueError, match="^id is required$"):
            run(call())

    assert len(respx_mock.routes) == 0
