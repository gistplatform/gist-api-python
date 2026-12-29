"""Exercise response markers through both public clients."""

import json

import pytest

from gist_api import ApiError, UnprocessableEntityError

BASE = "https://api.getgist.com"
FAILURE = "Something went wrong. Please try again later."
GENERIC = "The API returned errors with HTTP 200"
case = pytest.mark.case


@pytest.fixture
def client(make_client):
    return make_client(access_token="tok", max_retries=2)


@case("CORE-020")
def test_resource_identity(client):
    for name in (
        "contacts",
        "conversations",
        "events",
        "tags",
        "subscription_types",
        "segments",
        "forms",
        "campaigns",
        "teams",
        "teammates",
    ):
        assert getattr(client, name) is getattr(client, name)


@case("CORE-023")
@case("CORE-039")
def test_failed_contact_create_preserves_response_without_retry(client, run, respx_mock):
    raw = json.dumps({"errors": [FAILURE]})
    route = respx_mock.post(BASE + "/contacts").respond(200, text=raw)
    with pytest.raises(UnprocessableEntityError) as caught:
        run(client.contacts.create(email="a@example.com"))
    error = caught.value
    assert (error.status, error.body, error.message, error.errors) == (200, raw, FAILURE, [])
    assert route.call_count == 1


@case("CORE-024")
def test_batch_requires_success_marker_when_errors_present(client, run, respx_mock):
    respx_mock.post(BASE + "/contacts/batch").respond(200, json={"errors": [FAILURE]})
    with pytest.raises(UnprocessableEntityError) as caught:
        run(client.contacts.batch_create(contacts=[{"email": "a@example.com"}]))
    assert caught.value.message == FAILURE


@case("CORE-025")
def test_numeric_error(client, run, respx_mock):
    respx_mock.post(BASE + "/conversations/7/tags").respond(200, json={"errors": [422]})
    with pytest.raises(UnprocessableEntityError, match=GENERIC):
        run(client.conversations.tag(7, tags="a,b", message_id=1))


@case("CORE-026")
def test_structured_errors(client, run, respx_mock):
    errors = [{"code": "invalid", "message": "Name is invalid"}]
    respx_mock.post(BASE + "/conversations").respond(200, json={"errors": errors})
    with pytest.raises(UnprocessableEntityError) as caught:
        run(client.conversations.create(body="hi"))
    assert caught.value.code == "invalid"
    assert caught.value.errors == errors
    assert caught.value.message == "Name is invalid"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(
            {"contact": {"id": 5}, "errors": ["ignored"]}, {"id": 5}, marks=case("CORE-027")
        ),
        pytest.param({"errors": []}, {"errors": []}, marks=case("CORE-028")),
        *(
            pytest.param({"errors": v}, {"errors": v}, marks=case("CORE-037"))
            for v in (0, True, " ")
        ),
        pytest.param([1], [1], marks=case("CORE-038")),
    ],
)
def test_successful_contact_response(client, run, respx_mock, body, expected):
    respx_mock.get(BASE + "/contacts/5").respond(200, json=body)
    assert run(client.contacts.find(5)) == expected


@case("CORE-029")
def test_batch_status_retains_import_errors(client, run, respx_mock):
    body = {"status": "completed", "errors": [{"email": "bad", "message": "Invalid email"}]}
    respx_mock.get(BASE + "/contacts/batch/b1").respond(200, json=body)
    assert run(client.contacts.batch_status("b1")) == body


@case("CORE-030")
def test_campaign_subscription_retains_errors(client, run, respx_mock):
    body = {"errors": ["x"]}
    respx_mock.post(BASE + "/campaigns").respond(200, json=body)
    assert run(client.campaigns.subscribe(3, email="a@example.com")) == body


@case("CORE-031")
def test_missing_list_marker(client, run, respx_mock):
    respx_mock.get(BASE + "/contacts").respond(200, json={"errors": [FAILURE]})
    with pytest.raises(UnprocessableEntityError):
        run(client.contacts.list())


@case("CORE-032")
def test_following_pages_check_markers(mode, client, run, respx_mock):
    link = BASE + "/contacts?page=2"
    second = respx_mock.get(link).respond(200, json={"errors": [FAILURE]})
    respx_mock.get(BASE + "/contacts").respond(
        200, json={"contacts": [{"id": 1}], "pages": {"next": link}}
    )
    page = run(client.contacts.list())
    with pytest.raises(UnprocessableEntityError):
        run(page.next_page())

    async def collect():
        return [record async for record in page.auto_paging_iter()]

    with pytest.raises(UnprocessableEntityError):
        if mode == "sync":
            list(page.auto_paging_iter())
        else:
            run(collect())
    assert second.call_count == 2


@pytest.mark.parametrize(
    ("errors", "message"),
    [
        pytest.param([FAILURE], FAILURE, marks=[case("CORE-033"), case("CORE-040")]),
        pytest.param("Invalid email", "Invalid email", marks=case("CORE-035")),
        pytest.param({"email": ["is invalid"]}, GENERIC, marks=case("CORE-036")),
    ],
)
def test_contact_errors_do_not_retry(client, run, respx_mock, errors, message):
    route = respx_mock.get(BASE + "/contacts/5").respond(200, json={"errors": errors})
    with pytest.raises(ApiError) as caught:
        run(client.contacts.find(5))
    assert isinstance(caught.value, UnprocessableEntityError)
    assert caught.value.message == message
    assert route.call_count == 1


@case("CORE-034")
def test_patch_and_delete_check_markers(client, run, respx_mock):
    respx_mock.patch(BASE + "/conversations/7").respond(200, json={"errors": [FAILURE]})
    respx_mock.delete(BASE + "/tags/3").respond(200, json={"errors": [FAILURE]})
    with pytest.raises(UnprocessableEntityError):
        run(client.conversations.update(7, state="closed"))
    with pytest.raises(UnprocessableEntityError):
        run(client.tags.delete(3))


@case("CORE-021")
def test_extended_resources_built_once(client, mode):
    for name in (
        "companies",
        "company_properties",
        "contact_notes",
        "company_notes",
        "pipelines",
        "stages",
        "deals",
        "articles",
        "collections",
        "help_center",
        "article_redirects",
        "ticket_types",
        "ticket_states",
        "tickets",
        "ideas",
        "idea_issues",
        "insights",
        "assets",
        "news_centers",
        "news_items",
        "ecommerce",
    ):
        reader = getattr(client, name)
        expected = (
            "Notes"
            if name.endswith("_notes")
            else "".join(part.title() for part in name.split("_"))
        )
        assert type(reader).__name__ == ("Async" if mode == "async" else "") + expected
        assert reader is getattr(client, name)
    assert client.contact_notes is not client.company_notes
