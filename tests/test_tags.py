from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List


@pytest.fixture
def tags(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").tags


def _body(route: respx.Route) -> Any:
    return json.loads(route.calls[0].request.content)


@pytest.mark.case("RES-280")
@pytest.mark.operation("tags.list")
def test_tags_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/tags?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"tags": [{"id": 1, "name": "VIP"}], "pages": {}},
        )
    )

    page = run(tags.list(page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "VIP"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-281")
@pytest.mark.operation("tags.create")
def test_tags_create_posts_name_and_unwraps_tag_envelope(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(201, json={"tag": {"id": 4, "name": "VIP"}})
    )

    result = run(tags.create(name="VIP"))

    assert result == {"id": 4, "name": "VIP"}
    assert _body(route) == {"name": "VIP"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-282")
@pytest.mark.operation("tags.create")
def test_tags_create_rejects_blank_name_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for name in (" ", None):
        with pytest.raises(ValueError, match="^name is required$"):
            run(tags.create(name=name))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-283")
@pytest.mark.operation("tags.update")
def test_tags_update_posts_id_and_name_and_unwraps_tag_envelope(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )

    result = run(tags.update(5, name="VIP"))

    assert result == {"id": 5, "name": "VIP"}
    body = _body(route)
    assert body == {"id": 5, "name": "VIP"}
    assert isinstance(body["id"], int)
    assert len(route.calls) == 1


@pytest.mark.case("RES-284")
@pytest.mark.operation("tags.update")
def test_tags_update_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(tags.update(None, name="VIP"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-285")
@pytest.mark.operation("tags.update")
def test_tags_update_rejects_blank_name_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^name is required$"):
        run(tags.update(5, name=" "))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-286")
@pytest.mark.operation("tags.tag_contacts")
def test_tags_tag_contacts_posts_name_contacts_and_optional_id(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )
    contacts = [{"email": "a@x.com"}]

    result = run(tags.tag_contacts(name="VIP", contacts=contacts, id=5))

    assert result == {"id": 5, "name": "VIP"}
    assert _body(route) == {"name": "VIP", "contacts": [{"email": "a@x.com"}], "id": 5}
    assert contacts == [{"email": "a@x.com"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-287")
@pytest.mark.operation("tags.tag_contacts")
def test_tags_tag_contacts_omits_id_when_null(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )

    result = run(tags.tag_contacts(name="VIP", contacts=[{"email": "a@x.com"}]))

    assert result == {"id": 5, "name": "VIP"}
    assert _body(route) == {"name": "VIP", "contacts": [{"email": "a@x.com"}]}
    assert len(route.calls) == 1


@pytest.mark.case("RES-288")
@pytest.mark.operation("tags.tag_contacts")
def test_tags_tag_contacts_rejects_empty_contacts_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^contacts must be a non-empty array$"):
        run(tags.tag_contacts(name="a", contacts=[]))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-289")
@pytest.mark.operation("tags.tag_contacts")
def test_tags_tag_contacts_rejects_non_map_contact_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(TypeError, match="^each contact must be a map$"):
        run(tags.tag_contacts(name="VIP", contacts=["a@x.com"]))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-290")
@pytest.mark.operation("tags.tag_contacts")
def test_tags_tag_contacts_rejects_blank_name_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^name is required$"):
        run(tags.tag_contacts(name=" ", contacts=[{"email": "a@x.com"}]))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-291")
@pytest.mark.operation("tags.untag_contacts")
def test_tags_untag_contacts_posts_stringified_contacts_with_untag_true(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )
    contacts = [{"email": "a@x.com"}]

    result = run(tags.untag_contacts(name="VIP", contacts=contacts, id=5))

    assert result == {"id": 5, "name": "VIP"}
    assert _body(route) == {
        "name": "VIP",
        "contacts": [{"email": "a@x.com", "untag": True}],
        "id": 5,
    }
    assert contacts == [{"email": "a@x.com"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-291")
@pytest.mark.operation("tags.untag_contacts")
def test_tags_untag_contacts_forces_untag_true_over_caller_value(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )
    contact = {"email": "a@x.com", "untag": False}

    result = run(tags.untag_contacts(name="VIP", contacts=[contact], id=5))

    assert result == {"id": 5, "name": "VIP"}
    assert _body(route) == {
        "name": "VIP",
        "contacts": [{"email": "a@x.com", "untag": True}],
        "id": 5,
    }
    assert contact == {"email": "a@x.com", "untag": False}


@pytest.mark.case("RES-292")
@pytest.mark.operation("tags.untag_contacts")
def test_tags_untag_contacts_adds_untag_true_to_every_contact(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/tags").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "name": "VIP"}})
    )
    contacts = [{"email": "a@x.com"}, {"email": "b@x.com"}]

    result = run(tags.untag_contacts(name="VIP", contacts=contacts))

    assert result == {"id": 5, "name": "VIP"}
    assert _body(route) == {
        "name": "VIP",
        "contacts": [
            {"email": "a@x.com", "untag": True},
            {"email": "b@x.com", "untag": True},
        ],
    }
    assert contacts == [{"email": "a@x.com"}, {"email": "b@x.com"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-293")
@pytest.mark.operation("tags.untag_contacts")
def test_tags_untag_contacts_rejects_non_array_contacts_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(TypeError, match="^contacts must be a non-empty array$"):
        run(tags.untag_contacts(name="a", contacts="x"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-294")
@pytest.mark.operation("tags.untag_contacts")
def test_tags_untag_contacts_rejects_non_map_contact_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(TypeError, match="^each contact must be a map$"):
        run(tags.untag_contacts(name="VIP", contacts=["a@x.com"]))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-295")
@pytest.mark.operation("tags.delete")
def test_tags_delete_deletes_by_id_and_unwraps_tag_envelope(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/tags/5").mock(
        return_value=httpx.Response(200, json={"tag": {"id": 5, "deleted": True}})
    )

    result = run(tags.delete(5))

    assert result == {"id": 5, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-296")
@pytest.mark.operation("tags.delete")
def test_tags_delete_rejects_blank_id_before_io(
    run: Callable[[Any], Any],
    tags: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(tags.delete(""))

    assert len(respx_mock.calls) == 0


def test_tag_types_rejected_before_request(tags, run, respx_mock):
    with pytest.raises(TypeError):
        run(tags.create(name=42))
    with pytest.raises(TypeError):
        run(tags.tag_contacts(name="VIP", contacts=[{"id": 1}], id=[]))
    assert not respx_mock.calls
