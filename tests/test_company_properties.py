from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.company_properties import AsyncCompanyProperties, CompanyProperties


@pytest.fixture
def company_properties(
    mode: str, make_client: Callable[..., Any]
) -> CompanyProperties | AsyncCompanyProperties:
    client = make_client(access_token="tok")
    cls = CompanyProperties if mode == "sync" else AsyncCompanyProperties
    return cls(client._transport)


@pytest.mark.case("RES-064")
@pytest.mark.operation("company_properties.list")
def test_company_properties_list_returns_list(
    company_properties: CompanyProperties | AsyncCompanyProperties,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/company_properties").mock(
        return_value=httpx.Response(
            200,
            json={"company_properties": [{"id": 1, "name": "Industry"}], "pages": {}},
        )
    )

    page = run(company_properties.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Industry"}]
    assert page.pages == {}
    assert len(route.calls) == 1


@pytest.mark.case("RES-065")
@pytest.mark.operation("company_properties.create")
def test_company_properties_create_posts_keyword_attributes_and_unwraps_property(
    company_properties: CompanyProperties | AsyncCompanyProperties,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/company_properties").mock(
        return_value=httpx.Response(201, json={"company_property": {"id": 9, "name": "Industry"}})
    )

    result = run(company_properties.create(name="Industry"))

    assert result == {"id": 9, "name": "Industry"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Industry"}


@pytest.mark.case("RES-066")
@pytest.mark.operation("company_properties.create")
def test_company_properties_create_posts_positional_string_keyed_map(
    company_properties: CompanyProperties | AsyncCompanyProperties,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/company_properties").mock(
        return_value=httpx.Response(201, json={"company_property": {"id": 9, "name": "Industry"}})
    )

    result = run(company_properties.create({"name": "Industry"}))

    assert result == {"id": 9, "name": "Industry"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Industry"}


@pytest.mark.case("RES-067")
@pytest.mark.operation("company_properties.create")
def test_company_properties_create_raises_on_http_200_errors_body(
    company_properties: CompanyProperties | AsyncCompanyProperties,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/company_properties").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(company_properties.create(name="Industry"))

    assert len(route.calls) == 1


@pytest.mark.operation("company_properties.create")
def test_company_properties_create_merges_keywords_without_mutating_caller_input(
    company_properties: CompanyProperties | AsyncCompanyProperties,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/company_properties").mock(
        return_value=httpx.Response(201, json={"company_property": {"id": 9}})
    )
    attrs: dict[Any, Any] = {"name": "Old", "description": "Tier"}
    attrs_copy = {"name": "Old", "description": "Tier"}

    run(company_properties.create(attrs, name="Industry"))

    assert json.loads(route.calls[0].request.content) == {
        "name": "Industry",
        "description": "Tier",
    }
    assert attrs == attrs_copy
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(company_properties.create(["not-a-map"]))
    assert len(route.calls) == 1
