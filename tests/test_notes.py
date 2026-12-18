from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.notes import AsyncNotes, Notes


@pytest.fixture
def contact_notes(mode: str, make_client: Callable[..., Any]) -> Notes | AsyncNotes:
    client = make_client(access_token="tok")
    cls = Notes if mode == "sync" else AsyncNotes
    return cls(client._transport, "contacts")


@pytest.fixture
def company_notes(mode: str, make_client: Callable[..., Any]) -> Notes | AsyncNotes:
    client = make_client(access_token="tok")
    cls = Notes if mode == "sync" else AsyncNotes
    return cls(client._transport, "companies")


@pytest.mark.case("RES-233")
@pytest.mark.operation("contact_notes.list")
def test_contact_notes_list_requests_contact_notes_as_list(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/5/notes?page=2&per_page=10").mock(
        return_value=httpx.Response(200, json={"notes": [{"id": 1, "body": "Called"}], "pages": {}})
    )

    page = run(contact_notes.list(5, page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "body": "Called"}]
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/contacts/5/notes?page=2&per_page=10"


@pytest.mark.case("RES-234")
@pytest.mark.operation("contact_notes.list")
def test_contact_notes_list_rejects_invalid_contact_ids_before_io(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^contact_id is required$"):
        run(contact_notes.list(None))
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        run(contact_notes.list("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-235")
@pytest.mark.operation("contact_notes.find")
def test_contact_notes_find_unwraps_note_envelope(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/5/notes/9").mock(
        return_value=httpx.Response(200, json={"note": {"id": 9, "body": "Called"}})
    )

    result = run(contact_notes.find(5, 9))

    assert result == {"id": 9, "body": "Called"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-236")
@pytest.mark.operation("contact_notes.find")
def test_contact_notes_find_rejects_invalid_contact_or_note_ids(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 9), "^contact_id is required$"),
        ((".", 9), "^contact_id is invalid$"),
        ((5, None), "^id is required$"),
        ((5, "."), "^id is invalid$"),
    ]
    for (parent_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(contact_notes.find(parent_id, id))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-237")
@pytest.mark.operation("contact_notes.create")
def test_contact_notes_create_posts_attributes_and_unwraps_note(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/5/notes").mock(
        return_value=httpx.Response(201, json={"note": {"id": 9, "body": "Called"}})
    )

    result = run(contact_notes.create(5, body="Called"))

    assert result == {"id": 9, "body": "Called"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"body": "Called"}


@pytest.mark.case("RES-238")
@pytest.mark.operation("contact_notes.create")
def test_contact_notes_create_rejects_invalid_contact_ids_before_io(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^contact_id is required$"):
        run(contact_notes.create(None, body="Called"))
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        run(contact_notes.create(".", body="Called"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-239")
@pytest.mark.operation("contact_notes.update")
def test_contact_notes_update_patches_attributes_and_unwraps_note(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/contacts/5/notes/9").mock(
        return_value=httpx.Response(200, json={"note": {"id": 9, "body": "Updated"}})
    )

    result = run(contact_notes.update(5, 9, body="Updated"))

    assert result == {"id": 9, "body": "Updated"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"body": "Updated"}


@pytest.mark.case("RES-240")
@pytest.mark.operation("contact_notes.update")
def test_contact_notes_update_rejects_invalid_contact_or_note_ids(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 9), "^contact_id is required$"),
        ((".", 9), "^contact_id is invalid$"),
        ((5, None), "^id is required$"),
        ((5, "."), "^id is invalid$"),
    ]
    for (parent_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(contact_notes.update(parent_id, id, body="Updated"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-241")
@pytest.mark.operation("contact_notes.delete")
def test_contact_notes_delete_unwraps_note_envelope(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts/5/notes/9").mock(
        return_value=httpx.Response(200, json={"note": {"id": 9, "deleted": True}})
    )

    result = run(contact_notes.delete(5, 9))

    assert result == {"id": 9, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-242")
@pytest.mark.operation("contact_notes.delete")
def test_contact_notes_delete_rejects_invalid_contact_or_note_ids(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    cases: list[tuple[tuple[object, object], str]] = [
        ((None, 9), "^contact_id is required$"),
        ((".", 9), "^contact_id is invalid$"),
        ((5, None), "^id is required$"),
        ((5, "."), "^id is invalid$"),
    ]
    for (parent_id, id), message in cases:
        with pytest.raises(ValueError, match=message):
            run(contact_notes.delete(parent_id, id))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-243")
@pytest.mark.operation("company_notes.list")
def test_company_notes_list_requests_company_notes_as_list(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    mode: str,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies/7/notes?page=2").mock(
        return_value=httpx.Response(
            200, json={"notes": [{"id": 2, "body": "Renewal"}], "pages": {}}
        )
    )

    page = run(company_notes.list(7, page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 2, "body": "Renewal"}]
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/companies/7/notes?page=2"


@pytest.mark.case("RES-244")
@pytest.mark.operation("company_notes.create")
def test_company_notes_create_posts_attributes_and_unwraps_note(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/companies/7/notes").mock(
        return_value=httpx.Response(201, json={"note": {"id": 2, "body": "Renewal"}})
    )

    result = run(company_notes.create(7, body="Renewal"))

    assert result == {"id": 2, "body": "Renewal"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {"body": "Renewal"}


@pytest.mark.case("RES-245")
@pytest.mark.operation("company_notes.list")
def test_company_notes_list_names_company_id_in_validation_errors(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^company_id is required$"):
        run(company_notes.list(None))
    with pytest.raises(ValueError, match="^company_id is invalid$"):
        run(company_notes.list("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-246")
@pytest.mark.operation("contact_notes.create")
def test_contact_notes_create_raises_on_http_200_errors_body(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/5/notes").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(contact_notes.create(5, body="Called"))

    assert len(route.calls) == 1


@pytest.mark.operation("company_notes.find")
def test_company_notes_find_unwraps_note_envelope(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/companies/7/notes/2").mock(
        return_value=httpx.Response(200, json={"note": {"id": 2, "body": "Renewal"}})
    )

    result = run(company_notes.find(7, 2))

    assert result == {"id": 2, "body": "Renewal"}
    assert len(route.calls) == 1


@pytest.mark.operation("company_notes.update")
def test_company_notes_update_patches_attributes_and_unwraps_note(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/companies/7/notes/2").mock(
        return_value=httpx.Response(200, json={"note": {"id": 2, "body": "Updated"}})
    )
    attrs: dict[Any, Any] = {"body": "Old", "updated_by_id": 3}
    attrs_copy = {"body": "Old", "updated_by_id": 3}

    result = run(company_notes.update(7, 2, attrs, body="Updated"))

    assert result == {"id": 2, "body": "Updated"}
    assert len(route.calls) == 1
    assert json.loads(route.calls[0].request.content) == {
        "body": "Updated",
        "updated_by_id": 3,
    }
    assert attrs == attrs_copy


@pytest.mark.operation("company_notes.delete")
def test_company_notes_delete_unwraps_note_envelope(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/companies/7/notes/2").mock(
        return_value=httpx.Response(200, json={"note": {"id": 2, "deleted": True}})
    )

    result = run(company_notes.delete(7, 2))

    assert result == {"id": 2, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.operation("company_notes.find")
@pytest.mark.operation("company_notes.update")
@pytest.mark.operation("company_notes.delete")
def test_company_notes_extra_methods_validate_parent_and_note_ids(
    company_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^company_id is required$"):
        run(company_notes.find(None, 2))
    with pytest.raises(ValueError, match="^company_id is invalid$"):
        run(company_notes.update(".", 2, body="Updated"))
    with pytest.raises(ValueError, match="^id is required$"):
        run(company_notes.delete(7, None))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(company_notes.find(7, ".."))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("contact_notes.create")
@pytest.mark.operation("contact_notes.update")
def test_notes_attributes_merge_keywords_without_mutating_caller_input(
    contact_notes: Notes | AsyncNotes,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/contacts/5/notes").mock(
        return_value=httpx.Response(201, json={"note": {"id": 9}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/contacts/5/notes/9").mock(
        return_value=httpx.Response(200, json={"note": {"id": 9}})
    )
    attrs: dict[Any, Any] = {"body": "Original", "meta": {"pinned": True}, 3: "kept"}
    attrs_copy = {"body": "Original", "meta": {"pinned": True}, 3: "kept"}

    run(contact_notes.create(5, attrs, body="Called"))
    run(contact_notes.update(5, 9, attrs, body="Updated"))

    create_body = json.loads(create_route.calls[0].request.content)
    update_body = json.loads(update_route.calls[0].request.content)
    assert create_body == {"body": "Called", "meta": {"pinned": True}, "3": "kept"}
    assert update_body == {"body": "Updated", "meta": {"pinned": True}, "3": "kept"}
    assert attrs == attrs_copy
