from __future__ import annotations

from typing import Any

import pytest

from gist_api import Error
from gist_api.helpers import (
    append_query,
    encode_path_segment,
    encode_query,
    form_encode,
    merge_attributes,
    merge_forced,
    path,
    reject_lookup_params,
    require_exactly_one,
    require_id,
    require_not_blank,
    resolve_pagination_link,
    unwrap,
)


def test_require_id_validates_values_and_names(mode: str) -> None:
    assert require_id(5) == "5"
    assert require_id("abc", "contact_id") == "abc"

    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            require_id(value)
    with pytest.raises(ValueError, match="^company_id is required$"):
        require_id(None, "company_id")

    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            require_id(value)
    with pytest.raises(ValueError, match="^contact_id is invalid$"):
        require_id("..", "contact_id")

    for value in (1.5, True, [], {}):
        with pytest.raises(TypeError):
            require_id(value)


def test_path_encoding_matches_form_rules_with_dots_spaces_and_slashes(mode: str) -> None:
    assert encode_path_segment("a.b c/d+e@f~g*h") == "a%2Eb%20c%2Fd%2Be%40f%7Eg*h"
    assert encode_path_segment("é") == "%C3%A9"
    assert path("teams", "a.b/c d") == "/teams/a%2Eb%2Fc%20d"
    assert form_encode("a b+c@d~e*f") == "a+b%2Bc%40d%7Ee*f"


def test_query_encoding_matches_ruby_form_rules_and_omits_only_none(mode: str) -> None:
    query = {
        "page": 2,
        "enabled": False,
        "count": 0,
        "skip": None,
        "email": "a+b@example.com",
        "tags": ["x y", "z"],
        "tilde": "a~b",
    }

    encoded = encode_query(query)

    assert encoded == (
        "page=2&enabled=false&count=0&email=a%2Bb%40example.com&tags=x+y&tags=z&tilde=a%7Eb"
    )
    assert append_query("/contacts?status=active", query).startswith(
        "/contacts?status=active&page=2"
    )
    assert append_query("/contacts", {"skip": None}) == "/contacts"
    assert append_query("/contacts", {}) == "/contacts"


def test_attributes_keywords_win_from_translation_and_inputs_stay_unchanged(mode: str) -> None:
    sender = {"id": 1, "name": "Ada"}
    nested = {"from": "literal", "items": [1, 2]}
    attrs = {"from": sender, "name": "Original", 3: "three", "from_": "literal"}
    kwargs = {"name": "Winner", "from_": {"email": "ada@example.com"}}

    assert merge_attributes({}, {"from_": "literal"}) == {"from_": "literal"}
    merged = merge_attributes(attrs, kwargs, sender=True)

    assert merged == {
        "from": {"email": "ada@example.com"},
        "name": "Winner",
        "3": "three",
        "from_": "literal",
    }
    assert attrs == {
        "from": sender,
        "name": "Original",
        3: "three",
        "from_": "literal",
    }
    assert merge_attributes({"from": nested}, {}) == {"from": nested}
    values: dict[str, Any] = {"a": 1}
    assert merge_attributes(values, {"a": None}) == {"a": None}
    assert values == {"a": 1}

    forced = merge_forced({"id": 999, "name": "X"}, {"id": 7, "assignee_id": None})
    assert forced == {"id": 7, "name": "X", "assignee_id": None}
    with pytest.raises(TypeError):
        merge_attributes(["not-a-map"], {})


def test_lookup_and_list_validation_helpers(mode: str) -> None:
    assert require_exactly_one(
        ("email", "user_id"), {"email": "a@example.com", "user_id": None}
    ) == {"email": "a@example.com"}
    assert require_exactly_one(("user_id", "email"), {"email": None, "user_id": 42}) == {
        "user_id": 42
    }

    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        require_exactly_one(("email", "user_id"), {"email": None, "user_id": None})
    with pytest.raises(ValueError, match="^pass exactly one of email or user_id$"):
        require_exactly_one(("email", "user_id"), {"email": "a@example.com", "user_id": 42})
    with pytest.raises(ValueError, match="^email must not be blank$"):
        require_exactly_one(("email", "user_id"), {"email": " ", "user_id": None})
    with pytest.raises(ValueError, match="^user_id must not be blank$"):
        require_not_blank("user_id", "  ")

    with pytest.raises(
        ValueError,
        match="^external_id looks up one record; use companies.find_by$",
    ):
        reject_lookup_params({"external_id": "x"}, ("external_id", "domain"), "companies.find_by")
    with pytest.raises(
        ValueError,
        match="^external_id and domain looks up one record; use companies.find_by$",
    ):
        reject_lookup_params(
            {"external_id": "x", "domain": "y"},
            ("external_id", "domain"),
            "companies.find_by",
        )
    reject_lookup_params({"page": 2}, ("external_id", "domain"), "companies.find_by")


def test_unwrap_preserves_non_objects_and_missing_envelopes(mode: str) -> None:
    assert unwrap({"team": {"id": 1}}, "team") == {"id": 1}
    assert unwrap({"id": 1}, "team") == {"id": 1}
    assert unwrap({"team": None}, "team") is None
    assert unwrap([1], "team") == [1]
    assert unwrap(None, "team") is None


def test_pagination_link_resolution_and_errors(mode: str) -> None:
    assert (
        resolve_pagination_link("https://api.getgist.com", "https://evil.example/teams?page=2")
        == "/teams?page=2"
    )
    assert (
        resolve_pagination_link("https://x.test/api", "https://x.test/api/teams?page=2")
        == "/teams?page=2"
    )
    assert resolve_pagination_link("https://x.test/api", "/api") == "/"
    assert resolve_pagination_link("https://api.getgist.com", "@evil.com/x") == "/@evil.com/x"
    assert resolve_pagination_link("https://api.getgist.com", "x/../@evil.com") == "/x/../@evil.com"
    assert resolve_pagination_link("https://api.getgist.com", "//evil.com/x") == "/x"

    for link in (
        "mailto:x",
        "evil.com:80/x",
        "ftp://api.getgist.com/teams",
        "http://exa mple.com/teams",
        "http://evil.example:bad/x",
        "http:///teams",
    ):
        with pytest.raises(Error, match="Invalid pagination link"):
            resolve_pagination_link("https://api.getgist.com", link)
