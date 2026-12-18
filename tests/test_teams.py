from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List


@pytest.mark.case("RES-305")
@pytest.mark.operation("teams.list")
def test_teams_list_unwraps_teams_into_list_and_exposes_next_page_link(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1, "name": "Support"}],
                "pages": {"next": "https://api.getgist.com/teams?page=2"},
            },
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Support"}]
    assert page.has_next_page is True
    assert len(route.calls) == 1


@pytest.mark.case("RES-306")
@pytest.mark.operation("teams.find")
def test_teams_find_fetches_by_id_and_unwraps_team_envelope(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams/5").mock(
        return_value=httpx.Response(200, json={"team": {"id": 5, "name": "Support"}})
    )
    client = make_client(access_token="tok")

    result = run(client.teams.find(5))

    assert result == {"id": 5, "name": "Support"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-307")
@pytest.mark.operation("teams.find")
def test_teams_find_returns_whole_body_without_team_key(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams/5").mock(
        return_value=httpx.Response(200, json={"id": 5, "name": "Support"})
    )
    client = make_client(access_token="tok")

    result = run(client.teams.find(5))

    assert result == {"id": 5, "name": "Support"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-308")
@pytest.mark.operation("teams.find")
def test_teams_find_rejects_null_id_before_io(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok")

    with pytest.raises(ValueError, match="^id is required$"):
        run(client.teams.find(None))

    assert len(respx_mock.routes) == 0


@pytest.mark.case("RES-309")
@pytest.mark.operation("teams.find")
def test_teams_find_rejects_blank_ids_before_io(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok")

    for identifier in (" ", ""):
        with pytest.raises(ValueError, match="^id is required$"):
            run(client.teams.find(identifier))

    assert len(respx_mock.routes) == 0


@pytest.mark.case("RES-310")
@pytest.mark.operation("teams.find")
def test_teams_find_percent_encodes_id_in_path(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams/a%2Fb").mock(
        return_value=httpx.Response(200, json={"team": {"id": "a/b"}})
    )
    client = make_client(access_token="tok")

    result = run(client.teams.find("a/b"))

    assert result == {"id": "a/b"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/teams/a%2Fb"
