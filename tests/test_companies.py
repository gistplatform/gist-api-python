from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, NotFoundError, UnprocessableEntityError
from gist_api.resources.companies import AsyncCompanies, Companies


@pytest.fixture
def companies(mode: str, make_client: Callable[..., Any]) -> Companies | AsyncCompanies:
    client = make_client(access_token="tok")
    cls = Companies if mode == "sync" else AsyncCompanies
    return cls(client._transport)


@pytest.mark.case("RES-045")
@pytest.mark.operation("companies.list")
def test_companies_list_rejects_single_record_lookup_fields_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(
        ValueError, match="^external_id looks up one record; use companies\\.find_by$"
    ):
        run(companies.list(external_id="ext-1"))
    with pytest.raises(ValueError, match="^domain looks up one record; use companies\\.find_by$"):
        run(companies.list(domain="acme.com", page=2))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-046")
@pytest.mark.operation("companies.list")
def test_companies_list_requests_query_params_and_returns_list(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies?page=2&per_page=10").mock(
        return_value=httpx.Response(
            200, json={"companies": [{"id": 1, "name": "Acme"}], "pages": {}}
        )
    )

    page = run(companies.list(page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Acme"}]
    assert page.has_next_page is False
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/companies?page=2&per_page=10"


@pytest.mark.case("RES-047")
@pytest.mark.operation("companies.find")
def test_companies_find_fetches_by_id_and_unwraps_company_envelope(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies/5").mock(
        return_value=httpx.Response(200, json={"company": {"id": 5, "name": "Acme"}})
    )

    result = run(companies.find(5))

    assert result == {"id": 5, "name": "Acme"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-048")
@pytest.mark.operation("companies.find")
def test_companies_find_rejects_null_and_blank_ids_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^id is required$"):
            run(companies.find(identifier))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-049")
@pytest.mark.operation("companies.find")
def test_companies_find_rejects_dot_ids_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(companies.find(identifier))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-050")
@pytest.mark.operation("companies.find_by")
def test_companies_find_by_raises_not_found_when_missing(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies?external_id=missing").mock(
        return_value=httpx.Response(
            404,
            json={"errors": [{"code": "not_found", "message": "Couldn't find Company"}]},
        )
    )

    with pytest.raises(NotFoundError) as exc_info:
        run(companies.find_by(external_id="missing"))

    assert str(exc_info.value) == "Couldn't find Company"
    assert len(route.calls) == 1


@pytest.mark.case("RES-051")
@pytest.mark.operation("companies.find_by")
def test_companies_find_by_external_id_unwraps_company_envelope(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies?external_id=ext-1").mock(
        return_value=httpx.Response(200, json={"company": {"id": 7, "external_id": "ext-1"}})
    )

    result = run(companies.find_by(external_id="ext-1"))

    assert result == {"id": 7, "external_id": "ext-1"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-052")
@pytest.mark.operation("companies.find_by")
def test_companies_find_by_percent_encodes_domain_query(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies?domain=acme%2Btest.com").mock(
        return_value=httpx.Response(200, json={"company": {"id": 7, "domain": "acme+test.com"}})
    )

    result = run(companies.find_by(domain="acme+test.com"))

    assert result == {"id": 7, "domain": "acme+test.com"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/companies?domain=acme%2Btest.com"


@pytest.mark.case("RES-053")
@pytest.mark.operation("companies.find_by")
def test_companies_find_by_requires_exactly_one_identifier(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^pass exactly one of external_id or domain$"):
        run(companies.find_by())
    with pytest.raises(ValueError, match="^pass exactly one of external_id or domain$"):
        run(companies.find_by(external_id="ext-1", domain="acme.com"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-054")
@pytest.mark.operation("companies.find_by")
def test_companies_find_by_rejects_present_blank_identifiers(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[dict[str, str], str]] = [
        ({"external_id": ""}, "^external_id must not be blank$"),
        ({"external_id": " ", "domain": "acme.com"}, "^external_id must not be blank$"),
        ({"domain": "  "}, "^domain must not be blank$"),
        ({"external_id": "ext-1", "domain": ""}, "^domain must not be blank$"),
    ]
    for kwargs, message in cases:
        with pytest.raises(ValueError, match=message):
            run(companies.find_by(**kwargs))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-055")
@pytest.mark.operation("companies.create")
def test_companies_create_posts_keyword_attributes_and_unwraps_company(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/companies").mock(
        return_value=httpx.Response(201, json={"company": {"id": 9, "name": "Acme"}})
    )

    result = run(companies.create(name="Acme"))

    assert result == {"id": 9, "name": "Acme"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Acme"}


@pytest.mark.case("RES-056")
@pytest.mark.operation("companies.create")
def test_companies_create_posts_positional_string_keyed_map(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/companies").mock(
        return_value=httpx.Response(201, json={"company": {"id": 9, "name": "Acme"}})
    )

    result = run(companies.create({"name": "Acme"}))

    assert result == {"id": 9, "name": "Acme"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Acme"}


@pytest.mark.case("RES-057")
@pytest.mark.operation("companies.create")
def test_companies_create_raises_on_http_200_errors_body(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/companies").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(companies.create(name="Acme"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-058")
@pytest.mark.operation("companies.update")
def test_companies_update_patches_attributes_and_unwraps_company(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/companies/5").mock(
        return_value=httpx.Response(200, json={"company": {"id": 5, "name": "Renamed"}})
    )

    result = run(companies.update(5, name="Renamed"))

    assert result == {"id": 5, "name": "Renamed"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Renamed"}


@pytest.mark.case("RES-059")
@pytest.mark.operation("companies.update")
def test_companies_update_rejects_invalid_ids_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^id is required$"):
            run(companies.update(identifier, name="A"))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(companies.update(".", name="A"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-060")
@pytest.mark.operation("companies.delete")
def test_companies_delete_unwraps_company_envelope(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/companies/5").mock(
        return_value=httpx.Response(200, json={"company": {"id": 5, "deleted": True}})
    )

    result = run(companies.delete(5))

    assert result == {"id": 5, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-061")
@pytest.mark.operation("companies.delete")
def test_companies_delete_rejects_invalid_ids_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^id is required$"):
            run(companies.delete(identifier))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(companies.delete("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-062")
@pytest.mark.operation("companies.contacts")
def test_companies_contacts_lists_contacts_with_query_params(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies/5/contacts?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"contacts": [{"id": 11, "email": "a@example.com"}], "pages": {}},
        )
    )

    page = run(companies.contacts(5, page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 11, "email": "a@example.com"}]
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/companies/5/contacts?page=2"


@pytest.mark.case("RES-063")
@pytest.mark.operation("companies.contacts")
def test_companies_contacts_rejects_invalid_company_ids_before_io(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^id is required$"):
            run(companies.contacts(identifier))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(companies.contacts("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("companies.create")
@pytest.mark.operation("companies.update")
def test_companies_attributes_merge_keywords_without_mutating_caller_input(
    companies: Companies | AsyncCompanies,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/companies").mock(
        return_value=httpx.Response(201, json={"company": {"id": 9}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/companies/9").mock(
        return_value=httpx.Response(200, json={"company": {"id": 9}})
    )
    attrs: dict[Any, Any] = {"name": "Acme", "custom_properties": {"tier": "gold"}, 7: "kept"}
    attrs_copy = {"name": "Acme", "custom_properties": {"tier": "gold"}, 7: "kept"}

    run(companies.create(attrs, name="Winner"))
    run(companies.update(9, attrs, name="Winner"))

    expected = {
        "name": "Winner",
        "custom_properties": {"tier": "gold"},
        "7": "kept",
    }
    assert json.loads(create_route.calls[0].request.content) == expected
    assert json.loads(update_route.calls[0].request.content) == expected
    assert attrs == attrs_copy
