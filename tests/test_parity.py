from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
PARITY_PATH = ROOT / "scripts" / "parity.py"
INVENTORY_PATH = ROOT / "scripts" / "inventory.json"


def load_parity() -> ModuleType:
    assert PARITY_PATH.is_file(), f"missing parity script at {PARITY_PATH}"
    spec = importlib.util.spec_from_file_location("gist_parity", PARITY_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    return module


def inventory_data() -> tuple[list[str], list[str]]:
    assert INVENTORY_PATH.is_file(), f"missing inventory at {INVENTORY_PATH}"
    raw = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    operations = raw["operations"]
    cases = raw["cases"]
    assert isinstance(operations, list) and all(isinstance(op, str) for op in operations)
    assert isinstance(cases, list) and all(isinstance(case, str) for case in cases)
    return list(operations), list(cases)


def contract_text(operations: list[str], cases: list[str]) -> str:
    lines = [
        "# Synthetic SDK contract",
        "",
        "## Operation inventory",
        "",
        "| Operation | Verb | Path |",
        "| --- | --- | --- |",
    ]
    lines.extend(f"| {operation} | GET | /synthetic |" for operation in operations)
    lines.extend(
        [
            "",
            "## Named behavioural cases",
            "",
            "| Case ID | Ruby example | Behaviour | Input | Expected outcome |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    lines.extend(f"| {case} | synthetic | synthetic | synthetic | synthetic |" for case in cases)
    lines.append("")
    return "\n".join(lines)


def synthetic_records(parity: ModuleType, inventory: Any) -> list[Any]:
    records = []
    for client_mode in ("sync", "async"):
        for index, operation in enumerate(inventory.operations):
            records.append(
                parity.TestRecord(
                    nodeid=f"tests/synthetic.py::test_operation_{index}[{client_mode}]",
                    mode=client_mode,
                    operations=(operation,),
                    cases=(),
                )
            )
        for index, case in enumerate(inventory.cases):
            records.append(
                parity.TestRecord(
                    nodeid=f"tests/synthetic.py::test_case_{index}[{client_mode}]",
                    mode=client_mode,
                    operations=(),
                    cases=(case,),
                )
            )
    return records


def test_real_inventory_is_complete_and_unique() -> None:
    parity = load_parity()
    inventory = parity.load_inventory()
    operations, cases = inventory_data()

    assert list(inventory.operations) == operations
    assert list(inventory.cases) == cases
    assert operations == list(parity.EXPECTED_OPERATIONS)
    assert cases == list(parity.EXPECTED_CASES)
    assert len(operations) == 189
    assert len(set(operations)) == 189
    assert len(cases) == 560
    assert len(set(cases)) == 560
    expected_cases = [f"CORE-{index:03d}" for index in range(1, 133)]
    expected_cases += [f"RES-{index:03d}" for index in range(1, 429)]
    assert set(cases) == set(expected_cases)
    assert {
        "client.token_info",
        "contact_notes.list",
        "company_notes.list",
        "ecommerce.stores.list",
        "ecommerce.carts.delete",
        "article_redirects.list",
        "article_redirects.find",
        "article_redirects.create",
        "article_redirects.update",
        "article_redirects.delete",
        "collections.contents",
        "collections.update_contents",
        "help_center.contents",
        "help_center.update_contents",
        "ticket_types.list",
        "ticket_types.find",
        "ticket_states.list",
        "tickets.list",
        "tickets.find",
        "tickets.search",
        "tickets.create",
        "conversations.convert_to_ticket",
        "tickets.update",
        "tickets.messages",
        "tickets.add_note",
        "tickets.assign",
        "tickets.change_status",
        "tickets.link",
        "tickets.unlink",
        "tickets.share",
        "tickets.delete",
        "ideas.list",
        "ideas.find",
        "ideas.create",
        "ideas.update",
        "ideas.status_preview",
        "ideas.change_status",
        "idea_issues.list",
        "idea_issues.search",
        "idea_issues.create",
        "idea_issues.update",
        "idea_issues.refresh",
        "idea_issues.status_event",
        "idea_issues.unlink",
        "insights.list",
        "insights.find",
        "insights.create",
        "insights.update",
        "insights.extract",
        "insights.extraction",
        "boards.list",
        "boards.find",
        "roadmap.list",
        "roadmap.find",
        "posts.list",
        "posts.find",
        "posts.create",
        "posts.update",
        "posts.preview",
        "posts.publish",
        "posts.unpublish",
        "posts.status_preview",
        "posts.change_status",
        "news_items.shipping_preview",
    } <= set(operations)


def test_cli_standalone_real_inventory() -> None:
    assert PARITY_PATH.is_file(), f"missing parity script at {PARITY_PATH}"
    result = subprocess.run(
        [sys.executable, str(PARITY_PATH)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    output = result.stdout
    assert "PARITY OK" in output
    assert "operations=189/189 sync, 189/189 async" in output
    assert "cases=560/560 sync, 560/560 async" in output
    assert (
        "client.token_info | sync=gist_api.client.Client.token_info | "
        "async=gist_api.client.AsyncClient.token_info |"
    ) in output
    assert (
        "contacts.find | sync=gist_api.resources.contacts.Contacts.find | "
        "async=gist_api.resources.contacts.AsyncContacts.find |"
    ) in output
    assert (
        "tests/test_contacts.py::test_contacts_find_fetches_by_id_and_unwraps_contact[sync]"
        in output
    )
    assert (
        "tests/test_contacts.py::test_contacts_find_fetches_by_id_and_unwraps_contact[async]"
        in output
    )
    assert (
        "contact_notes.list | sync=gist_api.resources.notes.Notes.list | "
        "async=gist_api.resources.notes.AsyncNotes.list |"
    ) in output
    assert (
        "company_notes.find | sync=gist_api.resources.notes.Notes.find | "
        "async=gist_api.resources.notes.AsyncNotes.find |"
    ) in output
    assert (
        "ecommerce.stores.list | sync=gist_api.resources.ecommerce.EcommerceStores.list | "
        "async=gist_api.resources.ecommerce.AsyncEcommerceStores.list |"
    ) in output
    assert (
        "ecommerce.carts.delete | sync=gist_api.resources.ecommerce.EcommerceCarts.delete | "
        "async=gist_api.resources.ecommerce.AsyncEcommerceCarts.delete |"
    ) in output
    assert (
        "article_redirects.list | "
        "sync=gist_api.resources.article_redirects.ArticleRedirects.list | "
        "async=gist_api.resources.article_redirects.AsyncArticleRedirects.list |"
    ) in output
    assert (
        "article_redirects.delete | "
        "sync=gist_api.resources.article_redirects.ArticleRedirects.delete | "
        "async=gist_api.resources.article_redirects.AsyncArticleRedirects.delete |"
    ) in output
    assert (
        "tests/test_article_redirects.py::"
        "test_article_redirects_list_requests_query_params_and_returns_list[sync]"
    ) in output
    assert (
        "tests/test_article_redirects.py::"
        "test_article_redirects_list_requests_query_params_and_returns_list[async]"
    ) in output
    assert (
        "tests/test_article_redirects.py::"
        "test_article_redirects_create_accepts_unicode_and_encoded_dot_in_source[sync]"
    ) in output
    assert (
        "collections.contents | "
        "sync=gist_api.resources.collections.Collections.contents | "
        "async=gist_api.resources.collections.AsyncCollections.contents |"
    ) in output
    assert (
        "collections.update_contents | "
        "sync=gist_api.resources.collections.Collections.update_contents | "
        "async=gist_api.resources.collections.AsyncCollections.update_contents |"
    ) in output
    assert (
        "help_center.contents | "
        "sync=gist_api.resources.help_center.HelpCenter.contents | "
        "async=gist_api.resources.help_center.AsyncHelpCenter.contents |"
    ) in output
    assert (
        "help_center.update_contents | "
        "sync=gist_api.resources.help_center.HelpCenter.update_contents | "
        "async=gist_api.resources.help_center.AsyncHelpCenter.update_contents |"
    ) in output
    assert (
        "tests/test_collections.py::"
        "test_collections_contents_requests_contents_with_query_params_and_returns_items_list[sync]"
    ) in output
    assert (
        "tests/test_collections.py::"
        "test_collections_contents_requests_contents_with_query_params_and_returns_items_list[async]"
    ) in output
    assert (
        "tests/test_help_center.py::"
        "test_help_center_update_contents_orders_and_removes_home_collections_and_rejects_articles"
        "[sync]"
    ) in output
    assert (
        "ticket_types.list | "
        "sync=gist_api.resources.ticket_types.TicketTypes.list | "
        "async=gist_api.resources.ticket_types.AsyncTicketTypes.list |"
    ) in output
    assert (
        "ticket_types.find | "
        "sync=gist_api.resources.ticket_types.TicketTypes.find | "
        "async=gist_api.resources.ticket_types.AsyncTicketTypes.find |"
    ) in output
    assert (
        "ticket_states.list | "
        "sync=gist_api.resources.ticket_states.TicketStates.list | "
        "async=gist_api.resources.ticket_states.AsyncTicketStates.list |"
    ) in output
    assert (
        "tickets.list | "
        "sync=gist_api.resources.tickets.Tickets.list | "
        "async=gist_api.resources.tickets.AsyncTickets.list |"
    ) in output
    assert (
        "tickets.find | "
        "sync=gist_api.resources.tickets.Tickets.find | "
        "async=gist_api.resources.tickets.AsyncTickets.find |"
    ) in output
    assert (
        "tickets.search | "
        "sync=gist_api.resources.tickets.Tickets.search | "
        "async=gist_api.resources.tickets.AsyncTickets.search |"
    ) in output
    assert (
        "tickets.create | "
        "sync=gist_api.resources.tickets.Tickets.create | "
        "async=gist_api.resources.tickets.AsyncTickets.create |"
    ) in output
    assert (
        "conversations.convert_to_ticket | "
        "sync=gist_api.resources.conversations.Conversations.convert_to_ticket | "
        "async=gist_api.resources.conversations.AsyncConversations.convert_to_ticket |"
    ) in output
    assert (
        "tickets.update | "
        "sync=gist_api.resources.tickets.Tickets.update | "
        "async=gist_api.resources.tickets.AsyncTickets.update |"
    ) in output
    assert (
        "tickets.messages | "
        "sync=gist_api.resources.tickets.Tickets.messages | "
        "async=gist_api.resources.tickets.AsyncTickets.messages |"
    ) in output
    assert (
        "tickets.add_note | "
        "sync=gist_api.resources.tickets.Tickets.add_note | "
        "async=gist_api.resources.tickets.AsyncTickets.add_note |"
    ) in output
    assert (
        "tickets.assign | "
        "sync=gist_api.resources.tickets.Tickets.assign | "
        "async=gist_api.resources.tickets.AsyncTickets.assign |"
    ) in output
    assert (
        "tickets.change_status | "
        "sync=gist_api.resources.tickets.Tickets.change_status | "
        "async=gist_api.resources.tickets.AsyncTickets.change_status |"
    ) in output
    assert (
        "tickets.link | "
        "sync=gist_api.resources.tickets.Tickets.link | "
        "async=gist_api.resources.tickets.AsyncTickets.link |"
    ) in output
    assert (
        "tickets.unlink | "
        "sync=gist_api.resources.tickets.Tickets.unlink | "
        "async=gist_api.resources.tickets.AsyncTickets.unlink |"
    ) in output
    assert (
        "tickets.share | "
        "sync=gist_api.resources.tickets.Tickets.share | "
        "async=gist_api.resources.tickets.AsyncTickets.share |"
    ) in output
    assert (
        "tickets.delete | "
        "sync=gist_api.resources.tickets.Tickets.delete | "
        "async=gist_api.resources.tickets.AsyncTickets.delete |"
    ) in output
    assert (
        "ideas.list | sync=gist_api.resources.ideas.Ideas.list | "
        "async=gist_api.resources.ideas.AsyncIdeas.list |"
    ) in output
    assert (
        "ideas.find | sync=gist_api.resources.ideas.Ideas.find | "
        "async=gist_api.resources.ideas.AsyncIdeas.find |"
    ) in output
    assert (
        "ideas.create | sync=gist_api.resources.ideas.Ideas.create | "
        "async=gist_api.resources.ideas.AsyncIdeas.create |"
    ) in output
    assert (
        "ideas.update | sync=gist_api.resources.ideas.Ideas.update | "
        "async=gist_api.resources.ideas.AsyncIdeas.update |"
    ) in output
    assert (
        "ideas.status_preview | sync=gist_api.resources.ideas.Ideas.status_preview | "
        "async=gist_api.resources.ideas.AsyncIdeas.status_preview |"
    ) in output
    assert (
        "ideas.change_status | sync=gist_api.resources.ideas.Ideas.change_status | "
        "async=gist_api.resources.ideas.AsyncIdeas.change_status |"
    ) in output
    assert (
        "idea_issues.list | sync=gist_api.resources.idea_issues.IdeaIssues.list | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.list |"
    ) in output
    assert (
        "idea_issues.search | sync=gist_api.resources.idea_issues.IdeaIssues.search | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.search |"
    ) in output
    assert (
        "idea_issues.create | sync=gist_api.resources.idea_issues.IdeaIssues.create | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.create |"
    ) in output
    assert (
        "idea_issues.update | sync=gist_api.resources.idea_issues.IdeaIssues.update | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.update |"
    ) in output
    assert (
        "idea_issues.refresh | sync=gist_api.resources.idea_issues.IdeaIssues.refresh | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.refresh |"
    ) in output
    assert (
        "idea_issues.status_event | "
        "sync=gist_api.resources.idea_issues.IdeaIssues.status_event | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.status_event |"
    ) in output
    assert (
        "idea_issues.unlink | sync=gist_api.resources.idea_issues.IdeaIssues.unlink | "
        "async=gist_api.resources.idea_issues.AsyncIdeaIssues.unlink |"
    ) in output
    assert (
        "insights.list | sync=gist_api.resources.insights.Insights.list | "
        "async=gist_api.resources.insights.AsyncInsights.list |"
    ) in output
    assert (
        "insights.find | sync=gist_api.resources.insights.Insights.find | "
        "async=gist_api.resources.insights.AsyncInsights.find |"
    ) in output
    assert (
        "insights.create | sync=gist_api.resources.insights.Insights.create | "
        "async=gist_api.resources.insights.AsyncInsights.create |"
    ) in output
    assert (
        "insights.update | sync=gist_api.resources.insights.Insights.update | "
        "async=gist_api.resources.insights.AsyncInsights.update |"
    ) in output
    assert (
        "insights.extract | sync=gist_api.resources.insights.Insights.extract | "
        "async=gist_api.resources.insights.AsyncInsights.extract |"
    ) in output
    assert (
        "insights.extraction | sync=gist_api.resources.insights.Insights.extraction | "
        "async=gist_api.resources.insights.AsyncInsights.extraction |"
    ) in output
    assert (
        "boards.list | sync=gist_api.resources.boards.Boards.list | "
        "async=gist_api.resources.boards.AsyncBoards.list |"
    ) in output
    assert (
        "boards.find | sync=gist_api.resources.boards.Boards.find | "
        "async=gist_api.resources.boards.AsyncBoards.find |"
    ) in output
    assert (
        "roadmap.list | sync=gist_api.resources.roadmap.Roadmap.list | "
        "async=gist_api.resources.roadmap.AsyncRoadmap.list |"
    ) in output
    assert (
        "roadmap.find | sync=gist_api.resources.roadmap.Roadmap.find | "
        "async=gist_api.resources.roadmap.AsyncRoadmap.find |"
    ) in output
    assert (
        "posts.list | sync=gist_api.resources.posts.Posts.list | "
        "async=gist_api.resources.posts.AsyncPosts.list |"
    ) in output
    assert (
        "posts.find | sync=gist_api.resources.posts.Posts.find | "
        "async=gist_api.resources.posts.AsyncPosts.find |"
    ) in output
    assert (
        "posts.create | sync=gist_api.resources.posts.Posts.create | "
        "async=gist_api.resources.posts.AsyncPosts.create |"
    ) in output
    assert (
        "posts.update | sync=gist_api.resources.posts.Posts.update | "
        "async=gist_api.resources.posts.AsyncPosts.update |"
    ) in output
    assert (
        "posts.preview | sync=gist_api.resources.posts.Posts.preview | "
        "async=gist_api.resources.posts.AsyncPosts.preview |"
    ) in output
    assert (
        "posts.publish | sync=gist_api.resources.posts.Posts.publish | "
        "async=gist_api.resources.posts.AsyncPosts.publish |"
    ) in output
    assert (
        "posts.unpublish | sync=gist_api.resources.posts.Posts.unpublish | "
        "async=gist_api.resources.posts.AsyncPosts.unpublish |"
    ) in output
    assert (
        "posts.status_preview | sync=gist_api.resources.posts.Posts.status_preview | "
        "async=gist_api.resources.posts.AsyncPosts.status_preview |"
    ) in output
    assert (
        "posts.change_status | sync=gist_api.resources.posts.Posts.change_status | "
        "async=gist_api.resources.posts.AsyncPosts.change_status |"
    ) in output
    assert (
        "news_items.shipping_preview | "
        "sync=gist_api.resources.news_items.NewsItems.shipping_preview | "
        "async=gist_api.resources.news_items.AsyncNewsItems.shipping_preview |"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_create_posts_customer_ticket_with_contact_message_actor_and_fields[sync]"
    ) in output
    assert (
        "tests/test_conversations.py::"
        "test_conversations_convert_to_ticket_keeps_existing_ticket_in_duplicate_409_without_replay"
        "[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_update_preserves_false_skip_notifications_and_custom_fields_without_overrides"
        "[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_search_posts_nested_filter_query_with_time_filters[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_search_reposts_snapshotted_body_across_cursor_pages_until_empty[async]"
    ) in output
    assert (
        "tests/test_ticket_types.py::"
        "test_ticket_types_list_selects_archived_ticket_types_only_with_archived_true[sync]"
    ) in output
    assert (
        "tests/test_ticket_types.py::"
        "test_ticket_types_list_selects_archived_ticket_types_only_with_archived_true[async]"
    ) in output
    assert (
        "tests/test_ticket_types.py::"
        "test_ticket_types_find_finds_archived_only_with_archived_true_and_returns_404_by_default"
        "[sync]"
    ) in output
    assert (
        "tests/test_ticket_states.py::"
        "test_ticket_states_list_includes_archived_states_and_never_exposes_a_next_page[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_list_treats_empty_tickets_object_as_empty_and_follows_ascending_bound_cursor"
        "[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::test_tickets_list_auto_paging_stops_on_empty_tickets_object[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_find_raises_not_found_when_workspace_or_ticket_is_unavailable[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_messages_requests_notes_with_paging_filters_and_returns_messages_list[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_messages_preserves_cursor_order_and_returns_empty_messages_array_page[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_add_note_accepts_bot_and_email_actors_and_rejects_public_reply[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_assign_assigns_team_and_clears_assignment_with_explicit_null[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_change_status_snoozes_until_explicit_timestamp_and_surfaces_customer_refusal"
        "[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_link_links_conversation_with_actor_and_unwraps_ticket_envelope[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_link_rejects_conversation_with_different_contact[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_unlink_sends_conversation_id_and_actor_in_delete_json_body[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_unlink_keeps_conversation_id_out_of_query_and_surfaces_shared_refusal"
        "[async]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_share_shares_ticket_with_actor_and_unwraps_ticket_envelope[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_share_allows_omitted_attrs_and_surfaces_shared_ticket_refusal[async]"
    ) in output
    assert (
        "tests/test_tickets.py::test_tickets_delete_sends_no_body_and_returns_deleted_ticket[sync]"
    ) in output
    assert (
        "tests/test_tickets.py::"
        "test_tickets_delete_accepts_actor_body_and_never_replays_lost_response[async]"
    ) in output
    for name in (
        "test_ideas_list_sends_filters_and_paging_and_returns_an_ideas_list",
        "test_ideas_list_retains_filters_across_next_page_and_stops_at_blank_ideas_page",
        "test_ideas_find_fetches_an_idea_by_id_and_unwraps_idea_envelope",
        "test_ideas_find_keeps_idea_id_42_separate_from_linked_post_id_7",
        "test_ideas_create_posts_flat_idea_attributes_and_unwraps_idea_envelope",
        "test_ideas_create_surfaces_hidden_workspace_404",
        "test_ideas_update_patches_flat_idea_attributes_and_unwraps_idea_envelope",
        "test_ideas_update_clears_description_with_explicit_null_and_preserves_omission",
        "test_ideas_status_preview_posts_status_and_unwraps_review_preview",
        "test_ideas_status_preview_preserves_explicit_false_update_both_without_writing",
        "test_ideas_change_status_applies_caller_approved_review_and_unwraps_idea",
        "test_ideas_change_status_rejects_stale_review_with_409_without_refresh_or_resubmit",
    ):
        assert f"tests/test_ideas.py::{name}[sync]" in output
        assert f"tests/test_ideas.py::{name}[async]" in output
    for name in (
        "test_idea_issues_list_fetches_whole_issues_body_without_paging_or_unwrapping",
        "test_idea_issues_list_preserves_providers_and_destinations_metadata_alongside_issues",
        "test_idea_issues_search_posts_provider_and_query_and_returns_whole_issues_body",
        "test_idea_issues_search_works_with_read_only_key_as_single_post_and_never_paginates",
        "test_idea_issues_create_links_linear_issue_with_one_post_and_returns_whole_updated_list",
        "test_idea_issues_create_links_and_creates_across_providers_and_surfaces_conflicts",
        "test_idea_issues_update_patches_sync_false_with_confirm_and_returns_whole_list",
        "test_idea_issues_update_maps_read_only_and_missing_permission_refusals",
        "test_idea_issues_refresh_posts_no_attributes_and_returns_whole_updated_list",
        "test_idea_issues_refresh_makes_one_post_and_surfaces_provider_503_without_retry",
        "test_idea_issues_status_event_posts_caller_event_and_returns_whole_accepted_body",
        "test_idea_issues_status_event_preserves_fixed_delivery_and_separates_grants",
        "test_idea_issues_unlink_sends_confirm_in_delete_json_body_and_returns_whole_list",
        "test_idea_issues_unlink_keeps_confirmation_in_delete_body_and_surfaces_validation",
    ):
        assert f"tests/test_idea_issues.py::{name}[sync]" in output
        assert f"tests/test_idea_issues.py::{name}[async]" in output
    for name in (
        "test_insights_list_sends_filters_and_paging_and_returns_an_insights_list",
        "test_insights_list_applies_date_filters_across_next_page_and_keeps_total_count_on_wire",
        "test_insights_find_fetches_an_insight_by_id_and_unwraps_insight_envelope",
        "test_insights_find_allows_read_only_keys_and_surfaces_permission_denial",
        "test_insights_create_captures_external_evidence_and_unwraps_insight_envelope",
        "test_insights_create_captures_gist_zero_offsets_and_surfaces_disabled_external_and_conflicts",
        "test_insights_update_patches_external_insight_fields_and_unwraps_insight_envelope",
        "test_insights_update_preserves_explicit_null_idea_and_source_url",
        "test_insights_extract_submits_confirmed_ordered_transcript_and_unwraps_queued_extraction",
        "test_insights_extract_keeps_confirmation_and_id_explicit_and_surfaces_errors_without_leaks",
        "test_insights_extraction_fetches_an_extraction_by_opaque_request_id_in_any_state",
        "test_insights_extraction_scopes_key_and_surfaces_permission_missing_validation_and_retry",
    ):
        assert f"tests/test_insights.py::{name}[sync]" in output
        assert f"tests/test_insights.py::{name}[async]" in output
    for name in (
        "test_boards_list_pages_boards_with_paging_only_parameters_and_returns_a_boards_list",
        "test_boards_list_pages_lazily_and_surfaces_filter_paging_and_read_only_rules",
        "test_boards_find_fetches_a_board_by_id_and_unwraps_the_board_envelope",
        "test_boards_find_read_only_invalid_ids_encoding_404_permission_and_retry_rules",
    ):
        assert f"tests/test_boards.py::{name}[sync]" in output
        assert f"tests/test_boards.py::{name}[async]" in output
    for name in (
        "test_roadmap_list_filters_live_roadmap_rows_by_board_and_status_and_returns_a_roadmap_list",
        "test_roadmap_list_pages_lazily_validates_filters_and_read_only_and_retries",
        "test_roadmap_find_fetches_a_live_roadmap_post_by_public_post_id_and_unwraps_the_post_envelope",
        "test_roadmap_find_404_unpublished_ids_encoding_permission_and_retries",
    ):
        assert f"tests/test_roadmap.py::{name}[sync]" in output
        assert f"tests/test_roadmap.py::{name}[async]" in output
    for name in (
        "test_posts_list_filters_private_posts_by_state_and_idea_id_and_returns_a_posts_list",
        "test_posts_list_pages_denies_readonly_oauth_get_rejects_bad_filters_and_retries",
        "test_posts_find_fetches_a_draft_post_by_id_and_unwraps_the_post_envelope",
        "test_posts_find_covers_live_payload_permissions_missing_ids_encoding_and_retries",
        "test_posts_create_creates_a_draft_from_an_idea_id_and_unwraps_the_post_envelope",
        "test_posts_create_covers_duplicates_validation_permissions_and_write_retries",
        "test_posts_update_replaces_full_versioned_draft_and_unwraps_updated_post_envelope",
        "test_posts_update_covers_explicit_nulls_validation_permissions_and_retries",
        "test_posts_preview_previews_versioned_status_and_unwraps_review_without_publishing",
        "test_posts_preview_validates_inputs_encodes_ids_permissions_and_write_retries",
        "test_posts_publish_publishes_reviewed_version_and_unwraps_published_post",
        "test_posts_publish_rejects_stale_reviews_and_versions_validates_permissions_and_retries",
        "test_posts_unpublish_sends_only_version_and_unwraps_unpublished_post",
        "test_posts_unpublish_validates_inputs_permissions_and_never_retries_uncertain_delivery",
        "test_posts_status_preview_preserves_false_update_both_and_unwraps_preview",
        "test_posts_status_preview_validates_update_both_permissions_and_write_retries",
        "test_posts_change_status_applies_caller_approved_review_and_unwraps_updated_post",
        "test_posts_change_status_rejects_missing_or_stale_reviews_versions_permissions_and_retries",
    ):
        assert f"tests/test_posts.py::{name}[sync]" in output
        assert f"tests/test_posts.py::{name}[async]" in output
    for name in (
        "test_news_items_shipping_preview_previews_ordered_idea_ids_without_publishing",
        "test_news_items_shipping_preview_validates_inputs_encodes_ids_permissions_and_write_retries",
    ):
        assert f"tests/test_news_items.py::{name}[sync]" in output
        assert f"tests/test_news_items.py::{name}[async]" in output


def test_contract_parses_to_checked_in_inventory() -> None:
    parity = load_parity()
    operations, cases = inventory_data()
    parsed = parity.parse_contract(contract_text(operations, cases))

    assert parsed == parity.load_inventory()


@pytest.mark.parametrize(
    "mutate",
    ["duplicate_operation", "duplicate_case"],
)
def test_duplicate_contract_entries_rejected(
    mutate: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parity = load_parity()
    operations, cases = inventory_data()
    if mutate == "duplicate_operation":
        text = contract_text(operations + [operations[0]], cases)
    else:
        text = contract_text(operations, cases + [cases[0]])

    with pytest.raises(parity.ParityError, match="duplicate"):
        parity.parse_contract(text)

    path = tmp_path / f"{mutate}.md"
    path.write_text(text, encoding="utf-8")
    result = parity.main([str(path)])
    captured = capsys.readouterr()
    assert result != 0
    assert "duplicate" in captured.err


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        ("missing_operation", "missing operations: news_items.shipping_preview"),
        ("stale_operation", "unexpected operations: help_center.search"),
        ("reordered_operations", "operation order differs from expected inventory"),
        ("missing_case", "missing cases: RES-428"),
        ("extra_case", "unexpected cases: RES-429"),
        ("reordered_cases", "case order differs from expected inventory"),
    ],
)
def test_inventory_rejects_missing_stale_or_reordered_entries(
    mutate: str, message: str, tmp_path: Path
) -> None:
    parity = load_parity()
    operations, cases = inventory_data()
    if mutate == "missing_operation":
        operations = operations[:-1]
    elif mutate == "stale_operation":
        operations = operations[:-1] + ["help_center.search"]
    elif mutate == "reordered_operations":
        operations = [operations[1], operations[0], *operations[2:]]
    elif mutate == "missing_case":
        cases = cases[:-1]
    elif mutate == "extra_case":
        cases = cases + ["RES-429"]
    else:
        cases = [cases[1], cases[0], *cases[2:]]
    path = tmp_path / f"{mutate}.json"
    path.write_text(json.dumps({"operations": operations, "cases": cases}), encoding="utf-8")

    with pytest.raises(parity.ParityError) as caught:
        parity.load_inventory(path)

    assert message in str(caught.value)


def test_explicit_inventory_supports_noncontiguous_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parity = load_parity()
    monkeypatch.setattr(parity, "EXPECTED_OPERATIONS", ("teams.list", "teams.find"))
    monkeypatch.setattr(parity, "EXPECTED_CASES", ("CORE-001", "RES-311", "RES-400"))
    path = tmp_path / "noncontiguous.json"
    path.write_text(
        json.dumps(
            {
                "operations": ["teams.list", "teams.find"],
                "cases": ["CORE-001", "RES-311", "RES-400"],
            }
        ),
        encoding="utf-8",
    )

    inventory = parity.load_inventory(path)

    assert inventory.cases == ("CORE-001", "RES-311", "RES-400")


def test_duplicate_inventory_entries_rejected(tmp_path: Path) -> None:
    parity = load_parity()
    operations, cases = inventory_data()

    duplicate_operations = tmp_path / "dup_operations.json"
    duplicate_operations.write_text(
        json.dumps({"operations": operations + [operations[-1]], "cases": cases}),
        encoding="utf-8",
    )
    with pytest.raises(parity.ParityError, match="duplicate"):
        parity.load_inventory(duplicate_operations)

    duplicate_cases = tmp_path / "dup_cases.json"
    duplicate_cases.write_text(
        json.dumps({"operations": operations, "cases": cases + [cases[-1]]}),
        encoding="utf-8",
    )
    with pytest.raises(parity.ParityError, match="duplicate"):
        parity.load_inventory(duplicate_cases)


def test_contract_drift_rejected(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    parity = load_parity()
    operations, cases = inventory_data()

    drift_operation = [operation for operation in operations if operation != "contacts.find"]
    operation_path = tmp_path / "drift_operation.md"
    operation_path.write_text(contract_text(drift_operation, cases), encoding="utf-8")
    result = parity.main([str(operation_path)])
    captured = capsys.readouterr()
    assert result != 0
    assert "contract drift" in captured.err
    assert "contacts.find" in captured.err

    case_path = tmp_path / "drift_case.md"
    case_path.write_text(contract_text(operations, cases + ["RES-999"]), encoding="utf-8")
    result = parity.main([str(case_path)])
    captured = capsys.readouterr()
    assert result != 0
    assert "contract drift" in captured.err
    assert "RES-999" in captured.err


@pytest.mark.parametrize(
    ("client_kind", "class_name"),
    [("sync", "Contacts"), ("async", "AsyncContacts")],
)
def test_temporary_missing_method_rejected(
    client_kind: str, class_name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    parity = load_parity()
    from gist_api.resources import contacts

    resource_class = getattr(contacts, class_name)
    monkeypatch.delattr(resource_class, "find")

    discovered = parity.discover_clients()
    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert f"missing {client_kind} operation" in message
    assert "contacts.find" in message


def test_extra_operation_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    parity = load_parity()
    from gist_api.resources.teams import Teams

    def unexpected(self: object) -> None:
        return None

    monkeypatch.setattr(Teams, "unexpected", unexpected, raising=False)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "unexpected sync operation" in message
    assert "teams.unexpected" in message


def test_wrong_asyncness_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    parity = load_parity()
    from gist_api.resources.teams import AsyncTeams, Teams

    async def async_list(self: object) -> None:
        return None

    def sync_find(self: object, id: object = None) -> None:
        return None

    monkeypatch.setattr(Teams, "list", async_list)
    monkeypatch.setattr(AsyncTeams, "find", sync_find)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "wrong asyncness for sync operation teams.list" in message
    assert "wrong asyncness for async operation teams.find" in message


def test_missing_case_rejected() -> None:
    parity = load_parity()
    inventory = parity.load_inventory()
    records = synthetic_records(parity, inventory)
    missing_case = "CORE-001"
    records = [
        record for record in records if not (record.mode == "sync" and missing_case in record.cases)
    ]

    with pytest.raises(parity.ParityError) as caught:
        parity.analyze_tests(inventory, records)

    message = str(caught.value)
    assert "uncovered case in sync" in message
    assert missing_case in message


def test_unexecuted_async_case_rejected() -> None:
    parity = load_parity()
    inventory = parity.load_inventory()
    records = synthetic_records(parity, inventory)
    records = [
        record for record in records if not (record.mode == "async" and "RES-396" in record.cases)
    ]

    with pytest.raises(parity.ParityError) as caught:
        parity.analyze_tests(inventory, records)

    message = str(caught.value)
    assert "uncovered case in async" in message
    assert "RES-396" in message


def test_missing_async_article_redirect_binding_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import article_redirects

    monkeypatch.delattr(article_redirects.AsyncArticleRedirects, "delete")
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert "article_redirects.delete" in message


def test_missing_async_help_center_binding_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import help_center

    monkeypatch.delattr(help_center.AsyncHelpCenter, "update_contents")
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert "help_center.update_contents" in message


@pytest.mark.parametrize(
    ("module_name", "class_name", "method", "operation"),
    [
        ("ticket_types", "AsyncTicketTypes", "list", "ticket_types.list"),
        ("ticket_types", "AsyncTicketTypes", "find", "ticket_types.find"),
        ("ticket_states", "AsyncTicketStates", "list", "ticket_states.list"),
        ("tickets", "AsyncTickets", "list", "tickets.list"),
        ("tickets", "AsyncTickets", "find", "tickets.find"),
        ("tickets", "AsyncTickets", "search", "tickets.search"),
    ],
)
def test_missing_async_ticket_read_binding_rejected(
    module_name: str,
    class_name: str,
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import ticket_states, ticket_types, tickets

    modules = {
        "ticket_types": ticket_types,
        "ticket_states": ticket_states,
        "tickets": tickets,
    }
    resource_class = getattr(modules[module_name], class_name)

    monkeypatch.delattr(resource_class, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("module_name", "class_name", "method", "operation"),
    [
        ("tickets", "AsyncTickets", "create", "tickets.create"),
        (
            "conversations",
            "AsyncConversations",
            "convert_to_ticket",
            "conversations.convert_to_ticket",
        ),
        ("tickets", "AsyncTickets", "update", "tickets.update"),
    ],
)
def test_missing_async_ticket_write_binding_rejected(
    module_name: str,
    class_name: str,
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import conversations, tickets

    modules = {"conversations": conversations, "tickets": tickets}
    resource_class = getattr(modules[module_name], class_name)

    monkeypatch.delattr(resource_class, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("messages", "tickets.messages"),
        ("add_note", "tickets.add_note"),
        ("assign", "tickets.assign"),
        ("change_status", "tickets.change_status"),
    ],
)
def test_missing_async_ticket_private_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import tickets

    monkeypatch.delattr(tickets.AsyncTickets, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("link", "tickets.link"),
        ("unlink", "tickets.unlink"),
        ("share", "tickets.share"),
        ("delete", "tickets.delete"),
    ],
)
def test_missing_async_ticket_link_share_delete_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import tickets

    monkeypatch.delattr(tickets.AsyncTickets, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "ideas.list"),
        ("find", "ideas.find"),
        ("create", "ideas.create"),
        ("update", "ideas.update"),
        ("status_preview", "ideas.status_preview"),
        ("change_status", "ideas.change_status"),
    ],
)
def test_missing_async_ideas_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import ideas

    monkeypatch.delattr(ideas.AsyncIdeas, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "idea_issues.list"),
        ("search", "idea_issues.search"),
        ("create", "idea_issues.create"),
        ("update", "idea_issues.update"),
        ("refresh", "idea_issues.refresh"),
        ("status_event", "idea_issues.status_event"),
        ("unlink", "idea_issues.unlink"),
    ],
)
def test_missing_async_idea_issues_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import idea_issues

    monkeypatch.delattr(idea_issues.AsyncIdeaIssues, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "insights.list"),
        ("find", "insights.find"),
        ("create", "insights.create"),
        ("update", "insights.update"),
        ("extract", "insights.extract"),
        ("extraction", "insights.extraction"),
    ],
)
def test_missing_async_insights_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import insights

    monkeypatch.delattr(insights.AsyncInsights, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "boards.list"),
        ("find", "boards.find"),
    ],
)
def test_missing_async_boards_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import boards

    monkeypatch.delattr(boards.AsyncBoards, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "roadmap.list"),
        ("find", "roadmap.find"),
    ],
)
def test_missing_async_roadmap_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import roadmap

    monkeypatch.delattr(roadmap.AsyncRoadmap, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("list", "posts.list"),
        ("find", "posts.find"),
        ("create", "posts.create"),
        ("update", "posts.update"),
        ("preview", "posts.preview"),
        ("publish", "posts.publish"),
        ("unpublish", "posts.unpublish"),
        ("status_preview", "posts.status_preview"),
        ("change_status", "posts.change_status"),
    ],
)
def test_missing_async_posts_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import posts

    monkeypatch.delattr(posts.AsyncPosts, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


@pytest.mark.parametrize(
    ("method", "operation"),
    [
        ("shipping_preview", "news_items.shipping_preview"),
    ],
)
def test_missing_async_news_items_binding_rejected(
    method: str,
    operation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parity = load_parity()
    from gist_api.resources import news_items

    monkeypatch.delattr(news_items.AsyncNewsItems, method)
    discovered = parity.discover_clients()

    with pytest.raises(parity.ParityError) as caught:
        parity.validate_discovery(parity.load_inventory(), discovered)

    message = str(caught.value)
    assert "missing async operation" in message
    assert operation in message


def test_unknown_markers_rejected() -> None:
    parity = load_parity()
    inventory = parity.load_inventory()
    records = synthetic_records(parity, inventory)
    records.append(
        parity.TestRecord(
            nodeid="tests/synthetic.py::test_mystery[sync]",
            mode="sync",
            operations=("mystery.missing",),
            cases=("RES-999",),
        )
    )

    with pytest.raises(parity.ParityError) as caught:
        parity.analyze_tests(inventory, records)

    message = str(caught.value)
    assert "unknown operation" in message
    assert "mystery.missing" in message
    assert "unknown case" in message
    assert "RES-999" in message


def test_discovery_closes_async_client(monkeypatch):
    from unittest.mock import AsyncMock

    from gist_api import AsyncClient

    close = AsyncMock()
    monkeypatch.setattr(AsyncClient, "aclose", close)
    load_parity().discover_clients()
    close.assert_awaited_once()
