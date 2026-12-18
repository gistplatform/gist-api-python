from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, NotFoundError, UnprocessableEntityError


@pytest.fixture
def contacts(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").contacts


def _json_body(route: respx.Route) -> Any:
    return json.loads(route.calls[-1].request.content)


@pytest.mark.case("RES-068")
@pytest.mark.operation("contacts.list")
def test_contacts_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts?page=2&per_page=10").mock(
        return_value=httpx.Response(
            200,
            json={
                "contacts": [{"id": 1, "email": "a@example.com"}],
                "pages": {},
            },
        )
    )

    page = run(contacts.list(page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "email": "a@example.com"}]
    assert page.pages == {}
    assert len(route.calls) == 1


@pytest.mark.case("RES-069")
@pytest.mark.operation("contacts.find")
def test_contacts_find_fetches_by_id_and_unwraps_contact(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/5").mock(
        return_value=httpx.Response(200, json={"contact": {"id": 5, "email": "a@example.com"}})
    )

    result = run(contacts.find(5))

    assert result == {"id": 5, "email": "a@example.com"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-070")
@pytest.mark.operation("contacts.find")
def test_contacts_find_rejects_null_and_blank_ids_before_io(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, "", "  "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(contacts.find(identifier))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-071")
@pytest.mark.operation("contacts.find")
def test_contacts_find_raises_not_found_on_404(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/404").mock(
        return_value=httpx.Response(
            404,
            json={"errors": [{"code": "not_found", "message": "Contact not found"}]},
        )
    )

    with pytest.raises(NotFoundError, match="Contact not found"):
        run(contacts.find(404))

    assert len(route.calls) == 1


@pytest.mark.case("RES-072")
@pytest.mark.operation("contacts.find")
def test_contacts_find_percent_encodes_spaces_in_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/a%20b").mock(
        return_value=httpx.Response(200, json={"contact": {"id": "a b"}})
    )

    result = run(contacts.find("a b"))

    assert result == {"id": "a b"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/contacts/a%20b"


@pytest.mark.case("RES-073")
@pytest.mark.operation("contacts.find")
def test_contacts_find_percent_encodes_slashes_in_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/a%2Fb").mock(
        return_value=httpx.Response(200, json={"contact": {"id": "a/b"}})
    )

    result = run(contacts.find("a/b"))

    assert result == {"id": "a/b"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/contacts/a%2Fb"


@pytest.mark.case("RES-074")
@pytest.mark.operation("contacts.find_by")
def test_contacts_find_by_email_percent_encodes_query(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts?email=a%2Bb%40example.com").mock(
        return_value=httpx.Response(
            200,
            json={"contact": {"id": 7, "email": "a+b@example.com"}},
        )
    )

    result = run(contacts.find_by(email="a+b@example.com"))

    assert result == {"id": 7, "email": "a+b@example.com"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-075")
@pytest.mark.operation("contacts.find_by")
def test_contacts_find_by_user_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts?user_id=42").mock(
        return_value=httpx.Response(200, json={"contact": {"id": 7, "user_id": "42"}})
    )

    result = run(contacts.find_by(user_id=42))

    assert result == {"id": 7, "user_id": "42"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-076")
@pytest.mark.operation("contacts.find_by")
def test_contacts_find_by_requires_exactly_one_identifier(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        run(contacts.find_by())
    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        run(contacts.find_by(email="a@example.com", user_id=42))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-077")
@pytest.mark.operation("contacts.find_by")
def test_contacts_find_by_rejects_blank_identifiers(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^email must not be blank$"):
        run(contacts.find_by(email=""))
    with pytest.raises(ValueError, match="^email must not be blank$"):
        run(contacts.find_by(email="", user_id=7))
    with pytest.raises(ValueError, match="^user_id must not be blank$"):
        run(contacts.find_by(user_id="  "))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-078")
@pytest.mark.operation("contacts.create")
def test_contacts_create_posts_keyword_attributes_and_unwraps_contact(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(
            201,
            json={"contact": {"id": 9, "email": "x@example.com"}},
        )
    )

    result = run(contacts.create(email="x@example.com"))

    assert result == {"id": 9, "email": "x@example.com"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"email":"x@example.com"}'
    assert route.calls[0].request.headers["content-type"] == "application/json"


@pytest.mark.case("RES-079")
@pytest.mark.operation("contacts.create")
def test_contacts_create_posts_positional_string_keyed_map(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(
            201,
            json={"contact": {"id": 9, "email": "x@example.com"}},
        )
    )
    attrs = {"email": "x@example.com"}

    result = run(contacts.create(attrs))

    assert result == {"id": 9, "email": "x@example.com"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"email":"x@example.com"}'
    assert attrs == {"email": "x@example.com"}


@pytest.mark.case("RES-080")
@pytest.mark.operation("contacts.create")
def test_contacts_create_lets_keywords_override_positional_map(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(201, json={"contact": {"id": 9, "name": "B"}})
    )
    attrs = {"name": "A"}

    result = run(contacts.create(attrs, name="B"))

    assert result == {"id": 9, "name": "B"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"name":"B"}'
    assert attrs == {"name": "A"}


@pytest.mark.case("RES-078")
@pytest.mark.operation("contacts.create")
def test_contacts_create_preserves_non_sender_from_underscore_key(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(201, json={"contact": {"id": 9}})
    )

    run(contacts.create({"from": "literal"}, from_="keyword"))

    assert _json_body(route) == {"from": "literal", "from_": "keyword"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-081")
@pytest.mark.operation("contacts.delete")
def test_contacts_delete_deletes_by_id_and_unwraps_contact(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts/5").mock(
        return_value=httpx.Response(200, json={"contact": {"id": 5, "deleted": True}})
    )

    result = run(contacts.delete(5))

    assert result == {"id": 5, "deleted": True}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""


@pytest.mark.case("RES-082")
@pytest.mark.operation("contacts.delete")
def test_contacts_delete_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(contacts.delete(None))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-083")
@pytest.mark.operation("contacts.delete")
def test_contacts_delete_rejects_dot_ids_before_io(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in ("..", "."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(contacts.delete(identifier))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-084")
@pytest.mark.operation("contacts.delete_by")
def test_contacts_delete_by_email_sends_no_body(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts?email=a%2Bb%40example.com").mock(
        return_value=httpx.Response(
            200,
            json={"contact": {"id": 7, "email": "a+b@example.com"}},
        )
    )

    result = run(contacts.delete_by(email="a+b@example.com"))

    assert result == {"id": 7, "email": "a+b@example.com"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-085")
@pytest.mark.operation("contacts.delete_by")
def test_contacts_delete_by_user_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts?user_id=42").mock(
        return_value=httpx.Response(200, json={"contact": {"id": 7, "user_id": "42"}})
    )

    result = run(contacts.delete_by(user_id=42))

    assert result == {"id": 7, "user_id": "42"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-086")
@pytest.mark.operation("contacts.delete_by")
def test_contacts_delete_by_requires_exactly_one_identifier(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        run(contacts.delete_by())
    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        run(contacts.delete_by(email="a@example.com", user_id=42))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-087")
@pytest.mark.operation("contacts.delete_by")
def test_contacts_delete_by_rejects_blank_identifiers(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^email must not be blank$"):
        run(contacts.delete_by(email=""))
    with pytest.raises(ValueError, match="^email must not be blank$"):
        run(contacts.delete_by(user_id=7, email=" "))
    with pytest.raises(ValueError, match="^user_id must not be blank$"):
        run(contacts.delete_by(user_id=" "))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-088")
@pytest.mark.operation("contacts.batch_create")
def test_contacts_batch_create_posts_contacts_array_and_returns_whole_body(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/batch").mock(
        return_value=httpx.Response(
            200,
            json={"batch_id": "batch-1", "status": "queued"},
        )
    )
    items = [{"email": "a@example.com"}, {"email": "b@example.com"}]

    result = run(contacts.batch_create(contacts=items))

    assert result == {"batch_id": "batch-1", "status": "queued"}
    assert len(route.calls) == 1
    assert _json_body(route) == {
        "contacts": [{"email": "a@example.com"}, {"email": "b@example.com"}]
    }
    assert items == [{"email": "a@example.com"}, {"email": "b@example.com"}]


@pytest.mark.case("RES-089")
@pytest.mark.operation("contacts.batch_create")
def test_contacts_batch_create_rejects_non_array_contacts_before_io(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(TypeError, match="^contacts must be an array$"):
        run(contacts.batch_create(contacts="x"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-090")
@pytest.mark.operation("contacts.batch_status")
def test_contacts_batch_status_returns_whole_body(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/batch/batch-1").mock(
        return_value=httpx.Response(
            200,
            json={"batch_id": "batch-1", "status": "complete"},
        )
    )

    result = run(contacts.batch_status("batch-1"))

    assert result == {"batch_id": "batch-1", "status": "complete"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-091")
@pytest.mark.operation("contacts.batch_status")
def test_contacts_batch_status_rejects_missing_batch_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^batch_id is required$"):
        run(contacts.batch_status(None))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-092")
@pytest.mark.operation("contacts.companies")
def test_contacts_companies_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts/5/companies").mock(
        return_value=httpx.Response(
            200,
            json={"companies": [{"id": 21, "name": "Acme"}], "pages": {}},
        )
    )

    page = run(contacts.companies(5))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 21, "name": "Acme"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-093")
@pytest.mark.operation("contacts.companies")
def test_contacts_companies_rejects_invalid_contact_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^contact_id is required$"):
            run(contacts.companies(identifier))
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        run(contacts.companies("."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-094")
@pytest.mark.operation("contacts.add_company")
def test_contacts_add_company_posts_company_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/5/companies").mock(
        return_value=httpx.Response(201, json={"company": {"id": 21, "name": "Acme"}})
    )

    result = run(contacts.add_company(5, id=21))

    assert result == {"id": 21, "name": "Acme"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"id":21}'


@pytest.mark.case("RES-095")
@pytest.mark.operation("contacts.add_company")
def test_contacts_add_company_posts_external_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/5/companies").mock(
        return_value=httpx.Response(201, json={"company": {"id": 21, "external_id": "ext-1"}})
    )

    result = run(contacts.add_company(5, external_id="ext-1"))

    assert result == {"id": 21, "external_id": "ext-1"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"external_id":"ext-1"}'


@pytest.mark.case("RES-096")
@pytest.mark.operation("contacts.add_company")
def test_contacts_add_company_rejects_invalid_contact_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^contact_id is required$"):
            run(contacts.add_company(identifier, id=21))
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        run(contacts.add_company(".", id=21))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-097")
@pytest.mark.operation("contacts.add_company")
def test_contacts_add_company_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts/5/companies").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(contacts.add_company(5, id=21))

    assert len(route.calls) == 1


@pytest.mark.case("RES-098")
@pytest.mark.operation("contacts.remove_company")
def test_contacts_remove_company_deletes_link_and_unwraps_company(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts/5/companies/21").mock(
        return_value=httpx.Response(200, json={"company": {"id": 21, "deleted": True}})
    )

    result = run(contacts.remove_company(5, 21))

    assert result == {"id": 21, "deleted": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-099")
@pytest.mark.operation("contacts.remove_company")
def test_contacts_remove_company_rejects_invalid_contact_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^contact_id is required$"):
            run(contacts.remove_company(identifier, 21))
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        run(contacts.remove_company(".", 21))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-100")
@pytest.mark.operation("contacts.remove_company")
def test_contacts_remove_company_rejects_invalid_company_id(
    run: Callable[[Any], Any],
    contacts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, ""):
        with pytest.raises(ValueError, match="^company_id is required$"):
            run(contacts.remove_company(5, identifier))
    with pytest.raises(ValueError, match="^company_id is invalid$"):
        run(contacts.remove_company(5, "."))

    assert len(respx_mock.calls) == 0


def test_lookup_types_and_positional_ids(contacts, run, respx_mock):
    with pytest.raises(TypeError):
        run(contacts.delete_by(email=["a@example.com"]))
    with pytest.raises(TypeError):
        run(contacts.find_by(user_id=True))
    with pytest.raises(TypeError):
        run(contacts.find(id=1))
    assert not respx_mock.calls
