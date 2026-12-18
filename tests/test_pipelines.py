from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import ApiError, AsyncList, List, UnprocessableEntityError
from gist_api.resources.pipelines import AsyncPipelines, Pipelines


@pytest.fixture
def pipelines(mode: str, make_client: Callable[..., Any]) -> Pipelines | AsyncPipelines:
    client = make_client(access_token="tok")
    cls = Pipelines if mode == "sync" else AsyncPipelines
    return cls(client._transport)


@pytest.mark.case("RES-247")
@pytest.mark.operation("pipelines.list")
def test_pipelines_list_returns_list(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/pipelines").mock(
        return_value=httpx.Response(
            200, json={"pipelines": [{"id": 1, "name": "Sales"}], "pages": {}}
        )
    )

    page = run(pipelines.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Sales"}]
    assert page.pages == {}
    assert len(route.calls) == 1


@pytest.mark.case("RES-248")
@pytest.mark.operation("pipelines.find")
def test_pipelines_find_fetches_by_id_and_unwraps_pipeline_envelope(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/pipelines/3").mock(
        return_value=httpx.Response(200, json={"pipeline": {"id": 3, "name": "Sales"}})
    )

    result = run(pipelines.find(3))

    assert result == {"id": 3, "name": "Sales"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-249")
@pytest.mark.operation("pipelines.find")
def test_pipelines_find_rejects_invalid_ids_before_io(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(pipelines.find(None))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(pipelines.find("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-250")
@pytest.mark.operation("pipelines.create")
def test_pipelines_create_posts_attributes_and_unwraps_pipeline(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/pipelines").mock(
        return_value=httpx.Response(201, json={"pipeline": {"id": 3, "name": "Sales"}})
    )

    result = run(pipelines.create(name="Sales"))

    assert result == {"id": 3, "name": "Sales"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Sales"}


@pytest.mark.case("RES-251")
@pytest.mark.operation("pipelines.update")
def test_pipelines_update_patches_attributes_and_unwraps_pipeline(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/pipelines/3").mock(
        return_value=httpx.Response(200, json={"pipeline": {"id": 3, "name": "Renamed"}})
    )

    result = run(pipelines.update(3, name="Renamed"))

    assert result == {"id": 3, "name": "Renamed"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Renamed"}


@pytest.mark.case("RES-252")
@pytest.mark.operation("pipelines.update")
def test_pipelines_update_rejects_invalid_ids_before_io(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(pipelines.update(None, name="Renamed"))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(pipelines.update(".", name="Renamed"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-253")
@pytest.mark.operation("pipelines.delete")
def test_pipelines_delete_unwraps_pipeline_envelope(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/pipelines/3").mock(
        return_value=httpx.Response(200, json={"pipeline": {"id": 3, "deleted": True}})
    )

    result = run(pipelines.delete(3))

    assert result == {"id": 3, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-254")
@pytest.mark.operation("pipelines.delete")
def test_pipelines_delete_rejects_invalid_ids_before_io(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(pipelines.delete(None))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(pipelines.delete("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-255")
@pytest.mark.operation("pipelines.delete")
def test_pipelines_delete_raises_plain_api_error_on_409_conflict(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/pipelines/3").mock(
        return_value=httpx.Response(
            409, json={"errors": [{"code": "conflict", "message": "Pipeline has deals"}]}
        )
    )

    with pytest.raises(ApiError) as exc_info:
        run(pipelines.delete(3))

    error = exc_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "conflict"
    assert str(error) == "Pipeline has deals"
    assert len(route.calls) == 1


@pytest.mark.case("RES-256")
@pytest.mark.operation("pipelines.create")
def test_pipelines_create_raises_on_http_200_errors_body(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/pipelines").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(pipelines.create(name="Sales"))

    assert len(route.calls) == 1


@pytest.mark.operation("pipelines.create")
@pytest.mark.operation("pipelines.update")
def test_pipelines_attributes_merge_keywords_without_mutating_caller_input(
    pipelines: Pipelines | AsyncPipelines,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/pipelines").mock(
        return_value=httpx.Response(201, json={"pipeline": {"id": 3}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/pipelines/3").mock(
        return_value=httpx.Response(200, json={"pipeline": {"id": 3}})
    )
    attrs: dict[Any, Any] = {
        "name": "Original",
        "stages": [{"name": "Qualified", "probability": 50}],
        "is_default": True,
    }
    attrs_copy = {
        "name": "Original",
        "stages": [{"name": "Qualified", "probability": 50}],
        "is_default": True,
    }

    run(pipelines.create(attrs, name="Sales"))
    run(pipelines.update(3, attrs, name="Renamed"))

    expected = {
        "name": "Sales",
        "stages": [{"name": "Qualified", "probability": 50}],
        "is_default": True,
    }
    assert json.loads(create_route.calls[0].request.content) == expected
    assert json.loads(update_route.calls[0].request.content) == {
        **expected,
        "name": "Renamed",
    }
    assert attrs == attrs_copy
