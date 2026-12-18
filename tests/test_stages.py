from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.stages import AsyncStages, Stages


@pytest.fixture
def stages(mode: str, make_client: Callable[..., Any]) -> Stages | AsyncStages:
    client = make_client(access_token="tok")
    cls = Stages if mode == "sync" else AsyncStages
    return cls(client._transport)


@pytest.mark.case("RES-261")
@pytest.mark.operation("stages.list")
def test_stages_list_requests_pipeline_stages_as_list(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/pipelines/3/stages").mock(
        return_value=httpx.Response(
            200, json={"stages": [{"id": 1, "name": "Qualified"}], "pages": {}}
        )
    )

    page = run(stages.list(3))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Qualified"}]
    assert page.pages == {}
    assert len(route.calls) == 1


@pytest.mark.case("RES-262")
@pytest.mark.operation("stages.list")
def test_stages_list_rejects_invalid_pipeline_ids_before_io(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^pipeline_id is required$"):
        run(stages.list(None))
    with pytest.raises(ValueError, match="^pipeline_id is invalid$"):
        run(stages.list("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-263")
@pytest.mark.operation("stages.find")
def test_stages_find_fetches_stage_and_unwraps_stage_envelope(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/pipelines/3/stages/7").mock(
        return_value=httpx.Response(200, json={"stage": {"id": 7, "name": "Qualified"}})
    )

    result = run(stages.find(3, 7))

    assert result == {"id": 7, "name": "Qualified"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-264")
@pytest.mark.operation("stages.find")
def test_stages_find_rejects_invalid_pipeline_or_stage_ids(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 7), "^pipeline_id is required$"),
        ((".", 7), "^pipeline_id is invalid$"),
        ((3, None), "^id is required$"),
        ((3, "."), "^id is invalid$"),
    ]
    for (pipeline_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(stages.find(pipeline_id, id))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-265")
@pytest.mark.operation("stages.create")
def test_stages_create_posts_attributes_under_pipeline_and_unwraps_stage(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/pipelines/3/stages").mock(
        return_value=httpx.Response(201, json={"stage": {"id": 7, "name": "Qualified"}})
    )

    result = run(stages.create(3, name="Qualified"))

    assert result == {"id": 7, "name": "Qualified"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Qualified"}


@pytest.mark.case("RES-266")
@pytest.mark.operation("stages.create")
def test_stages_create_rejects_invalid_pipeline_ids_before_io(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^pipeline_id is required$"):
        run(stages.create(None, name="Qualified"))
    with pytest.raises(ValueError, match="^pipeline_id is invalid$"):
        run(stages.create(".", name="Qualified"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-267")
@pytest.mark.operation("stages.update")
def test_stages_update_patches_attributes_and_unwraps_stage(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/pipelines/3/stages/7").mock(
        return_value=httpx.Response(200, json={"stage": {"id": 7, "name": "Won"}})
    )

    result = run(stages.update(3, 7, name="Won"))

    assert result == {"id": 7, "name": "Won"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"name": "Won"}


@pytest.mark.case("RES-268")
@pytest.mark.operation("stages.update")
def test_stages_update_rejects_invalid_pipeline_or_stage_ids(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 7), "^pipeline_id is required$"),
        ((".", 7), "^pipeline_id is invalid$"),
        ((3, None), "^id is required$"),
        ((3, "."), "^id is invalid$"),
    ]
    for (pipeline_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(stages.update(pipeline_id, id, name="Won"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-269")
@pytest.mark.operation("stages.delete")
def test_stages_delete_unwraps_stage_envelope(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/pipelines/3/stages/7").mock(
        return_value=httpx.Response(200, json={"stage": {"id": 7, "deleted": True}})
    )

    result = run(stages.delete(3, 7))

    assert result == {"id": 7, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-270")
@pytest.mark.operation("stages.delete")
def test_stages_delete_rejects_invalid_pipeline_or_stage_ids(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 7), "^pipeline_id is required$"),
        ((".", 7), "^pipeline_id is invalid$"),
        ((3, None), "^id is required$"),
        ((3, "."), "^id is invalid$"),
    ]
    for (pipeline_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(stages.delete(pipeline_id, id))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-271")
@pytest.mark.operation("stages.create")
def test_stages_create_raises_on_http_200_errors_body(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/pipelines/3/stages").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(stages.create(3, name="Qualified"))

    assert len(route.calls) == 1


@pytest.mark.operation("stages.create")
@pytest.mark.operation("stages.update")
def test_stages_attributes_merge_keywords_without_mutating_caller_input(
    stages: Stages | AsyncStages,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/pipelines/3/stages").mock(
        return_value=httpx.Response(201, json={"stage": {"id": 7}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/pipelines/3/stages/7").mock(
        return_value=httpx.Response(200, json={"stage": {"id": 7}})
    )
    attrs: dict[Any, Any] = {"name": "Original", "position": 2, 5: "kept"}
    attrs_copy = {"name": "Original", "position": 2, 5: "kept"}

    run(stages.create(3, attrs, name="Qualified"))
    run(stages.update(3, 7, attrs, name="Won"))

    assert json.loads(create_route.calls[0].request.content) == {
        "name": "Qualified",
        "position": 2,
        "5": "kept",
    }
    assert json.loads(update_route.calls[0].request.content) == {
        "name": "Won",
        "position": 2,
        "5": "kept",
    }
    assert attrs == attrs_copy
