#!/usr/bin/env python3
from __future__ import annotations

import base64
import io
import os
import secrets
import socket
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from gist_api import (
    AuthenticationError,
    Client,
    List,
    NotFoundError,
)
from gist_api import ConnectionError as GistConnectionError

BASE_URL = "https://api.getgist.com"
WORKSPACE_ID = "4uowcpnl"
COLLECTIONS_UPDATE_SKIP = "the API returns 500 until convertfox-external-api#97 is fixed"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class _Skip(Exception):
    pass


class _StepFailure(Exception):
    pass


def _new_run_id() -> str:
    return f"{time.time_ns():x}{secrets.token_hex(4)}"


def _safe_id(value: str) -> str:
    return "".join(
        character if character.isprintable() and not character.isspace() else "?"
        for character in value
    )[:200]


def _safe_text(value: str) -> str:
    return "".join(character if character.isprintable() else "?" for character in value)[:300]


class Smoke:
    def __init__(
        self,
        client: Client,
        *,
        run_id: str | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        self.client = client
        self.run_id = run_id or _new_run_id()
        self._sleep = time.sleep if sleep is None else sleep
        self.failures = 0
        self.passed = 0
        self.skips: list[tuple[str, str]] = []
        self.failed_steps: list[str] = []
        self.skipped_steps: set[str] = set()
        self.ids: dict[str, str] = {}
        self.email = f"{self._name('contact')}@example.com"
        self.teammate_id: str | int | None = None
        self.teammate_email: str | None = None
        self._teammates_list_ok = False
        self._teammates_empty = False
        self.contact_id: str | int | None = None
        self.conversation_id: str | int | None = None
        self.message_id: str | int | None = None
        self.smoke_tag_id: str | int | None = None
        self.conversation_tag_id: str | int | None = None
        self.company_id: str | int | None = None
        self.pipeline_id: str | int | None = None
        self._campaign_for_unsubscribe_ok = False
        self._campaign_for_unsubscribe_empty = False

    def _name(self, case: str) -> str:
        return f"t3test-{self.run_id}-{case}"

    def _track(self, label: str, value: object) -> None:
        if value is None or isinstance(value, bool):
            return
        if isinstance(value, (str, int)):
            text = str(value)
            if text != "":
                self.ids[label] = text

    @staticmethod
    def _response_id(response: Any) -> str | int | None:
        if not isinstance(response, dict):
            return None
        value = response.get("id")
        return value if isinstance(value, (str, int)) and not isinstance(value, bool) else None

    def _record_failure(self, name: str) -> None:
        self.failures += 1
        self.failed_steps.append(name)

    def _record_skip(self, name: str, reason: str) -> None:
        self.skips.append((name, reason))
        self.skipped_steps.add(name)

    def step(self, name: str, action: Callable[[], Any]) -> Any:
        try:
            result = action()
        except _Skip as exc:
            self._record_skip(name, str(exc))
            return None
        except Exception:
            self._record_failure(name)
            return None
        self.passed += 1
        return result

    def expect_error(
        self,
        name: str,
        error_type: type[BaseException],
        action: Callable[[], Any],
    ) -> Any:
        def check() -> None:
            try:
                action()
            except error_type:
                return
            raise _StepFailure("expected error was not raised")

        return self.step(name, check)

    def _need(
        self,
        value: Any,
        reason: str,
        *,
        absent: bool = False,
        producer: str | None = None,
    ) -> Any:
        missing = value is None or (isinstance(value, str) and value.strip() == "")
        if not missing:
            return value
        if absent or (producer is not None and producer in self.skipped_steps):
            raise _Skip(reason)
        raise _StepFailure(reason)

    def _teammate_id_required(self) -> str | int:
        if self.teammate_id is not None:
            return self.teammate_id
        if self._teammates_empty:
            raise _Skip("no teammate is available")
        raise _StepFailure("no teammate is available")

    def _message_id_required(self) -> str | int:
        return self._need(self.message_id, "no message is available")

    def _conversation_id_required(self) -> str | int:
        return self._need(self.conversation_id, "conversation was not created")

    def run(self) -> None:
        self.check_teams()
        self.check_resources()
        self.check_contacts()
        self.check_pagination()
        self.check_event()
        self.check_conversations()
        self.check_more()
        self.check_tags()
        self.check_contact_delete()
        self.check_errors()

    def check_teams(self) -> None:
        teammates = self.step("teammates.list", lambda: self.client.teammates.list().to_list())
        self._teammates_list_ok = teammates is not None
        self._teammates_empty = teammates == []
        teams = self.step("teams.list", lambda: self.client.teams.list().to_list())
        self.teammate_id = self.find_first("teammates", teammates, self.client.teammates)
        if teammates and isinstance(teammates[0], dict):
            email = teammates[0].get("email")
            if isinstance(email, str):
                self.teammate_email = email
        self.find_first("teams", teams, self.client.teams)

    def find_first(self, name: str, records: Any, resource: Any) -> str | int | None:
        if records is None:
            self._record_failure(f"{name}.find")
            return None
        if len(records) == 0:
            self._record_skip(f"{name}.find", "the list is empty")
            return None
        first = records[0]
        if not isinstance(first, dict) or "id" not in first:
            self._record_failure(f"{name}.find")
            return None
        identifier = first["id"]
        self.step(f"{name}.find", lambda: resource.find(identifier))
        return (
            identifier
            if isinstance(identifier, (str, int)) and not isinstance(identifier, bool)
            else None
        )

    def list_and_find(self, name: str, resource: Any) -> None:
        records = self.step(f"{name}.list", lambda: resource.list().to_list())
        self.find_first(name, records, resource)

    def check_resources(self) -> None:
        self.list_and_find("segments", self.client.segments)
        self.list_and_find("forms", self.client.forms)
        self.list_and_find("campaigns", self.client.campaigns)
        self.list_and_find("subscription_types", self.client.subscription_types)
        self.step(
            "events.list",
            lambda: self.client.events.list(event_type="all").to_list(),
        )

    def check_contacts(self) -> None:
        contact = self.step(
            "contacts.create",
            lambda: self.client.contacts.create(email=self.email, name=self._name("contact")),
        )
        self.contact_id = self._response_id(contact)
        self._track("contact", self.contact_id)

        def find() -> None:
            identifier = self._need(self.contact_id, "contact was not created")
            found = self.client.contacts.find(identifier)
            if not isinstance(found, dict) or found.get("id") != identifier:
                raise _StepFailure("find returned a different id")

        self.step("contacts.find", find)

        def find_by() -> None:
            identifier = self._need(self.contact_id, "contact was not created")
            found = self.client.contacts.find_by(email=self.email)
            if not isinstance(found, dict) or found.get("id") != identifier:
                raise _StepFailure("find_by returned a different id")

        self.step("contacts.find_by", find_by)

        def upsert() -> None:
            identifier = self._need(self.contact_id, "contact was not created")
            updated_name = self._name("contact-updated")
            updated = self.client.contacts.create(email=self.email, name=updated_name)
            if not isinstance(updated, dict) or updated.get("id") != identifier:
                raise _StepFailure("upsert returned a different id")
            if updated.get("name") != updated_name:
                raise _StepFailure("upsert did not return the new name")

        self.step("contacts.create upsert", upsert)

    def check_pagination(self) -> None:
        page = self.step("contacts.list", lambda: self.client.contacts.list(per_page=2))
        if page is None:
            self._record_failure("contacts.list next_page")
            return
        if not page.has_next_page:
            self._record_skip("contacts.list next_page", "there is no next page")
            return

        def next_page() -> None:
            following = page.next_page()
            if not isinstance(following, List):
                raise _StepFailure("next_page did not return a GistAPI::List")
            if len(following) == 0 or following[0] is None:
                raise _StepFailure("next page is empty")
            if following[0]["id"] == page[0]["id"]:
                raise _StepFailure("next page starts with the same contact id")

        self.step("contacts.list next_page", next_page)

    def check_event(self) -> None:
        def track() -> None:
            self._need(self.contact_id, "contact was not created")
            self.client.events.track(event_name=self._name("event"), email=self.email)

        self.step("events.track", track)

    def check_conversations(self) -> None:
        def create() -> dict[str, Any]:
            self._need(self.contact_id, "contact was not created")
            return self.client.conversations.create(from_={"email": self.email}, body="Smoke test")

        conversation = self.step("conversations.create", create)
        self.conversation_id = self._response_id(conversation)
        self._track("conversation", self.conversation_id)
        self.check_conversation_actions()
        self.check_conversation_messages()

    def check_conversation_actions(self) -> None:
        def reply() -> None:
            identifier = self._conversation_id_required()
            teammate = self._teammate_id_required()
            self.client.conversations.reply(
                identifier,
                message_type="reply",
                from_={"type": "teammate", "teammate_id": teammate},
                body="Smoke reply",
            )

        self.step("conversations.reply", reply)

        def note() -> None:
            note_from = {
                "type": "teammate",
                "teammate_id": self._teammate_id_required(),
            }
            self.client.conversations.reply(
                self._conversation_id_required(),
                message_type="note",
                from_=note_from,
                body="Smoke note",
            )

        self.step("conversations.note", note)

        def assign() -> None:
            identifier = self._conversation_id_required()
            teammate = self._teammate_id_required()
            self.client.conversations.assign(
                identifier,
                teammate_id=teammate,
                assignee_id=teammate,
                assignee_type="teammate",
            )

        self.step("conversations.assign", assign)

        def unassign() -> None:
            self.client.conversations.unassign(
                self._conversation_id_required(),
                teammate_id=self._teammate_id_required(),
            )

        self.step("conversations.unassign", unassign)

        def update_close() -> None:
            self.client.conversations.update(
                self._conversation_id_required(),
                state="closed",
                teammate_id=self._teammate_id_required(),
            )

        self.step("conversations.update close", update_close)

    def check_conversation_messages(self) -> None:
        def messages() -> None:
            identifier = self._conversation_id_required()
            records = self.client.conversations.messages(identifier, with_notes=True).to_list()
            if len(records) < 3:
                raise _StepFailure("expected at least 3 messages")
            first = records[0]
            if not isinstance(first, dict) or "id" not in first:
                raise _StepFailure("message has no id")
            self.message_id = first["id"]
            self._track("message", self.message_id)

        self.step("conversations.messages", messages)

        def tag() -> None:
            identifier = self._conversation_id_required()
            message_id = self._message_id_required()
            tag_name = self._name("conversation-tag")
            conversation = self.client.conversations.tag(
                identifier,
                message_id=message_id,
                tags=tag_name,
            )
            tags = conversation.get("tags") if isinstance(conversation, dict) else None
            found = None
            if isinstance(tags, list):
                for record in tags:
                    if isinstance(record, dict) and record.get("name") == tag_name:
                        found = record
                        break
            if found is None:
                raise _StepFailure("tag is missing from the conversation")
            self.conversation_tag_id = found.get("id")
            self._track("conversation_tag", self.conversation_tag_id)

        self.step("conversations.tag", tag)

        def untag() -> None:
            identifier = self._conversation_id_required()
            message_id = self._message_id_required()
            tag_id = self._need(self.conversation_tag_id, "the conversation was not tagged")
            self.client.conversations.untag(identifier, message_id=message_id, tag_id=tag_id)

        self.step("conversations.untag", untag)

    def check_more(self) -> None:
        self.check_workspace()
        self.check_companies()
        self.check_notes()
        self.check_deals()
        self.check_assets()
        self.check_help_center()
        self.check_news()
        self.check_ecommerce()
        self.check_search()
        self.check_lookups()

    def check_workspace(self) -> None:
        def token_info() -> None:
            info = self.client.token_info()
            if (
                not isinstance(info, dict)
                or info.get("workspace_id") is None
                or str(info.get("workspace_id")) == ""
            ):
                raise _StepFailure("token_info has no workspace_id")

        self.step("token_info", token_info)
        self.step(
            "company_properties.list",
            lambda: self.client.company_properties.list().to_list(),
        )

    def check_companies(self) -> None:
        external_id = self._name("company-external")
        domain = f"{self._name('company')}.example.com"
        company = self.step(
            "companies.create",
            lambda: self.client.companies.create(
                external_id=external_id,
                name=self._name("company"),
                domain=domain,
            ),
        )
        self.company_id = self._response_id(company)
        self._track("company", self.company_id)

        def find() -> None:
            self.client.companies.find(self._need(self.company_id, "company was not created"))

        self.step("companies.find", find)

        def find_by() -> None:
            identifier = self._need(self.company_id, "company was not created")
            found = self.client.companies.find_by(external_id=external_id)
            if not isinstance(found, dict) or found.get("id") != identifier:
                raise _StepFailure("find_by returned a different id")

        self.step("companies.find_by", find_by)

        def update() -> None:
            identifier = self._need(self.company_id, "company was not created")
            updated_name = self._name("company-updated")
            updated = self.client.companies.update(identifier, name=updated_name)
            if not isinstance(updated, dict) or updated.get("name") != updated_name:
                raise _StepFailure("update did not return the new name")

        self.step("companies.update", update)
        self.step(
            "companies.list",
            lambda: self.client.companies.list(per_page=5).to_list(),
        )
        self.check_contact_companies()

    def check_contact_companies(self) -> None:
        def add_company() -> None:
            contact_id = self._need(self.contact_id, "contact was not created")
            company_id = self._need(self.company_id, "company was not created")
            self.client.contacts.add_company(contact_id, id=company_id)

        self.step("contacts.add_company", add_company)

        def contacts_companies() -> None:
            contact_id = self._need(self.contact_id, "contact was not created")
            company_id = self._need(self.company_id, "company was not created")
            ids = [
                company["id"] for company in self.client.contacts.companies(contact_id).to_list()
            ]
            if company_id not in ids:
                raise _StepFailure("contact companies do not include the company")

        self.step("contacts.companies", contacts_companies)

        def company_contacts() -> None:
            company_id = self._need(self.company_id, "company was not created")
            contact_id = self._need(self.contact_id, "contact was not created")
            ids = [
                contact["id"] for contact in self.client.companies.contacts(company_id).to_list()
            ]
            if contact_id not in ids:
                raise _StepFailure("company contacts do not include the contact")

        self.step("companies.contacts", company_contacts)

        def remove_company() -> None:
            contact_id = self._need(self.contact_id, "contact was not created")
            company_id = self._need(self.company_id, "company was not created")
            self.client.contacts.remove_company(contact_id, company_id)

        self.step("contacts.remove_company", remove_company)

    def check_notes(self) -> None:
        self.check_notes_on(
            "contact_notes",
            self.client.contact_notes,
            lambda: self._need(self.contact_id, "contact was not created"),
            "contact_note",
        )
        self.check_notes_on(
            "company_notes",
            self.client.company_notes,
            lambda: self._need(self.company_id, "company was not created"),
            "company_note",
        )

    def check_notes_on(
        self,
        name: str,
        notes: Any,
        parent_id: Callable[[], Any],
        label: str,
    ) -> None:
        producer = f"{name}.create"

        def create() -> dict[str, Any]:
            return notes.create(
                parent_id(),
                content="Smoke note",
                author_id=self._teammate_id_required(),
            )

        note = self.step(producer, create)
        note_id = self._response_id(note)
        self._track(label, note_id)

        def note_id_required() -> Any:
            return self._need(note_id, "note was not created", producer=producer)

        def find() -> None:
            notes.find(parent_id(), note_id_required())

        self.step(f"{name}.find", find)

        def update() -> None:
            notes.update(parent_id(), note_id_required(), content="Smoke note 2")

        self.step(f"{name}.update", update)
        self.step(f"{name}.list", lambda: notes.list(parent_id()).to_list())

        def delete() -> None:
            notes.delete(parent_id(), note_id_required())

        self.step(f"{name}.delete", delete)

    def check_deals(self) -> None:
        pipeline = self.step(
            "pipelines.create",
            lambda: self.client.pipelines.create(
                name=self._name("pipeline"),
                stages=[
                    {
                        "name": self._name("pipeline-stage"),
                        "probability": 10,
                    }
                ],
            ),
        )
        self.pipeline_id = self._response_id(pipeline)
        self._track("pipeline", self.pipeline_id)

        self.step(
            "pipelines.find",
            lambda: self.client.pipelines.find(
                self._need(self.pipeline_id, "pipeline was not created")
            ),
        )

        def update_pipeline() -> None:
            self.client.pipelines.update(
                self._need(self.pipeline_id, "pipeline was not created"),
                name=self._name("pipeline-updated"),
            )

        self.step("pipelines.update", update_pipeline)
        self.step("pipelines.list", lambda: self.client.pipelines.list().to_list())
        stage_id = self.check_stages(self.pipeline_id)
        self.check_deal_records(self.pipeline_id, stage_id)

        def delete_stage() -> None:
            pipeline_id = self._need(self.pipeline_id, "pipeline was not created")
            self.client.stages.delete(pipeline_id, self._need(stage_id, "stage was not created"))

        self.step("stages.delete", delete_stage)
        self.step(
            "pipelines.delete",
            lambda: self.client.pipelines.delete(
                self._need(self.pipeline_id, "pipeline was not created")
            ),
        )

    def check_stages(self, pipeline_id: Any) -> str | int | None:
        stage = self.step(
            "stages.create",
            lambda: self.client.stages.create(
                self._need(pipeline_id, "pipeline was not created"),
                name=self._name("stage"),
                probability=50,
            ),
        )
        stage_id = self._response_id(stage)
        self._track("stage", stage_id)

        self.step(
            "stages.find",
            lambda: self.client.stages.find(
                pipeline_id, self._need(stage_id, "stage was not created")
            ),
        )

        def update_stage() -> None:
            self.client.stages.update(
                pipeline_id,
                self._need(stage_id, "stage was not created"),
                name=self._name("stage-updated"),
            )

        self.step("stages.update", update_stage)
        self.step(
            "stages.list",
            lambda: self.client.stages.list(
                self._need(pipeline_id, "pipeline was not created")
            ).to_list(),
        )
        return stage_id

    def check_deal_records(self, pipeline_id: Any, stage_id: Any) -> None:
        external_id = self._name("deal-external")

        def create() -> dict[str, Any]:
            self._need(pipeline_id, "pipeline was not created")
            return self.client.deals.create(
                external_id=external_id,
                name=self._name("deal"),
                stage_id=self._need(stage_id, "no stage"),
            )

        deal = self.step("deals.create", create)
        deal_id = self._response_id(deal)
        self._track("deal", deal_id)

        def find_by() -> None:
            found = self.client.deals.find_by(external_id=external_id)
            identifier = self._need(deal_id, "deal was not created")
            if not isinstance(found, dict) or found.get("id") != identifier:
                raise _StepFailure("find_by returned a different id")

        self.step("deals.find_by", find_by)
        self.step(
            "deals.find",
            lambda: self.client.deals.find(self._need(deal_id, "deal was not created")),
        )

        def update() -> None:
            self.client.deals.update(
                self._need(deal_id, "deal was not created"),
                name=self._name("deal-updated"),
            )

        self.step("deals.update", update)
        self.step(
            "deals.list",
            lambda: self.client.deals.list(pipeline_id=pipeline_id).to_list(),
        )
        self.step(
            "deals.delete",
            lambda: self.client.deals.delete(self._need(deal_id, "deal was not created")),
        )

    def check_assets(self) -> None:
        def upload() -> None:
            asset = self.client.assets.upload(
                io.BytesIO(PNG),
                filename=f"{self._name('asset')}.png",
                content_type="image/png",
            )
            if not isinstance(asset, dict) or not str(asset.get("url", "")).startswith("https://"):
                raise _StepFailure("upload returned no https url")

        self.step("assets.upload", upload)

    def check_help_center(self) -> None:
        collection = self.step(
            "collections.create",
            lambda: self.client.collections.create(
                translations={"en": {"name": self._name("collection")}}
            ),
        )
        collection_id = self._response_id(collection)
        self._track("collection", collection_id)
        self.step(
            "collections.find",
            lambda: self.client.collections.find(
                self._need(collection_id, "collection was not created")
            ),
        )
        self._record_skip("collections.update", COLLECTIONS_UPDATE_SKIP)
        self.step("collections.list", lambda: self.client.collections.list().to_list())
        self.check_articles(collection_id)
        self.step(
            "collections.delete",
            lambda: self.client.collections.delete(
                self._need(collection_id, "collection was not created")
            ),
        )

    def check_articles(self, collection_id: Any) -> None:
        def translation(title: str) -> dict[str, Any]:
            return {
                "title": title,
                "description": "Smoke",
                "html_text": "<p>Smoke test</p>",
                "status": "draft",
                "author_id": self._teammate_id_required(),
            }

        producer = "articles.create"

        def create() -> dict[str, Any]:
            parent_id = self._need(collection_id, "collection was not created")
            return self.client.articles.create(
                parent_id=parent_id,
                translations={"en": translation(self._name("article"))},
            )

        article = self.step(producer, create)
        article_id = self._response_id(article)
        self._track("article", article_id)

        def article_id_required() -> Any:
            return self._need(article_id, "article was not created", producer=producer)

        self.step("articles.find", lambda: self.client.articles.find(article_id_required()))

        def update() -> None:
            identifier = article_id_required()
            self.client.articles.update(
                identifier,
                translations={"en": translation(self._name("article-updated"))},
            )

        self.step("articles.update", update)
        self.step("articles.list", lambda: self.client.articles.list().to_list())
        self.step(
            "articles.search",
            lambda: self.client.articles.search(search_text=self._name("article")).to_list(),
        )
        self.step("articles.settings", lambda: self.client.articles.settings())
        self.step("articles.delete", lambda: self.client.articles.delete(article_id_required()))

    def check_news(self) -> None:
        centers = self.step("news_centers.list", lambda: self.client.news_centers.list().to_list())
        if centers is None:
            self._record_failure("news_items")
            return
        if len(centers) == 0:
            self._record_skip("news_items", "there is no news center")
            return
        center_id = centers[0].get("id") if isinstance(centers[0], dict) else None
        self.step("news_centers.find", lambda: self.client.news_centers.find(center_id))
        producer = "news_items.create"

        def create() -> dict[str, Any]:
            return self.client.news_items.create(
                center_id,
                author_id=self._teammate_id_required(),
                status="draft",
                translations={
                    "en": {
                        "title": self._name("news"),
                        "content": "<p>Smoke</p>",
                    }
                },
            )

        item = self.step(producer, create)
        item_id = self._response_id(item)
        self._track("news_item", item_id)

        def item_id_required() -> Any:
            return self._need(item_id, "news item was not created", producer=producer)

        self.step(
            "news_items.find",
            lambda: self.client.news_items.find(center_id, item_id_required()),
        )

        def update() -> None:
            identifier = item_id_required()
            self.client.news_items.update(
                center_id,
                identifier,
                translations={
                    "en": {
                        "title": self._name("news-updated"),
                        "content": "<p>Smoke</p>",
                    }
                },
            )

        self.step("news_items.update", update)
        self.step(
            "news_items.list",
            lambda: self.client.news_items.list(center_id).to_list(),
        )
        self.step(
            "news_items.delete",
            lambda: self.client.news_items.delete(center_id, item_id_required()),
        )

    def check_ecommerce(self) -> None:
        store_name = self._name("store")

        def list_stores() -> list[Any]:
            return self.client.ecommerce.stores.list().to_list()

        stores = self.step("ecommerce.stores.list", list_stores)
        if stores is None:
            self._record_failure("ecommerce")
            return
        store_id: Any = None
        existing = next(
            (
                store
                for store in stores
                if isinstance(store, dict) and store.get("name") == store_name
            ),
            None,
        )
        if existing is not None:
            store_id = existing.get("store_id")
        else:
            created = self.step(
                "ecommerce.stores.create",
                lambda: self.client.ecommerce.stores.create(
                    name=store_name,
                    domain=f"https://{self._name('store')}.example.com",
                    currency_code="USD",
                ),
            )
            if isinstance(created, dict):
                store_id = created.get("store_id")
        if store_id is None or (isinstance(store_id, str) and store_id.strip() == ""):
            self._record_failure("ecommerce")
            return
        self._track("ecommerce_store", store_id)
        self.step(
            "ecommerce.stores.find",
            lambda: self.client.ecommerce.stores.find(store_id),
        )
        self.step(
            "ecommerce.stores.update",
            lambda: self.client.ecommerce.stores.update(store_id, name=store_name),
        )
        customer_id = self.check_ecommerce_customer(store_id)
        product_id = self.check_ecommerce_catalog(store_id)
        self.check_ecommerce_cart_and_order(store_id, customer_id, product_id)

    def check_ecommerce_customer(self, store_id: Any) -> str:
        customer_id = self._name("customer")
        email = f"{self._name('customer')}@example.com"
        created = self.step(
            "ecommerce.customers.create",
            lambda: self.client.ecommerce.customers.create(
                store_id,
                customer_id=customer_id,
                email_address=email,
                first_name=self._name("customer-first"),
            ),
        )
        if created is not None:
            self._track("ecommerce_customer", customer_id)
        self.step(
            "ecommerce.customers.find",
            lambda: self.client.ecommerce.customers.find(store_id, customer_id),
        )
        self.step(
            "ecommerce.customers.update",
            lambda: self.client.ecommerce.customers.update(
                store_id,
                customer_id,
                last_name=self._name("customer-last"),
            ),
        )
        return customer_id

    def check_ecommerce_catalog(self, store_id: Any) -> str:
        ecommerce = self.client.ecommerce
        category_id = self._name("category")
        created_category = self.step(
            "ecommerce.categories.create",
            lambda: ecommerce.categories.create(
                store_id,
                category_id=category_id,
                name=self._name("category"),
            ),
        )
        if created_category is not None:
            self._track("ecommerce_category", category_id)
        self.step(
            "ecommerce.categories.find",
            lambda: ecommerce.categories.find(store_id, category_id),
        )
        self.step(
            "ecommerce.categories.update",
            lambda: ecommerce.categories.update(
                store_id,
                category_id,
                name=self._name("category-updated"),
            ),
        )
        product_id = self._name("product")
        created_product = self.step(
            "ecommerce.products.create",
            lambda: ecommerce.products.create(
                store_id,
                product_id=product_id,
                title=self._name("product"),
                price=1000,
            ),
        )
        if created_product is not None:
            self._track("ecommerce_product", product_id)
        self.step(
            "ecommerce.products.find",
            lambda: ecommerce.products.find(store_id, product_id),
        )
        self.step(
            "ecommerce.products.update",
            lambda: ecommerce.products.update(
                store_id, product_id, title=self._name("product-updated")
            ),
        )
        self.check_ecommerce_variant(store_id, product_id)
        return product_id

    def check_ecommerce_variant(self, store_id: Any, product_id: Any) -> None:
        variants = self.client.ecommerce.variants
        variant_id = self._name("variant")
        created = self.step(
            "ecommerce.variants.create",
            lambda: variants.create(
                store_id,
                product_id,
                product_variant_id=variant_id,
                title=self._name("variant"),
                price=1000,
            ),
        )
        if created is not None:
            self._track("ecommerce_variant", variant_id)
        self.step(
            "ecommerce.variants.find",
            lambda: variants.find(store_id, product_id, variant_id),
        )
        self.step(
            "ecommerce.variants.update",
            lambda: variants.update(
                store_id,
                product_id,
                variant_id,
                title=self._name("variant-updated"),
            ),
        )

    def check_ecommerce_cart_and_order(
        self, store_id: Any, customer_id: Any, product_id: Any
    ) -> None:
        ecommerce = self.client.ecommerce
        line_items = [
            {
                "product_id": product_id,
                "product_variant_id": self._name("variant"),
                "quantity": 1,
                "price": 1000,
            }
        ]
        self.step(
            "ecommerce.carts.create",
            lambda: ecommerce.carts.create(
                store_id,
                customer_id,
                currency_code="USD",
                order_total=1000,
                line_items=line_items,
                checkout_url=f"https://{self._name('checkout')}.example.com/cart",
            ),
        )
        self.step(
            "ecommerce.carts.delete",
            lambda: ecommerce.carts.delete(store_id, customer_id),
        )
        order_id = self._name("order")
        processed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        created_order = self.step(
            "ecommerce.orders.create",
            lambda: ecommerce.orders.create(
                store_id,
                order_id=order_id,
                customer_id=customer_id,
                currency_code="USD",
                order_total=1000,
                financial_status="pending",
                line_items=line_items,
                processed_at=processed_at,
            ),
        )
        if created_order is not None:
            self._track("ecommerce_order", order_id)
        self.step(
            "ecommerce.orders.update",
            lambda: ecommerce.orders.update(
                store_id,
                order_id,
                financial_status="paid",
                line_items=line_items,
            ),
        )

    def check_search(self) -> None:
        filter_query = [
            {"criteria": [{"key": "state", "operator": "IN", "value": ["open", "closed"]}]}
        ]
        first = self.step(
            "conversations.search",
            lambda: self.client.conversations.search(filter_query, per_page=1),
        )
        if first is None:
            self._record_failure("conversations.search next_page")
            return
        if not first.has_next_page:
            self._record_skip("conversations.search next_page", "there is no next page")
            return

        def next_page() -> None:
            following = first.next_page()
            if len(following) == 0 or following[0] is None:
                raise _StepFailure("next page is empty")
            if following[0]["id"] == first[0]["id"]:
                raise _StepFailure("next page starts with the same conversation")

        self.step("conversations.search next_page", next_page)

    def check_lookups(self) -> None:
        def find_by_teammate() -> None:
            email = self.teammate_email
            if email is None or email.strip() == "":
                if self._teammates_list_ok:
                    raise _Skip("no teammate email")
                raise _StepFailure("no teammate email")
            teammate_id = self._teammate_id_required()
            found = self.client.teammates.find_by(email=email)
            if not isinstance(found, dict) or found.get("id") != teammate_id:
                raise _StepFailure("find_by returned a different teammate")

        self.step("teammates.find_by", find_by_teammate)

        def list_campaign_for_unsubscribe() -> Any:
            page = self.client.campaigns.list()
            records = page.to_list()
            self._campaign_for_unsubscribe_ok = True
            self._campaign_for_unsubscribe_empty = len(records) == 0
            return records[0] if records else None

        campaign = self.step("campaigns.list for unsubscribe", list_campaign_for_unsubscribe)

        def campaign_id_required() -> Any:
            if campaign is None:
                if self._campaign_for_unsubscribe_ok and self._campaign_for_unsubscribe_empty:
                    raise _Skip("no campaign")
                raise _StepFailure("no campaign")
            if not isinstance(campaign, dict) or "id" not in campaign:
                raise _StepFailure("no campaign")
            return campaign["id"]

        self.step(
            "campaigns.subscribe",
            lambda: self.client.campaigns.subscribe(campaign_id_required(), email=self.email),
        )
        self.step(
            "campaigns.unsubscribe",
            lambda: self.client.campaigns.unsubscribe(campaign_id_required(), email=self.email),
        )

    def check_tags(self) -> None:
        tag_name = self._name("tag")
        tag = self.step("tags.create", lambda: self.client.tags.create(name=tag_name))
        self.smoke_tag_id = self._response_id(tag)
        self._track("tag", self.smoke_tag_id)
        params: dict[str, Any] = {
            "name": tag_name,
            "contacts": [{"email": self.email}],
        }

        def tag_contacts() -> None:
            self._need(self.contact_id, "contact was not created")
            self._need(self.smoke_tag_id, "tag was not created")
            self.client.tags.tag_contacts(**params)

        self.step("tags.tag_contacts", tag_contacts)

        def untag_contacts() -> None:
            self._need(self.contact_id, "contact was not created")
            self._need(self.smoke_tag_id, "tag was not created")
            self.client.tags.untag_contacts(**params)

        self.step("tags.untag_contacts", untag_contacts)
        self.step(
            "tags.delete",
            lambda: self.client.tags.delete(self._need(self.smoke_tag_id, "tag was not created")),
        )

    def check_contact_delete(self) -> None:
        deleted = self.step(
            "contacts.delete",
            lambda: self.client.contacts.delete(
                self._need(self.contact_id, "contact was not created")
            ),
        )
        if deleted is None:
            self._record_failure("contacts.find after delete")
            return

        def poll() -> None:
            contact_id = self._need(self.contact_id, "contact was not created")
            for _ in range(10):
                self.client.contacts.find(contact_id)
                self._sleep(2)
            raise _StepFailure("expected NotFoundError to be raised")

        self.expect_error("contacts.find after delete", NotFoundError, poll)

    def check_errors(self) -> None:
        def bad_token() -> None:
            with Client(access_token="bad", base_url=BASE_URL) as client:
                client.teammates.list()

        self.expect_error("bad access token", AuthenticationError, bad_token)

        def unreachable() -> None:
            # Reserve a loopback port without listening so the connection is refused.
            with socket.socket() as reserved:
                reserved.bind(("127.0.0.1", 0))
                url = f"https://127.0.0.1:{reserved.getsockname()[1]}"
                with Client(access_token="x", base_url=url, open_timeout=1) as client:
                    client.teammates.list()

        self.expect_error("unreachable base_url", GistConnectionError, unreachable)

    def report(self) -> str:
        lines = [f"counts: passed={self.passed} failed={self.failures} skipped={len(self.skips)}"]
        lines.extend(f"failed: {name}" for name in self.failed_steps)
        for label, value in self.ids.items():
            lines.append(f"id: {label}={_safe_id(value)}")
        for step_name, reason in self.skips:
            lines.append(f"skip: {step_name}: {_safe_text(reason)}")
        return "\n".join(lines)


def main() -> int:
    api_key = os.environ.get("GIST_API_KEY", "")
    if api_key.strip() == "":
        print(
            "usage: GIST_API_KEY=<api key> python scripts/smoke.py",
            file=sys.stderr,
        )
        return 2
    try:
        with Client(access_token=api_key, base_url=BASE_URL) as client:
            try:
                info = client.token_info()
            except Exception:
                print("abort: token_info failed", file=sys.stderr)
                return 1
            workspace_id = info.get("workspace_id") if isinstance(info, dict) else None
            if not isinstance(workspace_id, str) or workspace_id != WORKSPACE_ID:
                print("abort: workspace identity mismatch", file=sys.stderr)
                return 1
            smoke = Smoke(client)
            smoke.run()
            print(smoke.report())
            return 1 if smoke.failures else 0
    except Exception:
        print("abort: smoke failed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
