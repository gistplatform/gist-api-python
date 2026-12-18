from __future__ import annotations

import json
import re
import runpy
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke.py"
API_URL_REGEX = r"^https://api\.getgist\.com/.*$"
FAKE_TOKEN = "fake-secret-token"
COUNT_RE = re.compile(r"^counts: passed=(\d+) failed=(\d+) skipped=(\d+)$", re.MULTILINE)


def _json(payload: Any, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=payload)


def _body(request: httpx.Request) -> dict[str, Any]:
    if not request.content:
        return {}
    try:
        value = json.loads(request.content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


Override = httpx.Response | Callable[[httpx.Request], httpx.Response]


class FakeGist:
    """Deterministic HTTP-level stand-in for the public Gist API."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.overrides: dict[tuple[str, str], Override] = {}
        self.token_info: dict[str, Any] = {
            "workspace_id": "4uowcpnl",
            "token_type": "Bearer",
            "expires_in": 0,
        }
        self.contact: dict[str, Any] = {"id": 101}
        self.company: dict[str, Any] = {"id": 501}
        self.delete_started = False
        self.post_delete_finds = 0
        self.never_find_deleted = False
        self.duplicate_next_page = False
        self.empty_news_centers = False
        self.contacts_has_next = True
        self.search_has_next = True
        self.empty_campaigns = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        method = request.method
        path = request.url.path

        auth = request.headers.get("authorization")
        if auth == "Bearer bad":
            return _json(
                {"errors": [{"code": "unauthorized", "message": "Invalid token"}]},
                status=401,
            )
        if auth != f"Bearer {FAKE_TOKEN}":
            raise AssertionError("unexpected authorization header")

        override = self.overrides.get((method, path))
        if override is not None:
            return override(request) if callable(override) else override

        if path.startswith("/ecommerce/stores"):
            return self._ecommerce(request)
        return self._route(request)

    def _route(self, request: httpx.Request) -> httpx.Response:
        method = request.method
        path = request.url.path
        params = request.url.params
        body = _body(request)

        if method == "GET" and path == "/token/info":
            return _json(self.token_info)

        if method == "GET" and path == "/teammates":
            email = params.get("email")
            if email:
                return _json({"teammate": {"id": 42, "email": email}})
            return _json({"teammates": [{"id": 42, "email": "support@example.com"}]})
        if method == "GET" and path == "/teammates/42":
            return _json({"teammate": {"id": 42, "email": "support@example.com"}})

        if method == "GET" and path == "/teams":
            return _json({"teams": [{"id": 7, "name": "Support"}]})
        if method == "GET" and path == "/teams/7":
            return _json({"team": {"id": 7, "name": "Support"}})

        if method == "GET" and path == "/segments":
            return _json({"segments": [{"id": 21}], "pages": {}})
        if method == "GET" and path == "/segments/21":
            return _json({"segment": {"id": 21}})

        if method == "GET" and path == "/forms":
            form_id = params.get("form_id")
            if form_id:
                return _json({"form": {"id": form_id}})
            return _json({"forms": [{"id": 22}], "page": {}})

        if method == "GET" and path == "/campaigns":
            if self.empty_campaigns:
                return _json({"campaigns": [], "page": {}})
            return _json({"campaigns": [{"id": 31, "name": "Existing campaign"}], "page": {}})
        if method == "GET" and path == "/campaigns/31":
            return _json({"campaign": {"id": 31, "name": "Existing campaign"}})
        if method == "POST" and path == "/campaigns":
            return _json({"campaign": {"id": body.get("id", 31)}})

        if method == "GET" and path == "/subscription_types":
            return _json({"subscription_types": [{"id": 23}]})
        if method == "GET" and path == "/subscription_types/23":
            return _json({"subscription_type": {"id": 23}})

        if method == "GET" and path == "/events":
            return _json({"events": [{"id": 41}], "pages": {}})
        if method == "POST" and path == "/events":
            return _json({"event": {"id": 42, "name": body.get("event_name")}}, 201)

        if method == "POST" and path == "/contacts":
            self.contact = {"id": 101, **body}
            return _json({"contact": self.contact}, 201)
        if method == "GET" and path == "/contacts":
            if "email" in params or "user_id" in params:
                return _json({"contact": self.contact})
            if params.get("page") == "2":
                next_id = 100 if self.duplicate_next_page else 102
                return _json({"contacts": [{"id": next_id}], "pages": {}})
            pages = (
                {"next": "https://api.getgist.com/contacts?page=2&per_page=2"}
                if self.contacts_has_next
                else {}
            )
            return _json({"contacts": [{"id": 100}], "pages": pages})
        if method == "GET" and path == "/contacts/101":
            if self.delete_started:
                self.post_delete_finds += 1
                if not self.never_find_deleted and self.post_delete_finds > 2:
                    return _json(
                        {"errors": [{"code": "not_found", "message": "Contact not found"}]},
                        status=404,
                    )
            return _json({"contact": self.contact})
        if method == "DELETE" and path == "/contacts/101":
            self.delete_started = True
            self.post_delete_finds = 0
            return _json({"contact": self.contact})

        if method == "POST" and path == "/contacts/101/companies":
            return _json({"company": {"id": 501}})
        if method == "GET" and path == "/contacts/101/companies":
            return _json({"companies": [{"id": 501}]})
        if method == "DELETE" and path == "/contacts/101/companies/501":
            return _json({"company": {"id": 501}})

        if method == "POST" and path == "/companies":
            self.company = {"id": 501, **body}
            return _json({"company": self.company}, 201)
        if method == "GET" and path == "/companies":
            if "external_id" in params or "domain" in params:
                return _json({"company": self.company})
            return _json({"companies": [self.company], "pages": {}})
        if method == "GET" and path == "/companies/501":
            return _json({"company": self.company})
        if method == "PATCH" and path == "/companies/501":
            self.company = {**self.company, **body}
            return _json({"company": self.company})
        if method == "GET" and path == "/companies/501/contacts":
            return _json({"contacts": [{"id": 101}], "pages": {}})

        if method == "GET" and path == "/company_properties":
            return _json({"company_properties": []})

        if path.startswith("/contacts/101/notes") or path.startswith("/companies/501/notes"):
            return self._notes(request)

        if method == "POST" and path == "/pipelines":
            return _json({"pipeline": {"id": 601, **body}}, 201)
        if method == "GET" and path == "/pipelines":
            return _json({"pipelines": [{"id": 601}], "total_count": 1})
        if method == "GET" and path == "/pipelines/601":
            return _json({"pipeline": {"id": 601}})
        if method == "PATCH" and path == "/pipelines/601":
            return _json({"pipeline": {"id": 601, **body}})
        if method == "DELETE" and path == "/pipelines/601":
            return _json({"pipeline": {"id": 601}})

        if method == "POST" and path == "/pipelines/601/stages":
            return _json({"stage": {"id": 602, **body}}, 201)
        if method == "GET" and path == "/pipelines/601/stages":
            return _json({"stages": [{"id": 602}], "total_count": 1})
        if method == "GET" and path == "/pipelines/601/stages/602":
            return _json({"stage": {"id": 602}})
        if method == "PATCH" and path == "/pipelines/601/stages/602":
            return _json({"stage": {"id": 602, **body}})
        if method == "DELETE" and path == "/pipelines/601/stages/602":
            return _json({"stage": {"id": 602}})

        if method == "POST" and path == "/deals":
            return _json({"deal": {"id": 603, **body}}, 201)
        if method == "GET" and path == "/deals":
            external_id = params.get("external_id")
            if external_id:
                return _json({"deal": {"id": 603, "external_id": external_id}})
            return _json({"deals": [{"id": 603}], "pages": {}})
        if method == "GET" and path == "/deals/603":
            return _json({"deal": {"id": 603}})
        if method == "PATCH" and path == "/deals/603":
            return _json({"deal": {"id": 603, **body}})
        if method == "DELETE" and path == "/deals/603":
            return _json({"deal": {"id": 603}})

        if method == "POST" and path == "/assets":
            return _json(
                {
                    "asset": {
                        "url": "https://cdn.example.com/asset.png",
                        "content_type": "image/png",
                        "size": 3,
                    }
                },
                status=201,
            )

        if method == "POST" and path == "/collections":
            return _json({"collection": {"id": 701, **body}}, 201)
        if method == "GET" and path == "/collections":
            return _json({"collections": [{"id": 701}], "page": {}})
        if method == "GET" and path == "/collections/701":
            return _json({"collection": {"id": 701}})
        if method == "DELETE" and path == "/collections/701":
            return _json({"message": "Category deleted successfully."})

        if method == "POST" and path == "/articles":
            return _json({"article": {"id": 801, **body}}, 201)
        if method == "GET" and path == "/articles/search":
            return _json({"articles": [{"id": 801}], "page": {}})
        if method == "GET" and path == "/articles/settings":
            return _json({"knowledgebase_setting": {"enabled": True}})
        if method == "GET" and path == "/articles":
            return _json({"articles": [{"id": 801}], "page": {}})
        if method == "GET" and path == "/articles/801":
            return _json({"article": {"id": 801}})
        if method == "PATCH" and path == "/articles/801":
            return _json({"article": {"id": 801, **body}})
        if method == "DELETE" and path == "/articles/801":
            return _json({"message": "Article deleted successfully."})

        if method == "GET" and path == "/news_centers":
            if self.empty_news_centers:
                return _json({"news_centers": []})
            return _json({"news_centers": [{"id": 901}]})
        if method == "GET" and path == "/news_centers/901":
            return _json({"news_center": {"id": 901}})
        if method == "POST" and path == "/news_centers/901/news_items":
            return _json({"news_item": {"id": 902, **body}}, 201)
        if method == "GET" and path == "/news_centers/901/news_items":
            return _json({"news_items": [{"id": 902}], "page": {}})
        if method == "GET" and path == "/news_centers/901/news_items/902":
            return _json({"news_item": {"id": 902}})
        if method == "PATCH" and path == "/news_centers/901/news_items/902":
            return _json({"news_item": {"id": 902, **body}})
        if method == "DELETE" and path == "/news_centers/901/news_items/902":
            return _json({"message": "News item deleted successfully."})

        if method == "POST" and path == "/conversations":
            return _json({"conversation": {"id": 201, **body}}, 201)
        if method == "POST" and path == "/conversations/search":
            if request.url.params.get("page") == "2":
                return _json({"conversations": [{"id": 203}], "pages": {}})
            pages = (
                {"next": ("https://api.getgist.com/conversations/search?page=2&per_page=1")}
                if self.search_has_next
                else {}
            )
            return _json({"conversations": [{"id": 202}], "pages": pages})
        if method == "GET" and path == "/conversations/201/messages":
            return _json(
                {
                    "messages": [{"id": 301}, {"id": 302}, {"id": 303}],
                    "pages": {},
                }
            )
        if method == "POST" and path == "/conversations/201/messages":
            return _json({"message": {"id": 301, **body}}, 201)
        if method == "PATCH" and path == "/conversations/201/assign":
            return _json({"conversation": {"id": 201, **body}})
        if method == "PATCH" and path == "/conversations/201":
            return _json({"conversation": {"id": 201, **body}})
        if method == "POST" and path == "/conversations/201/tags":
            return _json(
                {
                    "conversation": {
                        "id": 201,
                        "tags": [{"id": 401, "name": body.get("tags")}],
                    }
                }
            )
        if method == "DELETE" and path == "/conversations/201/tags":
            return _json({"conversation": {"id": 201, "tags": []}})

        if method == "POST" and path == "/tags":
            if "contacts" in body:
                return _json(
                    {
                        "tag": {
                            "id": 1001,
                            "name": body.get("name"),
                            "contacts": body["contacts"],
                        }
                    }
                )
            if "id" in body:
                return _json({"tag": {"id": body["id"], "name": body.get("name")}})
            return _json({"tag": {"id": 1001, "name": body.get("name")}}, 201)
        if method == "DELETE" and path == "/tags/1001":
            return _json({"tag": {"id": 1001}})

        raise AssertionError(f"unexpected request: {method} {path}")

    def _notes(self, request: httpx.Request) -> httpx.Response:
        method = request.method
        path = request.url.path
        body = _body(request)
        note_id = 1101 if path.startswith("/contacts/") else 1102
        if method == "GET" and path.count("/") == 3:
            return _json({"notes": [{"id": note_id}], "pages": {}})
        if method == "POST" and path.count("/") == 3:
            return _json({"note": {"id": note_id, **body}}, 201)
        if method in {"GET", "PATCH", "DELETE"} and path.count("/") == 4:
            return _json({"note": {"id": int(path.rsplit("/", 1)[1]), **body}})
        raise AssertionError(f"unexpected note request: {method} {path}")

    def _ecommerce(self, request: httpx.Request) -> httpx.Response:
        method = request.method
        path = request.url.path
        body = _body(request)
        parts = [part for part in path.split("/") if part]

        if method == "GET" and path == "/ecommerce/stores":
            return _json({"ecommerce_stores": []})
        if method == "POST" and path == "/ecommerce/stores":
            return _json({"ecommerce_store": {"store_id": "store-1", **body}}, 201)

        if len(parts) < 3 or parts[:3] != ["ecommerce", "stores", "store-1"]:
            raise AssertionError(f"unexpected ecommerce request: {method} {path}")
        rest = parts[3:]

        if method == "GET" and not rest:
            return _json({"ecommerce_store": {"store_id": "store-1"}})
        if method == "PATCH" and not rest:
            return _json({"ecommerce_store": {"store_id": "store-1", **body}})

        if rest == ["customers"] and method == "POST":
            return _json({"ecommerce_customer": {"id": "customer-1", **body}}, 201)
        if len(rest) == 2 and rest[0] == "customers":
            return _json({"ecommerce_customer": {"id": rest[1], **body}})

        if rest == ["categories"] and method == "POST":
            return _json({"ecommerce_category": {"id": "category-1", **body}}, 201)
        if len(rest) == 2 and rest[0] == "categories":
            return _json({"ecommerce_category": {"id": rest[1], **body}})

        if rest == ["products"] and method == "POST":
            return _json({"ecommerce_product": {"id": "product-1", **body}}, 201)
        if len(rest) == 2 and rest[0] == "products":
            return _json({"ecommerce_product": {"id": rest[1], **body}})
        if len(rest) == 3 and rest[0] == "products" and rest[2] == "variants":
            if method == "POST":
                return _json(
                    {"ecommerce_product_variant": {"id": "variant-1", **body}},
                    status=201,
                )
        if len(rest) == 4 and rest[0] == "products" and rest[2] == "variants":
            return _json({"ecommerce_product_variant": {"id": rest[3], **body}})

        if (
            len(rest) == 3
            and rest[0] == "customers"
            and rest[2] == "cart"
            and method in {"POST", "DELETE"}
        ):
            return _json({"ecommerce_cart": {"id": rest[1], **body}})

        if rest == ["orders"] and method == "POST":
            return _json({"ecommerce_order": {"id": "order-1", **body}}, 201)
        if len(rest) == 2 and rest[0] == "orders" and method == "PATCH":
            return _json({"ecommerce_order": {"id": rest[1], **body}})

        raise AssertionError(f"unexpected ecommerce request: {method} {path}")


def _install_api(respx_mock: respx.MockRouter, fake: FakeGist) -> respx.Route:
    return respx_mock.route(url__regex=API_URL_REGEX).mock(side_effect=fake)


def _install_unreachable(respx_mock: respx.MockRouter) -> respx.Route:
    def timeout(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("connect timed out")

    return respx_mock.get(url__regex=r"^https://127\.0\.0\.1:\d+/teammates$").mock(
        side_effect=timeout
    )


def _run_cli(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    token: str | None,
    extra_env: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    if token is None:
        monkeypatch.delenv("GIST_API_KEY", raising=False)
    else:
        monkeypatch.setenv("GIST_API_KEY", token)
    for key, value in (extra_env or {}).items():
        monkeypatch.setenv(key, value)
    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    code = exc_info.value.code
    assert isinstance(code, int)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    recorded: list[float] = []
    monkeypatch.setattr(time, "sleep", recorded.append)
    return recorded


def _counts(output: str) -> tuple[int, int, int]:
    match = COUNT_RE.search(output)
    assert match is not None
    return tuple(int(group) for group in match.groups())


def test_cli_requires_gist_api_key_without_network(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    code, out, err = _run_cli(
        monkeypatch,
        capsys,
        token=None,
        extra_env={
            "GIST_API_KEY_FILE": "/nonexistent/secret",
            "GIST_API_BASE_URL": "https://evil.example",
        },
    )

    assert code != 0
    assert out == ""
    assert "GIST_API_KEY" in err
    assert len(respx_mock.calls) == 0
    assert sleeps == []


@pytest.mark.parametrize(
    "token_info",
    [
        {"workspace_id": "wrong-workspace"},
        {},
        {"workspace_id": ""},
        {"workspace_id": 4},
        {"workspace_id": "4uowcpnl "},
        {"errors": ["Something went wrong"]},
    ],
)
def test_identity_mismatch_or_missing_aborts_before_any_write(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
    token_info: dict[str, Any],
) -> None:
    fake = FakeGist()
    fake.token_info = token_info
    _install_api(respx_mock, fake)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    assert len(fake.requests) == 1
    assert fake.requests[0].method == "GET"
    assert fake.requests[0].url.path == "/token/info"
    assert not any(request.method in {"POST", "PATCH", "DELETE"} for request in fake.requests)
    assert FAKE_TOKEN not in out + err
    assert "Something went wrong" not in out + err
    assert "Traceback" not in out + err
    assert sleeps == []


def test_full_smoke_lifecycle_reports_safe_counts_ids_and_skips(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    _install_api(respx_mock, fake)
    unreachable = _install_unreachable(respx_mock)

    code, out, err = _run_cli(
        monkeypatch,
        capsys,
        token=FAKE_TOKEN,
        extra_env={"GIST_API_BASE_URL": "https://evil.example"},
    )

    assert code == 0
    assert err == ""
    passed, failed, skipped = _counts(out)
    assert passed > 100
    assert failed == 0
    assert skipped == 1
    assert (
        "skip: collections.update: the API returns 500 until convertfox-external-api#97 is fixed"
        in out
    )
    assert not any(
        request.method == "PATCH" and request.url.path == "/collections/701"
        for request in fake.requests
    )

    assert fake.requests[0].method == "GET"
    assert fake.requests[0].url.path == "/token/info"
    assert (
        sum(
            request.method == "GET" and request.url.path == "/token/info"
            for request in fake.requests
        )
        == 2
    )

    required_ids = {
        "contact": "101",
        "conversation": "201",
        "message": "301",
        "conversation_tag": "401",
        "company": "501",
        "contact_note": "1101",
        "company_note": "1102",
        "pipeline": "601",
        "stage": "602",
        "deal": "603",
        "collection": "701",
        "article": "801",
        "news_item": "902",
        "ecommerce_store": "store-1",
        "tag": "1001",
    }
    for label, value in required_ids.items():
        assert f"id: {label}={value}" in out
    for label in (
        "ecommerce_customer",
        "ecommerce_category",
        "ecommerce_product",
        "ecommerce_variant",
        "ecommerce_order",
    ):
        assert re.search(rf"^id: {label}=t3test-[a-z0-9]+-", out, re.MULTILINE)

    body_text = b"\n".join(request.content for request in fake.requests).decode(
        "utf-8", errors="replace"
    )
    assert "mailinator" not in body_text.lower()
    assert "gist-api-smoke" not in body_text
    for email_address in re.findall(r"[\w.+-]+@[\w.-]+", body_text):
        assert email_address.endswith("@example.com")
    contact_posts = [
        request
        for request in fake.requests
        if request.method == "POST" and request.url.path == "/contacts"
    ]
    assert len(contact_posts) == 2
    first_contact = _body(contact_posts[0])
    match = re.fullmatch(r"t3test-([a-z0-9]+)-contact@example\.com", first_contact["email"])
    assert match is not None
    run_id = match.group(1)
    assert first_contact["name"] == f"t3test-{run_id}-contact"
    assert _body(contact_posts[1])["name"] == f"t3test-{run_id}-contact-updated"
    assert f"t3test-{run_id}-" in body_text

    search_requests = [
        request
        for request in fake.requests
        if request.method == "POST" and request.url.path == "/conversations/search"
    ]
    assert len(search_requests) == 2
    assert _body(search_requests[0]) == _body(search_requests[1])
    assert "page=2" in str(search_requests[1].url)

    assert fake.post_delete_finds == 3
    assert [pause for pause in sleeps if pause == 2] == [2, 2]
    assert len(unreachable.calls) == 3
    assert all(call.request.headers["authorization"] == "Bearer x" for call in unreachable.calls)
    bad_token_requests = [
        request for request in fake.requests if request.headers.get("authorization") == "Bearer bad"
    ]
    assert len(bad_token_requests) == 1
    assert bad_token_requests[0].url.path == "/teammates"
    assert all(
        request.url.host == "api.getgist.com"
        for request in fake.requests
        if request.headers.get("authorization") == f"Bearer {FAKE_TOKEN}"
    )

    combined = out + err
    assert FAKE_TOKEN not in combined
    assert "@example.com" not in combined
    assert "Invalid token" not in combined
    assert "Contact not found" not in combined
    assert "Traceback" not in combined


def test_absent_data_skips_match_ruby_without_failure(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    fake.contacts_has_next = False
    fake.search_has_next = False
    fake.empty_campaigns = True
    fake.empty_news_centers = True
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code == 0
    assert err == ""
    _, failed, skipped = _counts(out)
    assert failed == 0
    assert skipped == 7
    for line in (
        "skip: collections.update: the API returns 500 until convertfox-external-api#97 is fixed",
        "skip: contacts.list next_page: there is no next page",
        "skip: campaigns.find: the list is empty",
        "skip: news_items: there is no news center",
        "skip: conversations.search next_page: there is no next page",
        "skip: campaigns.subscribe: no campaign",
        "skip: campaigns.unsubscribe: no campaign",
    ):
        assert line in out
    assert not any(
        request.url.path.startswith("/news_centers/901/news_items") for request in fake.requests
    )


def test_failed_prerequisite_remains_failure_not_skip(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    fake.overrides[("POST", "/contacts")] = _json({"contact": {}}, status=201)
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    _, failed, _ = _counts(out)
    assert failed > 0
    assert "contact was not created" not in out
    assert "skip: contacts.find:" not in out
    assert FAKE_TOKEN not in out + err
    assert "Traceback" not in out + err


def test_teammates_server_error_has_no_111_exemption(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    fake.overrides[("GET", "/teammates/42")] = _json(
        {"errors": [{"code": "internal", "message": "secret backend body"}]},
        status=500,
    )
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    _, failed, _ = _counts(out)
    assert failed >= 1
    assert "failed: teammates.find" in out
    assert "skip: teammates.find:" not in out
    combined = out + err
    assert "secret backend body" not in combined
    assert "ServerError" not in combined
    assert "HTTP 500" not in combined
    assert FAKE_TOKEN not in combined
    assert "Traceback" not in combined


def test_async_contact_deletion_polls_and_fails_when_contact_never_disappears(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    fake.never_find_deleted = True
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    _, failed, _ = _counts(out)
    assert failed >= 1
    assert fake.post_delete_finds == 10
    assert [pause for pause in sleeps if pause == 2] == [2] * 10
    combined = out + err
    assert "Contact not found" not in combined
    assert FAKE_TOKEN not in combined
    assert "Traceback" not in combined


def test_pagination_and_update_assertions_are_enforced(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    fake.duplicate_next_page = True
    fake.overrides[("PATCH", "/companies/501")] = _json(
        {"company": {"id": 501, "name": "wrong company name"}}
    )
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    _, failed, _ = _counts(out)
    assert failed >= 2
    combined = out + err
    assert "wrong company name" not in combined
    assert FAKE_TOKEN not in combined
    assert "Traceback" not in combined


def test_contact_upsert_update_assertion_is_enforced(
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sleeps: list[float],
) -> None:
    fake = FakeGist()
    calls: list[dict[str, Any]] = []

    def create_contact(request: httpx.Request) -> httpx.Response:
        body = _body(request)
        calls.append(body)
        if len(calls) == 1:
            return _json({"contact": {"id": 101, **body}}, status=201)
        return _json({"contact": {"id": 101, "name": "wrong upsert name"}}, status=201)

    fake.overrides[("POST", "/contacts")] = create_contact
    _install_api(respx_mock, fake)
    _install_unreachable(respx_mock)

    code, out, err = _run_cli(monkeypatch, capsys, token=FAKE_TOKEN)

    assert code != 0
    _, failed, _ = _counts(out)
    assert failed >= 1
    assert len(calls) == 2
    assert calls[0]["name"].startswith("t3test-")
    assert calls[1]["name"].endswith("-contact-updated")
    assert "wrong upsert name" not in out + err
    assert FAKE_TOKEN not in out + err
    assert "Traceback" not in out + err
