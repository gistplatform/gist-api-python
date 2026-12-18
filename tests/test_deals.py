from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, NotFoundError, UnprocessableEntityError
from gist_api.resources.deals import AsyncDeals, Deals


@pytest.fixture
def deals(mode: str, make_client: Callable[..., Any]) -> Deals | AsyncDeals:
    client = make_client(access_token="tok")
    cls = Deals if mode == "sync" else AsyncDeals
    return cls(client._transport)


@pytest.mark.case("RES-135")
@pytest.mark.operation("deals.list")
def test_deals_list_rejects_external_id_lookup_before_io(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^external_id looks up one record; use deals\\.find_by$"):
        run(deals.list(external_id="ext-1", status="open"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-136")
@pytest.mark.operation("deals.list")
def test_deals_list_requests_filter_params_and_returns_list(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/deals?pipeline_id=3&stage_id=7&status=open&contact_id=5"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"deals": [{"id": 1, "name": "Acme"}], "pages": {}})
    )

    page = run(deals.list(pipeline_id=3, stage_id=7, status="open", contact_id=5))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Acme"}]
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == (
        b"/deals?pipeline_id=3&stage_id=7&status=open&contact_id=5"
    )


@pytest.mark.case("RES-137")
@pytest.mark.operation("deals.find")
def test_deals_find_fetches_by_id_and_unwraps_deal_envelope(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/deals/11").mock(
        return_value=httpx.Response(200, json={"deal": {"id": 11, "name": "Acme"}})
    )

    result = run(deals.find(11))

    assert result == {"id": 11, "name": "Acme"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-138")
@pytest.mark.operation("deals.find")
def test_deals_find_rejects_invalid_ids_before_io(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(deals.find(None))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(deals.find("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-139")
@pytest.mark.operation("deals.find_by")
def test_deals_find_by_raises_not_found_when_missing(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/deals?external_id=missing").mock(
        return_value=httpx.Response(
            404,
            json={"errors": [{"code": "not_found", "message": "Couldn't find Deal"}]},
        )
    )

    with pytest.raises(NotFoundError) as exc_info:
        run(deals.find_by(external_id="missing"))

    assert str(exc_info.value) == "Couldn't find Deal"
    assert len(route.calls) == 1


@pytest.mark.case("RES-140")
@pytest.mark.operation("deals.find_by")
def test_deals_find_by_external_id_unwraps_deal_envelope(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/deals?external_id=ext-1").mock(
        return_value=httpx.Response(200, json={"deal": {"id": 11, "external_id": "ext-1"}})
    )

    result = run(deals.find_by(external_id="ext-1"))

    assert result == {"id": 11, "external_id": "ext-1"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-141")
@pytest.mark.operation("deals.find_by")
def test_deals_find_by_rejects_blank_external_id_before_io(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    for external_id in ("", " "):
        with pytest.raises(ValueError, match="^external_id must not be blank$"):
            run(deals.find_by(external_id=external_id))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-142")
@pytest.mark.operation("deals.create")
def test_deals_create_posts_attributes_and_unwraps_deal(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/deals").mock(
        return_value=httpx.Response(201, json={"deal": {"id": 11, "name": "Acme"}})
    )

    result = run(deals.create(name="Acme", pipeline_id=3))

    assert result == {"id": 11, "name": "Acme"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {
        "name": "Acme",
        "pipeline_id": 3,
    }


@pytest.mark.case("RES-143")
@pytest.mark.operation("deals.update")
def test_deals_update_patches_attributes_and_unwraps_deal(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/deals/11").mock(
        return_value=httpx.Response(200, json={"deal": {"id": 11, "status": "won"}})
    )

    result = run(deals.update(11, status="won"))

    assert result == {"id": 11, "status": "won"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"status": "won"}


@pytest.mark.case("RES-144")
@pytest.mark.operation("deals.update")
def test_deals_update_rejects_invalid_ids_before_io(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(deals.update(None, status="won"))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(deals.update(".", status="won"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-145")
@pytest.mark.operation("deals.delete")
def test_deals_delete_unwraps_deal_envelope(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/deals/11").mock(
        return_value=httpx.Response(200, json={"deal": {"id": 11, "deleted": True}})
    )

    result = run(deals.delete(11))

    assert result == {"id": 11, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-146")
@pytest.mark.operation("deals.delete")
def test_deals_delete_rejects_invalid_ids_before_io(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(deals.delete(None))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(deals.delete("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-147")
@pytest.mark.operation("deals.create")
def test_deals_create_raises_on_http_200_errors_body(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/deals").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(deals.create(name="Acme"))

    assert len(route.calls) == 1


@pytest.mark.operation("deals.create")
@pytest.mark.operation("deals.update")
def test_deals_attributes_merge_keywords_without_mutating_caller_input(
    deals: Deals | AsyncDeals,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/deals").mock(
        return_value=httpx.Response(201, json={"deal": {"id": 11}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/deals/11").mock(
        return_value=httpx.Response(200, json={"deal": {"id": 11}})
    )
    attrs: dict[Any, Any] = {
        "name": "Original",
        "pipeline_id": 3,
        "contact_ids": [1, 2],
        "custom_properties": {"tier": "gold"},
    }
    attrs_copy = {
        "name": "Original",
        "pipeline_id": 3,
        "contact_ids": [1, 2],
        "custom_properties": {"tier": "gold"},
    }

    run(deals.create(attrs, name="Acme"))
    run(deals.update(11, attrs, name="Renamed"))

    expected_create = {
        "name": "Acme",
        "pipeline_id": 3,
        "contact_ids": [1, 2],
        "custom_properties": {"tier": "gold"},
    }
    assert json.loads(create_route.calls[0].request.content) == expected_create
    assert json.loads(update_route.calls[0].request.content) == {
        **expected_create,
        "name": "Renamed",
    }
    assert attrs == attrs_copy
