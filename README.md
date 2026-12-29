# gist-sdk

The official Python 3.10+ client for the [Gist API](https://developers.getgist.com/): contacts, conversations, companies, notes, deals and pipelines, events, tags, subscription types, segments, forms, campaigns, teams and teammates, help center articles and collections, collection and Help Center contents, article redirects, tickets, ideas, idea issues, insights, boards, roadmap, private posts, news, file uploads and ecommerce.

Install `gist-sdk` from PyPI and `import gist_api`. The only direct runtime dependency is `httpx`; the package ships type information (`py.typed`) and passes `mypy --strict`.

## Installation

```sh
pip install gist-sdk
```

Or with uv:

```sh
uv add gist-sdk
```

Requires Python 3.10 or later.

## Quick start

```python
import os

from gist_api import Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    contact = client.contacts.create(email="ada@example.com", name="Ada Lovelace")
    print(contact["id"])  # 42

    page = client.contacts.list(per_page=50)
    for record in page:
        print(record["email"])
```

Resource methods return plain `dict` objects with string keys: the API's JSON with its outer envelope removed. List methods return a `List` (or `AsyncList`) page object; see [Pagination](#pagination). Methods that take attributes accept a dictionary, keyword arguments, or both; keyword arguments override dictionary entries with the same wire key, and unknown API fields pass through. `from_` is accepted as the keyword spelling of the reserved wire key `from` for conversation sender maps; a literal dictionary key `"from"` is preserved.

Client representations include only the class and normalised `base_url`; access tokens never appear in `repr()`, errors or diagnostics.

## Configuration

`Client` and `AsyncClient` accept the same options:

| Option | Default | Description |
| --- | --- | --- |
| `access_token` | required | API key or OAuth access token. Raw tokens and `"Bearer <token>"` are both accepted; one case-insensitive prefix is removed. The client sends exactly one `Authorization: Bearer <token>` header. |
| `base_url` | `"https://api.getgist.com"` | Absolute HTTP(S) URL. Trailing slashes are stripped; an optional path prefix is preserved exactly once. Credentials, query strings, fragments and malformed URLs are rejected. Redirects are not followed, so a 3xx response raises `ApiError`. |
| `open_timeout` | `5` | Connection open timeout in seconds; must be a positive number. |
| `read_timeout` | `30` | Response read timeout in seconds; must be a positive number. |
| `max_retries` | `2` | Extra attempts for retryable failures. Must be a non-negative integer; set to `0` to disable retries. |

```python
from gist_api import Client

client = Client(
    access_token="your-token",
    base_url="https://api.getgist.com",
    open_timeout=5,
    read_timeout=30,
    max_retries=2,
)
```

Invalid values raise `ValueError`; wrong types or invalid call signatures raise `TypeError`. Both are rejected locally before any request is sent. Requests send `Accept: application/json` and `User-Agent: gist-api-python/1.0.0 python/<runtime version>` using the installed package and Python versions. Tokens are never sent in query parameters or included in error messages.

Positional IDs accept strings or integers, are required and must not be blank, `.` or `..`. Path segments are percent-encoded, including dots as `%2E`, spaces as `%20` and embedded slashes as `%2F`. Parent IDs are validated before child IDs.

## Authentication

Use an API key from the Gist dashboard: [Settings → API key](https://app.getgist.com/projects/_/settings/api-key). API keys work on every endpoint except `idea_issues.status_event`, which requires a provider OAuth token issued to the linked provider application's Gist OAuth grant.

OAuth access tokens work only on the resources an app's scopes cover; elsewhere the API returns `401` (`AuthenticationError`).

| Resource | OAuth token |
| --- | --- |
| `contacts` (except `batch_status`, `companies`, `add_company`, `remove_company`) | Yes |
| `conversations` (including `search`) | Yes |
| `events.list` | Yes |
| `tags` | Yes |
| `teams`, `teammates` | Yes |
| `ticket_types`, `ticket_states`, `tickets` | Yes, with `read_tickets` for reads (including private notes) and `write_tickets` for writes (including notes, assignment, status, link/unlink, share and delete; customer `tickets.create` also needs `write_conversations`) |
| `ideas` | Yes, with `read_ideas` for `list`/`find`, `write_ideas` for `create`/`update`, and `publish_feedback` for `status_preview`/`change_status` |
| `idea_issues` | Yes, with `read_ideas` for `list`/`search`, `write_ideas` for `create`/`refresh`/`unlink`, `publish_feedback` for `update` and controlling sync links; `status_event` requires a provider OAuth token issued to the linked provider application's Gist OAuth grant, not a workspace API key. Read-only keys may list and search |
| `boards`, `roadmap` | Yes, with `read_ideas` for `list`/`find`; workspace API keys, including read-only keys, may read |
| `posts` | Yes, with `publish_feedback` for `list`/`find`/`create`/`update`/`preview`/`publish`/`unpublish`/`status_preview`/`change_status`; workspace API keys must be full keys (read-only keys get `403` even on GET) |
| `insights` | Yes, with `read_insights` for `list`/`find` and `write_insights` for `create`/`update`; `extract` and `extraction` are API-key only with a full workspace key. Read-only keys may read `list`/`find` |
| `client.token_info` | Yes, with any valid token |
| Everything else: `contacts.batch_status`, `contacts.companies`, `contacts.add_company`, `contacts.remove_company`, `events.track`, subscription types, segments, forms, campaigns, companies, company properties, contact and company notes, pipelines, stages, deals, articles, collections, help center contents, article redirects, assets, news, ecommerce | No: API key only |

Read-only API keys pass the read-only guard for ordinary GET requests and allowlisted POST searches such as `conversations.search`, `tickets.search` and `idea_issues.search`, with two GET exceptions: `posts.*` GETs also require `publish_feedback` or a full workspace key, and `insights.extraction` requires a full workspace key. Other writes raise `gist_api.PermissionError` (`403`). `idea_issues.status_event` requires a provider OAuth token issued to the linked external provider application's Gist OAuth grant; workspace API keys (including full keys) and other OAuth applications fail with `403`. Endpoint-specific access checks still apply. `gist_api.PermissionError` shadows the built-in exception name if imported directly.

The API rate limit is 100 requests per 10 seconds per workspace. Requests over the limit return `429` (`RateLimitError`); the client retries them as described under [Retries](#retries).

## Async usage

`AsyncClient` exposes the same resources and method signatures as `Client`. Every non-page method returns an awaitable, and list methods return an `AsyncList`. Close the client with `async with` or `await client.aclose()`.

```python
import asyncio
import os

from gist_api import AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        contact = await client.contacts.create(email="ada@example.com", name="Ada Lovelace")
        print(contact["id"])  # 42

        page = await client.contacts.list(per_page=50)
        async for record in page:
            print(record["email"])


asyncio.run(main())
```

For awaitable page traversal use `await page.next_page()` and `async for` over `page.auto_paging_iter()`. See [Async pagination example](#async-pagination-example) and [Async search example](#async-search-example). An `AsyncClient` is safe for concurrent independent tasks on one event loop; create one client per event loop and close it after all tasks finish. Tokens and configuration are isolated per client instance.

## Lifecycle

Use `Client` as a context manager (`with Client(...) as client:`) or call `client.close()` when finished. `AsyncClient` supports `async with` and `await client.aclose()`. Both hold an underlying `httpx` client and must be closed deterministically; requesting through a closed client raises `RuntimeError`. Resource readers are built once and return the same object on each access (`client.contacts is client.contacts`). `client.contact_notes` and `client.company_notes` are separate instances of the same note resource class bound to the contacts and companies paths.

## Thread safety

One open `Client` can be shared across threads: resources hold no per-request mutable state and each request is independent. One `AsyncClient` can be shared by concurrent independent tasks on a single event loop. Do not share an `AsyncClient` across event loops; create a separate client per loop. Tokens and configuration are isolated per client instance.

## Contacts

```python
# List contacts (query params include page, per_page, order, order_by and the
# contacts filters from the API reference)
contacts = client.contacts.list(per_page=50, page=1)
for contact in contacts:
    print(contact["email"])

# Find by id, email or user_id
client.contacts.find(42)
client.contacts.find_by(email="ada@example.com")
client.contacts.find_by(user_id="user-123")

# Create or update (upsert) by id, email or user_id
client.contacts.create(email="ada@example.com", name="Ada Lovelace")
client.contacts.create(id=42, name="Ada Byron")
client.contacts.create(user_id="user-123", email="ada@example.com")

# Delete by id, email or user_id
# Deletions run asynchronously: find can still return the contact for a few seconds
client.contacts.delete(42)
client.contacts.delete_by(email="ada@example.com")
client.contacts.delete_by(user_id="user-123")

# Batch import and check its status
batch = client.contacts.batch_create(
    contacts=[{"email": "ada@example.com"}, {"email": "grace@example.com"}]
)
client.contacts.batch_status(batch["batch_id"])
```

`contacts.find_by` and `contacts.delete_by` use keyword-only `email` or `user_id` arguments and require exactly one non-blank identifier; zero, two or a blank value raises `ValueError`. A null, blank, `.` or `..` positional ID raises `ValueError` before any request. `contacts.create` upserts by `id`, then `user_id`, then `email`; an email-only contact creates a lead while a `user_id` creates a user. `contacts.batch_create` requires a `contacts` array (non-array raises `TypeError` before I/O); the server queues the import and returns `batch_id`. `contacts.batch_status` returns the whole body unchanged, including import `errors`, because it has no expected marker.

`contacts.list(email=...)` and `contacts.list(user_id=...)` fall into the server's single-contact branch and produce an empty page because there is no `contacts` array; use `contacts.find_by` instead.

Companies a contact belongs to:

```python
# List the companies a contact belongs to
client.contacts.companies(42)
# Add a company by id (or external_id)
client.contacts.add_company(42, id=7)
client.contacts.add_company(42, external_id="acme-1")
# Remove a company from a contact
client.contacts.remove_company(42, 7)
```

## Conversations

```python
# List conversations (status, order, order_by, page, per_page,
# updated_since, created_since, starting_after)
client.conversations.list(status="open", per_page=20, page=1)
client.conversations.list(order="asc", order_by="updated_at", updated_since=1_700_000_000)
client.conversations.list(starting_after="opaque-cursor")

# Find, create and delete
conversation_id = 101
client.conversations.find(conversation_id)
client.conversations.create(from_={"email": "ada@example.com"}, body="Hello")
client.conversations.delete(conversation_id)

# Close, snooze and reopen a conversation
client.conversations.update(conversation_id, state="closed", teammate_id=9)
client.conversations.update(
    conversation_id, state="snoozed", snooze_until=1_800_000_000, teammate_id=9
)
client.conversations.update(conversation_id, state="open", teammate_id=9)

# Messages and replies (message_type "reply" or "note")
client.conversations.messages(conversation_id, per_page=50)
client.conversations.messages(conversation_id, with_notes=True)
client.conversations.reply(
    conversation_id,
    message_type="reply",
    from_={"type": "teammate", "teammate_id": 9},
    body="Hi Ada!",
)
client.conversations.reply(
    conversation_id,
    message_type="note",
    from_={"type": "teammate", "teammate_id": 9},
    body="Follow up next week",
)

# Assignment and priority
client.conversations.assign(conversation_id, teammate_id=9, assignee_id=9, assignee_type="teammate")
client.conversations.unassign(conversation_id, teammate_id=9)  # sends assignee_id: null
client.conversations.prioritize(conversation_id, teammate_id=9, priority="priority")

# Conversation counts
client.conversations.counts()
client.conversations.team_counts()
client.conversations.teammate_counts()

# Tag and untag a message
client.conversations.tag(conversation_id, message_id=500, tags="vip, trial")
# Conversation tags are separate from contact tags: take tag_id from the
# conversation's "tags", not from tags.list
client.conversations.untag(conversation_id, message_id=500, tag_id=12)
```

`from_` maps to the wire key `from` for `conversations.create`, `conversations.update`, `conversations.reply`, `conversations.assign`, `conversations.unassign` and `conversations.prioritize`; a literal dictionary key `"from"` is also preserved. `conversations.unassign` forces `assignee_id` to JSON `null` even if the caller supplied a value, without mutating the caller's dictionary. `conversations.untag` sends a DELETE with a JSON body and `Content-Type: application/json`. `conversations.search` requires OAuth scope or an API key; read-only API keys may call it.

### Search

`conversations.search(filter_query=None, **params)` sends `POST /conversations/search`. The JSON body always contains `filter_query`; `None` becomes `[]`. List options (`page`, `per_page`, `order`, `order_by`, `status`, `updated_since`, `created_since`, `starting_after`) go in the query string. `next_page()` and `auto_paging_iter()` re-POST the exact original body to the link's path and query; they never switch to GET. Foreign link hosts are ignored and resolved to the configured `base_url`, so the token never goes to the link host. POST search is not retried after a 503.

The first argument is `filter_query`; see the API reference for [`filter_query`](https://developers.getgist.com/api/#search-conversations).

#### Sync search example

```python
import os

from gist_api import Client

filters = [{"criteria": [{"key": "state", "operator": "=", "value": "open"}]}]
with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    results = client.conversations.search(filters, per_page=50)
    print([conversation["id"] for conversation in results])  # [1]
    following = results.next_page()
    if following is not None:
        print([conversation["id"] for conversation in following])  # [2]
```

#### Async search example

```python
import asyncio
import os

from gist_api import AsyncClient

filters = [{"criteria": [{"key": "state", "operator": "=", "value": "open"}]}]


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        results = await client.conversations.search(filters, per_page=50)
        print([conversation["id"] for conversation in results])  # [1]
        following = await results.next_page()
        if following is not None:
            print([conversation["id"] for conversation in following])  # [2]


asyncio.run(main())
```

## Events

```python
# List events; event_type: "all" includes built-in events, otherwise custom only
client.events.list(event_type="all", per_page=50)

# Track an event
client.events.track(
    event_name="Clicked Signup Button",
    email="ada@example.com",
    properties={"plan": "pro"},
)
```

`events.track` is API key only.

## Tags

```python
# List, create and rename tags
client.tags.list(per_page=50)
tag = client.tags.create(name="VIP")
client.tags.update(tag["id"], name="VIP customers")

# Tag contacts (creates the tag if needed); pass id to use an existing tag
client.tags.tag_contacts(name="VIP", contacts=[{"email": "ada@example.com"}])
client.tags.tag_contacts(name="VIP", contacts=[{"id": 42}, {"user_id": "user-123"}], id=727)

# Remove a tag from contacts
client.tags.untag_contacts(name="VIP", contacts=[{"email": "ada@example.com"}])
client.tags.untag_contacts(name="VIP", contacts=[{"id": 42}], id=727)

# Delete a tag
client.tags.delete(tag["id"])
```

`tags.create` and `tags.update` take keyword-only `name`; `tags.update` sends POST with forced `id` and `name`. `tags.tag_contacts` and `tags.untag_contacts` take keyword-only `name`, a non-empty `contacts` array of objects, and optional `id`; `untag_contacts` forces `untag: true` on string-keyed copies without mutating caller inputs. Tags list metadata is read from `page` when `pages` is absent.

## Subscription types

```python
client.subscription_types.list()
client.subscription_types.find(43)

# Subscribe or unsubscribe a contact by email, user_id or contact_id
client.subscription_types.subscribe(43, email="ada@example.com")
client.subscription_types.subscribe(43, user_id="user-123")
client.subscription_types.subscribe(43, contact_id=42)
client.subscription_types.unsubscribe(43, email="ada@example.com")
```

`subscription_types.subscribe` forces `subscribed_status: true` and `unsubscribe` forces `subscribed_status: false`. Both return the whole contact hash from the response; they have no expected marker, so HTTP 200 bodies with `errors` are returned unchanged. These operations and `subscription_types.list`/`find` are API key only.

## Segments

```python
client.segments.list(page=1, per_page=20, include_count=True)
client.segments.find(7, include_count=True)
```

## Forms

```python
client.forms.list(page=1, per_page=20)
client.forms.find(42161287)
client.forms.submissions(42161287, page=1, per_page=50, subscription_state="active")
client.forms.subscribe(
    42161287,
    fields={"name": "Ada", "email": "ada@example.com"},
)
```

`forms.find` sends `form_id` as a query parameter. `forms.subscribe` accepts a `fields` object containing at least `email` and returns the flat acknowledgement or redirect object including `confirmation_pending`; it has no expected marker so HTTP 200 error bodies are returned unchanged. Forms operations are API key only.

## Campaigns

```python
client.campaigns.list(page=1, per_page=20)
client.campaigns.find(39)
client.campaigns.subscribe(39, email="ada@example.com")
client.campaigns.subscribe(39, user_id="user-123")
client.campaigns.unsubscribe(3, email="jane@example.com")
```

`campaigns.subscribe` forces the positional `id`; `campaigns.unsubscribe` forces `id` and `unsubscribed: true`. Both return the whole response body including the `campaign` wrapper. Campaigns are API key only.

## Teams

```python
client.teams.list()
client.teams.find(814865)
```

Teams are not paginated: the page object has `pages == {}` and `has_next_page` is false. OAuth tokens with `read_teams` and API keys can read teams.

## Teammates

```python
client.teammates.list()
client.teammates.find(9539)
client.teammates.find_by(email="agent@example.com")
```

When no active teammate matches, `teammates.find` and `teammates.find_by` currently raise `gist_api.ServerError` because the API answers HTTP 500 instead of 404 (known server defect #111) until the API is fixed. The client maps the actual status: a 404 raises `NotFoundError`, while the current 500 raises `ServerError`; there is no blanket exemption for teammate errors. Teams and teammates are not paginated.

## Companies

```python
# List companies (external_id and domain aren't filters: use find_by)
client.companies.list(page=1, per_page=20)

# Find by id, external_id or domain
client.companies.find(7)
client.companies.find_by(external_id="acme-1")
client.companies.find_by(domain="acme.com")

# Create or update: matches an existing company by external_id, then domain
client.companies.create(external_id="acme-1", name="Acme", domain="acme.com")

# Update and delete
client.companies.update(7, name="Acme Inc")
client.companies.delete(7)

# List a company's contacts
client.companies.contacts(7)

# Company properties (custom fields)
client.company_properties.list()
client.company_properties.create(name="Monthly Spend", data_type="number", description="MRR in USD")
```

`companies.list` rejects `external_id` and `domain` locally with `ValueError` pointing to `companies.find_by`; `companies.find_by` requires exactly one non-blank `external_id` or `domain`. `companies.create` upserts by `external_id` then normalised domain and returns the unwrapped company; conflicting identifiers raise plain `ApiError` with status 409. `companies.delete` returns the pre-delete company. Company operations are API key only.

## Notes

```python
# Notes on a contact
client.contact_notes.list(42)

# Create a note; author_id is a teammate id
client.contact_notes.create(42, content="Called about renewal", author_id=9)

# Find, update and delete a note
client.contact_notes.find(42, 5)
client.contact_notes.update(42, 5, content="Updated note")
client.contact_notes.delete(42, 5)
```

`client.company_notes` takes a company ID the same way:

```python
client.company_notes.list(7)
client.company_notes.create(7, content="Renewal is next month", author_id=9)
client.company_notes.find(7, 3)
client.company_notes.update(7, 3, content="Renewal moved")
client.company_notes.delete(7, 3)
```

Parent IDs are positional and parent-first; errors name the parent (`contact_id` or `company_id`). Notes are API key only.

## Pipelines and stages

```python
# Pipelines
client.pipelines.list()
client.pipelines.find(3)
client.pipelines.create(
    name="Sales",
    stages=[{"name": "Lead", "probability": 10}, {"name": "Won", "probability": 100}],
)
client.pipelines.update(3, name="Sales")
# Deleting a default pipeline raises UnprocessableEntityError; a pipeline with
# deals raises plain ApiError with status 409
client.pipelines.delete(3)

# Stages belong to a pipeline
client.stages.list(3)
client.stages.find(3, 11)
client.stages.create(3, name="Demo", probability=50)
client.stages.update(3, 11, name="Demo booked")
client.stages.delete(3, 11)
```

Pipelines and stages are not paginated; list pages have empty metadata. A pipeline with deals raises `ApiError` status 409 with code `not_empty`; deleting the default pipeline or changing won/lost stage fields raises `UnprocessableEntityError`. These operations are API key only.

## Deals

```python
# List deals (external_id isn't a filter: use find_by)
client.deals.list(pipeline_id=3, status="open")

# Find by id or external_id
client.deals.find(21)
client.deals.find_by(external_id="crm-21")

# Create or update: matches an existing deal by external_id
client.deals.create(external_id="crm-21", name="Acme renewal", stage_id=11, amount=4990)

# Update and delete
client.deals.update(21, amount=5000)
client.deals.delete(21)
```

`deals.list` rejects `external_id` locally with `ValueError` pointing to `deals.find_by`; `deals.find_by` requires a non-blank `external_id`. A new deal requires `name` and `stage_id`; `amount` defaults to `0`. Updating `contact_ids` replaces the deal's linked contacts, and `custom_properties` merges with `null` deleting keys. Deals are API key only.

## Articles and collections

```python
# IDs are the slug_id from the API responses
client.articles.list(status="published")
client.articles.find("how-to-reset")
client.articles.search(search_text="refund")
client.articles.settings()

# Create, update and delete articles; parent_id is the collection's id
client.articles.create(
    parent_id="2",
    translations={
        "en": {
            "title": "Refunds",
            "description": "How refunds work",
            "html_text": "<p>...</p>",
            "status": "draft",
            "author_id": 9,
        }
    },
)
client.articles.update(
    "how-to-reset",
    translations={
        "en": {
            "title": "Refund policy",
            "html_text": "<p>...</p>",
            "status": "published",
            "author_id": 9,
        }
    },
)
client.articles.delete("how-to-reset")  # removes every translation; returns {"message": ...}

# Collections
client.collections.list()
client.collections.find("getting-started")
client.collections.create(
    translations={
        "en": {
            "name": "Billing",
            "description": "Billing help",
            "icon": "credit-card",
        }
    },
    parent_collection_id="getting-started",
)
# collections.update currently returns HTTP 500 from the API (fixed server-side separately)
client.collections.update(
    "getting-started",
    translations={"en": {"name": "Getting started", "description": "Start here", "icon": "book"}},
)
client.collections.delete("getting-started")  # returns {"message": ...}
```

Until the API is fixed:

- The page links of `articles.search` drop `search_text` and other unlisted filters, so `next_page()` and `auto_paging_iter()` return unfiltered results. To work around it, pass page=N explicitly on each `articles.search` call with the original `search_text`.
- `collections.update` currently returns HTTP 500 on `PATCH /collections/:id` (external-api #97); the smoke script skips it until fixed.

Article and collection IDs are `slug_id` strings; `parent_id` and `secondary_ids` on articles and `parent_collection_id` on collections are collection IDs. Article translations require `title`, `html_text`, `author_id` and default to `status="draft"`; collection translations are locale maps with `name`, `description` and `icon`. `articles.search` uses `GET /articles/search` with `language` (not `locale`) and returns only published articles. Deleting articles or collections returns the whole `{"message": ...}` body. Create/update validation failures sometimes arrive as HTTP 200 with `errors` and raise `UnprocessableEntityError` retaining status 200. Content resources are API key only.

## Article redirects

```python
# List redirects (filters: locale, q, page, per_page up to 100)
redirects = client.article_redirects.list(locale="en", q="old", page=1, per_page=25)
for redirect in redirects:
    print(redirect["from_url"])

# Find, create, update and delete
client.article_redirects.find(8)
client.article_redirects.create(
    from_url="/article/42-old.md?ref=email",
    locale="en",
    target_type="article",
    target_id=71,
    anchor="#tags",
)
# PATCH replaces the destination; omitting anchor clears it
client.article_redirects.update(8, target_type="collection", target_id=99)
client.article_redirects.delete(8)  # => {"id": 8, "deleted": True}
```

Article redirects require a workspace API key; OAuth tokens are rejected. Read-only keys can list and find redirects but cannot create, update or delete them. `update` accepts only destination fields (`target_type`, `target_id`, `anchor`), and `delete` returns the whole `{"id", "deleted"}` body rather than a wrapped redirect.

## Collection and help center contents

```python
# Read collection contents and the Help Center home page
page = client.collections.contents("42", language="en", page=1, per_page=50)
for item in page:
    print(item["position"], item["type"], item["id"])
client.help_center.contents(language="en")

# Updates send only a JSON object with one of order, move or remove
client.collections.update_contents(
    "42", move=["article_7", {"type": "collection", "id": 8}], position=1
)
client.collections.update_contents("42", order=["article_7", "collection_8"])
client.collections.update_contents("42", remove=["collection_8"])
client.help_center.update_contents(order=["collection_42", "collection_57"])
client.help_center.update_contents(remove=["collection_57"])
```

Collection and Help Center contents require a workspace API key; OAuth tokens are rejected. Read-only keys can read contents but cannot update them. Reads return `items` and a `page` metadata object, and page links preserve `language`, `page` and `per_page`. Updates accept exactly one of `order`, `move` or `remove`; `position` is allowed only with `move`; entries are `article_N`/`collection_N` strings or `{"type": "article" | "collection", "id": N}` objects and are sent unchanged. Home accepts collections only. Updates return the whole `{"success": True}` body or raise `UnprocessableEntityError` with the flat API message for invalid combinations.

## Tickets

```python
# Ticket definitions (single page; archived=True selects archived types)
client.ticket_types.list()
client.ticket_types.list(archived=True)
client.ticket_types.find(7)
client.ticket_types.find(7, archived=True)
client.ticket_states.list()  # includes archived states

# List and find tickets (kind: "customer" or "internal")
tickets = client.tickets.list(
    kind="internal", page=1, per_page=50, order_by="updated_at", order="desc"
)
for ticket in tickets:
    print(ticket["title"])
client.tickets.find(7)

# Follow an opaque cursor (including ascending updated_at cursors with a .bound suffix)
first = client.tickets.list(kind="internal", order_by="updated_at", order="asc", per_page=50)
cursor = first.pages.get("starting_after")
if cursor:
    client.tickets.list(
        kind="internal",
        order_by="updated_at",
        order="asc",
        per_page=50,
        starting_after=cursor,
    )

# Create, convert and update tickets (JSON only, unwrap the ticket envelope)
client.tickets.create(
    ticket_type_id=9,
    title="Refund",
    contact={"email": "ada@example.com"},
    message={"body": "I was charged twice", "from": {"type": "contact"}},
)
client.conversations.convert_to_ticket(42, ticket_type_id=9, title="Charged twice")
client.tickets.update(7, title="Recount", skip_notifications=False)

import time

# Read private notes on an internal ticket (read_tickets or read-only key)
notes = client.tickets.messages(7, page=1, per_page=50, order_by="created_at", order="desc")
for note in notes:
    print(note["author"]["type"], note["body"])
notes.next_page()

# Add a private note (actor required; replies are rejected; never posts to the conversation)
client.tickets.add_note(7, teammate_id=5, body="Stock checked", message_type="note")
client.tickets.add_note(7, from_={"type": "bot"}, body="Automated stock check")

# Assign to a teammate or team, or clear the assignment with None
client.tickets.assign(7, assignee_id=5, from_={"type": "bot"})
client.tickets.assign(7, assignee_id=9, assignee_type="team")
client.tickets.assign(7, assignee_id=None)

# Change state; snoozing needs a future Unix timestamp
client.tickets.change_status(
    7, state="snoozed", snooze_until=int(time.time()) + 3600, email="ada@example.com"
)
client.tickets.change_status(7, state="closed", from_={"type": "bot"})

# Link or unlink an inbox conversation (conversation_id goes in the JSON body; unlink never uses the query)
client.tickets.link(7, conversation_id=42, from_={"type": "bot"})
client.tickets.unlink(7, conversation_id=42, teammate_id=5)

# Share a separate pre-linked ticket (actor optional; {} is sent when attrs are omitted)
client.tickets.share(8)

# Delete another ticket and return the deleted ticket (actor optional; omitted attrs send no body)
client.tickets.delete(9)
```

`ticket_types.list`, `ticket_types.find`, `ticket_states.list`, `tickets.list`, `tickets.search`, `tickets.find` and `tickets.messages` require the `read_tickets` OAuth scope or a workspace API key; the read-only guard permits their GET routes and `tickets.search`, and read-only keys may list private notes. When tickets are unavailable for the workspace every ticket route returns `404` (`NotFoundError`). `ticket_types` and `ticket_states` are single-page lists with no `pages` metadata, and `ticket_states.list` includes archived states. `archived=True` selects archived ticket types only; the default lists active types. `tickets.list` returns a `List` (or `AsyncList`); an empty result comes back as `{"tickets": {}}` and an empty list, `per_page` defaults to 50 and is capped at 150, `sort` or `order_by` accepts `updated_at` or `created_at`, and `order` accepts `asc` or `desc`. Cursor pages return `pages["starting_after"]` and `pages["next"]`; `next_page()` and `auto_paging_iter()` follow `pages["next"]`, preserving opaque cursor suffixes (including `.bound`) and filters. `tickets.search` is documented under [Ticket search](#ticket-search). Private notes, assignment and status are documented under [Ticket private activity](#ticket-private-activity). Linking, sharing and deletion are documented under [Ticket link, share and delete](#ticket-link-share-and-delete).

### Ticket search

`tickets.search(filter_query=None, **params)` sends `POST /tickets/search`. The JSON body always contains `filter_query`; `None` becomes `[]`. Paging (`page`, `per_page` up to 150, `order`, `order_by`, `starting_after`) and time filters (`created_since`, `updated_since` in Unix seconds) go in the query string. `next_page()` and `auto_paging_iter()` re-POST the exact original body snapshot to the link's path and query; they never switch to GET, preserve opaque cursor suffixes (including `.bound`) and query filters, and stop at an empty `{"tickets": {}}` response or a repeated next link. POST search is not retried after a 503.

#### Sync ticket search example

```python
import os

from gist_api import Client

filters = [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}]
with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    results = client.tickets.search(filters, per_page=50)
    print([ticket["id"] for ticket in results])  # [1]
    following = results.next_page()
    if following is not None:
        print([ticket["id"] for ticket in following])  # [2]
```

#### Async ticket search example

```python
import asyncio
import os

from gist_api import AsyncClient

filters = [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}]


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        results = await client.tickets.search(filters, per_page=50)
        print([ticket["id"] for ticket in results])  # [1]
        following = await results.next_page()
        if following is not None:
            print([ticket["id"] for ticket in following])  # [2]


asyncio.run(main())
```

### Ticket writes

`tickets.create(attrs)` posts `POST /tickets`, `conversations.convert_to_ticket(conversation_id, attrs)` posts `POST /conversations/{conversation_id}/convert` and `tickets.update(id, attrs)` patches `PATCH /tickets/{id}`. All send JSON only and unwrap the `ticket` envelope (`201` for create and conversion, `200` for update). They require the `write_tickets` OAuth scope or a full workspace API key, and customer `tickets.create` and `conversations.convert_to_ticket` also require `write_conversations`; read-only keys raise `PermissionError` (`403`). `tickets.create` takes an active `ticket_type_id`, a title and a `contact` with exactly one of `id`, `user_id` or `email`. Customer tickets take a `message` with `body` and a `from` object; internal tickets instead take `conversation_id`, `team_assigned_id` and `teammate_assigned_id`. Omitting `team_assigned_id` uses the ticket type's default team while explicit `None` keeps no team. Actors accept `teammate_id`, `email` or a `from` object; in Python keyword `from_=` maps to wire key `from`, while a literal `from` dictionary key is preserved. `tickets.update` passes nested `fields` values such as `None`, numbers and booleans and explicit `False` `skip_notifications` unchanged; the API rejects `contact`, `message` and assignment keys on update and conversion with `422`. Conversion prefills omitted attributes from the conversation while explicit `None` clears a prefill. A duplicate conversion raises plain `ApiError` with status `409`, message `HTTP 409` and the existing ticket in `json.loads(error.body)["ticket"]`; the SDK never turns it into a retry or creates a second ticket. Writes are never retried after an uncertain delivery, read timeout, reset or `5xx`; validation failures raise `UnprocessableEntityError`, read-only or missing-scope calls raise `PermissionError`, and unavailable tickets or types return `NotFoundError`. The SDK adds no business validation beyond local ID and argument checks.

#### Sync ticket write example

```python
import json
import os

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    customer = client.tickets.create(
        ticket_type_id=9,
        title="Refund",
        contact={"email": "ada@example.com"},
        message={"body": "I was charged twice", "from": {"type": "contact"}},
        teammate_id=5,
        skip_notifications=False,
    )
    print(customer["id"])  # 7

    internal = client.tickets.create(
        ticket_type_id=10,
        title="Stock",
        contact={"id": 42},
        team_assigned_id=None,
        from_={"type": "bot"},
    )
    print(internal["team_assigned_id"])  # None

    converted = client.conversations.convert_to_ticket(42, ticket_type_id=9, title="Charged twice")
    print(converted["id"])  # 8

    updated = client.tickets.update(
        7,
        title="Recount",
        fields={"14": "Billing", "17": False},
        skip_notifications=False,
    )
    print(updated["title"])  # Recount

    try:
        client.conversations.convert_to_ticket(42, ticket_type_id=9)
    except ApiError as error:
        print(error.status, json.loads(error.body)["ticket"]["id"])  # 409 8
```

#### Async ticket write example

```python
import asyncio
import json
import os

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        customer = await client.tickets.create(
            ticket_type_id=9,
            title="Refund",
            contact={"email": "ada@example.com"},
            message={"body": "I was charged twice", "from": {"type": "contact"}},
            teammate_id=5,
            skip_notifications=False,
        )
        print(customer["id"])  # 7

        internal = await client.tickets.create(
            ticket_type_id=10,
            title="Stock",
            contact={"id": 42},
            team_assigned_id=None,
            from_={"type": "bot"},
        )
        print(internal["team_assigned_id"])  # None

        converted = await client.conversations.convert_to_ticket(
            42, ticket_type_id=9, title="Charged twice"
        )
        print(converted["id"])  # 8

        updated = await client.tickets.update(
            7,
            title="Recount",
            fields={"14": "Billing", "17": False},
            skip_notifications=False,
        )
        print(updated["title"])  # Recount

        try:
            await client.conversations.convert_to_ticket(42, ticket_type_id=9)
        except ApiError as error:
            print(error.status, json.loads(error.body)["ticket"]["id"])  # 409 8


asyncio.run(main())
```

### Ticket private activity

`tickets.messages(ticket_id, **filters)` sends `GET /tickets/{ticket_id}/messages` and returns a `List` (or `AsyncList`) of private notes. It accepts paging filters (`page`, `per_page` up to 150, `order_by` or `sort` for `created_at` or `updated_at`, `order` `asc` or `desc`, and opaque `starting_after`). Empty results return `{"messages": [], "pages": {}}` and an empty page; `next_page()` and `auto_paging_iter()` follow `pages["next"]` via GET, preserving query filters and opaque cursor suffixes (including `.bound`).

`tickets.add_note(ticket_id, attrs)` posts `POST /tickets/{ticket_id}/messages` and unwraps the `message` envelope; `tickets.assign(ticket_id, attrs)` patches `PATCH /tickets/{ticket_id}/assign` and `tickets.change_status(ticket_id, attrs)` patches `PATCH /tickets/{ticket_id}/status`, both unwrapping the `ticket` envelope. They require the `write_tickets` OAuth scope or a full workspace API key, and read-only keys raise `PermissionError` (`403`). `tickets.add_note` requires an actor (`teammate_id`, `email`, or `from_` mapped to `from` with bot/teammate identity) and a `body`; `message_type` defaults to `"note"` and any other value (including `"reply"`) is rejected by the API with `422` code `internal_ticket_notes_only`; the SDK never posts to the conversation. `tickets.assign` takes `assignee_id` (`None` clears teammate and team assignment), optional `assignee_type` (`"team"` for a team) and optional actor fields. `tickets.change_status` requires `state` (`"open"`, `"closed"` or `"snoozed"`) and a future Unix timestamp `snooze_until` when snoozed, preserving `snoozed_until`. These routes act on internal tickets only; a customer ticket raises `UnprocessableEntityError` (`422`, `use_conversation`) and the SDK makes no conversation request. Writes are never retried after an uncertain delivery, read timeout, reset or `5xx`, while `429` and GET transient failures follow [Retries](#retries). Invalid `ticket_id` values and non-mapping attributes fail locally before any request.

#### Sync ticket private activity example

```python
import os
import time

from gist_api import Client, UnprocessableEntityError

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    notes = client.tickets.messages(7, page=2, per_page=50, order_by="created_at", order="desc")
    print([note["id"] for note in notes])  # [21]

    note = client.tickets.add_note(7, teammate_id=5, body="Stock checked", message_type="note")
    print(note["id"], note["author"]["type"])  # 21 teammate

    assigned = client.tickets.assign(7, assignee_id=9, assignee_type="team")
    print(assigned["team_assigned_id"])  # 9
    assigned = client.tickets.assign(7, assignee_id=None)
    print(assigned["team_assigned_id"])  # None

    snoozed = client.tickets.change_status(
        7, state="snoozed", snooze_until=int(time.time()) + 3600, email="ada@example.com"
    )
    print(snoozed["snoozed_until"])  # Unix timestamp one hour from now

    try:
        client.tickets.change_status(8, state="closed", teammate_id=5)
    except UnprocessableEntityError as error:
        print(error.status, error.code)  # 422 use_conversation
```

#### Async ticket private activity example

```python
import asyncio
import os
import time

from gist_api import AsyncClient, UnprocessableEntityError


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        notes = await client.tickets.messages(
            7, page=2, per_page=50, order_by="created_at", order="desc"
        )
        print([note["id"] for note in notes])  # [21]

        note = await client.tickets.add_note(
            7, teammate_id=5, body="Stock checked", message_type="note"
        )
        print(note["id"], note["author"]["type"])  # 21 teammate

        assigned = await client.tickets.assign(7, assignee_id=9, assignee_type="team")
        print(assigned["team_assigned_id"])  # 9
        assigned = await client.tickets.assign(7, assignee_id=None)
        print(assigned["team_assigned_id"])  # None

        snoozed = await client.tickets.change_status(
            7, state="snoozed", snooze_until=int(time.time()) + 3600, email="ada@example.com"
        )
        print(snoozed["snoozed_until"])  # Unix timestamp one hour from now

        try:
            await client.tickets.change_status(8, state="closed", teammate_id=5)
        except UnprocessableEntityError as error:
            print(error.status, error.code)  # 422 use_conversation


asyncio.run(main())
```

### Ticket link, share and delete

`tickets.link(ticket_id, attrs)` posts `POST /tickets/{ticket_id}/link`, `tickets.unlink(ticket_id, attrs)` sends `DELETE /tickets/{ticket_id}/link` with a JSON body (never the query string), `tickets.share(ticket_id, attrs=None)` posts `POST /tickets/{ticket_id}/share` and sends `{}` when attrs are omitted, and `tickets.delete(id, attrs=None)` sends `DELETE /tickets/{id}` with no body or `Content-Type` when attrs are omitted and a JSON body when actor attrs are given. All four unwrap the `ticket` envelope from HTTP `200`, including the deleted record returned by `tickets.delete`, require the `write_tickets` OAuth scope or a full workspace API key, and read-only keys raise `PermissionError` (`403`). They act on internal tickets only: a customer ticket raises `UnprocessableEntityError` (`422`, `use_conversation`). `tickets.link` and `tickets.unlink` require `conversation_id` in the JSON body, and the server's refusals surface as typed errors such as `422` `other_contact` on `tickets.link`, `422` `shared` on `tickets.unlink` and `422` `already_shared` on `tickets.share`; unavailable tickets return `NotFoundError` (`404`). Optional actor fields (`teammate_id`, `email`, or `from_` mapped to wire `from` with bot or teammate identity) are passed through unchanged on all four, and the SDK adds no business validation. Writes are never retried after an uncertain delivery, read timeout, reset or `5xx`, while `429` follows [Retries](#retries). Invalid `ticket_id` or `id` values and non-mapping attributes fail locally before any request.

#### Sync ticket link, share and delete example

```python
import os

from gist_api import Client, UnprocessableEntityError

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    linked = client.tickets.link(7, conversation_id=42, from_={"type": "bot"})
    print(linked["linked_conversation_id"])  # 42

    # conversation_id always travels in the DELETE JSON body, never the query string
    unlinked = client.tickets.unlink(7, conversation_id=42, teammate_id=5)
    print(unlinked["linked_conversation_id"])  # None

    # Ticket 8 is a separate pre-linked ticket; share sends {} when attrs are omitted
    shared = client.tickets.share(8)
    print(shared["shared"])  # True

    # Ticket 9 is distinct from the ticket shared above; omitted attrs send no body or Content-Type
    deleted = client.tickets.delete(9)
    print(deleted["id"])  # 9

    try:
        client.tickets.link(10, conversation_id=43)  # a conversation with a different contact
    except UnprocessableEntityError as error:
        print(error.status, error.code)  # 422 other_contact
```

#### Async ticket link, share and delete example

```python
import asyncio
import os

from gist_api import AsyncClient, UnprocessableEntityError


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        linked = await client.tickets.link(7, conversation_id=42, from_={"type": "bot"})
        print(linked["linked_conversation_id"])  # 42

        # conversation_id always travels in the DELETE JSON body, never the query string
        unlinked = await client.tickets.unlink(7, conversation_id=42, teammate_id=5)
        print(unlinked["linked_conversation_id"])  # None

        # Ticket 8 is a separate pre-linked ticket; share sends {} when attrs are omitted
        shared = await client.tickets.share(8)
        print(shared["shared"])  # True

        # Ticket 9 is distinct from the ticket shared above; omitted attrs send no body or Content-Type
        deleted = await client.tickets.delete(9)
        print(deleted["id"])  # 9

        try:
            await client.tickets.link(
                10, conversation_id=43
            )  # a conversation with a different contact
        except UnprocessableEntityError as error:
            print(error.status, error.code)  # 422 other_contact


asyncio.run(main())
```

## Ideas

```python
from gist_api import ApiError

# List ideas with q and status filters (page/per_page default 1/50, max 60)
ideas = client.ideas.list(q="export report", status="open", page=1, per_page=20)
for idea in ideas:
    print(idea["id"], idea["status"])

# Find an idea by idea ID; linked post IDs are separate
client.ideas.find(42)

# Create and edit flat title/description attributes. Explicit None clears the
# description; omitting description preserves the existing one.
client.ideas.create(title="Export reports as CSV", description="Download the filtered report.")
client.ideas.update(42, description=None)
client.ideas.update(42, title="Export filtered reports as CSV")

# Preview a status change, show the proposal and apply only the returned review
# after explicit confirmation; never print or hardcode the review token.
preview = client.ideas.status_preview(42, status="in_progress", update_both=False)
print("Proposed change:")
print("  idea:", preview["idea"], "->", preview["next_idea"])
print("  post:", preview["post"], "->", preview["next_post"])
print("  post state:", preview["state"])
print("  live title:", preview["live_title"])
print("  notification:", preview["notification"])
print("  can update both:", preview["can_update_both"])
if input("Apply this status change? [y/N]: ").strip().lower() in {"y", "yes"}:
    try:
        changed = client.ideas.change_status(
            42, status="in_progress", update_both=False, review=preview["review"]
        )
        print(changed["status"])
    except ApiError as error:
        if error.status == 409:
            print("Review is stale (409); stop and preview again for new approval.")
        else:
            raise
else:
    print("Declined; no change submitted.")
```

`ideas.list(q=..., status=..., page=..., per_page=...)` sends `GET /ideas` and returns a `List` (or `AsyncList`) with `pages` metadata; only `q` and `status` filters are accepted, `next_page()` and `auto_paging_iter()` retain those filters in page links, and a blank ideas page has no next page. `ideas.find(id)` sends `GET /ideas/{id}` and unwraps the `idea` envelope. `ideas.create(attrs)` sends `POST /ideas` and `ideas.update(id, attrs)` sends `PATCH /ideas/{id}`; both send flat JSON bodies containing only `title` and/or `description` (no wrapper or query parameters), unwrap the `idea` envelope and never publish a post. Explicit `description=None` clears a description while omitting the key preserves it; unknown fields, nested values and status fields are passed through for the server to reject with `422`. Idea IDs and timestamps are server-read-only, and a linked post ID is not an idea ID. `ideas.status_preview(id, attrs)` sends one `POST /ideas/{id}/status_preview` request with `status` and optional `update_both` (no post `version`), returns the unwrapped `preview` and never writes. `ideas.change_status(id, attrs)` sends `POST /ideas/{id}/change_status` with `status`, optional `update_both` and the caller's explicit nonblank `review` from that preview, and unwraps the updated `idea`; explicit `update_both=False` is preserved and must match the preview. A stale or mismatched review or an invalid `update_both=True` raises plain `ApiError` with status `409`, code `not_valid` and message `Feedback changed or already exists`; the SDK never refreshes a review, invents approval, resubmits a change or retries it. Ideas require OAuth scope `read_ideas` for `list`/`find`, `write_ideas` for `create`/`update` and `publish_feedback` for `status_preview`/`change_status`, or a workspace API key; read-only keys may read but raise `PermissionError` (`403`) on writes. Hidden or unavailable workspaces return `NotFoundError` (`404`); validation failures raise `UnprocessableEntityError` (`422`, code `invalid_record`, message `Invalid Feedback parameters`). Writes are never retried after an uncertain delivery, read timeout, reset or `5xx`; `429` and transient GET failures follow [Retries](#retries). Invalid idea IDs and non-mapping attributes fail locally with `ValueError` or `TypeError` before any request.

### Sync ideas review example

```python
import os

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    preview = client.ideas.status_preview(42, status="planned", update_both=False)
    print("Proposed change:")
    print("  idea:", preview["idea"], "->", preview["next_idea"])
    print("  post:", preview["post"], "->", preview["next_post"])
    print("  post state:", preview["state"])
    print("  live title:", preview["live_title"])
    print("  notification:", preview["notification"])
    print("  can update both:", preview["can_update_both"])

    answer = input("Apply this status change? [y/N]: ").strip().lower()
    if answer in {"y", "yes"}:
        try:
            changed = client.ideas.change_status(
                42, status="planned", update_both=False, review=preview["review"]
            )
            print(changed["status"])
        except ApiError as error:
            if error.status == 409:
                print("Review is stale (409); stop and preview again for new approval.")
            else:
                raise
    else:
        print("Declined; no change submitted.")
```

### Async ideas review example

```python
import asyncio
import os

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        preview = await client.ideas.status_preview(42, status="planned", update_both=False)
        print("Proposed change:")
        print("  idea:", preview["idea"], "->", preview["next_idea"])
        print("  post:", preview["post"], "->", preview["next_post"])
        print("  post state:", preview["state"])
        print("  live title:", preview["live_title"])
        print("  notification:", preview["notification"])
        print("  can update both:", preview["can_update_both"])

        answer = input("Apply this status change? [y/N]: ").strip().lower()
        if answer in {"y", "yes"}:
            try:
                changed = await client.ideas.change_status(
                    42, status="planned", update_both=False, review=preview["review"]
                )
                print(changed["status"])
            except ApiError as error:
                if error.status == 409:
                    print("Review is stale (409); stop and preview again for new approval.")
                else:
                    raise
        else:
            print("Declined; no change submitted.")


asyncio.run(main())
```

## Idea issues

`idea_issues.list(idea_id)` sends `GET /ideas/{idea_id}/issues`, `idea_issues.search(idea_id, attrs)` sends `POST /ideas/{idea_id}/issues/search`, `idea_issues.create(idea_id, attrs)` sends `POST /ideas/{idea_id}/issues`, `idea_issues.update(idea_id, issue_id, attrs)` sends `PATCH /ideas/{idea_id}/issues/{issue_id}`, `idea_issues.refresh(idea_id, issue_id)` sends `POST /ideas/{idea_id}/issues/{issue_id}/refresh`, `idea_issues.status_event(idea_id, issue_id, attrs)` sends `POST /ideas/{idea_id}/issues/{issue_id}/status`, and `idea_issues.unlink(idea_id, issue_id, attrs)` sends `DELETE /ideas/{idea_id}/issues/{issue_id}`. All seven use the Gist link ID for `issue_id`, validate and percent-encode both IDs once, and return the complete decoded response as a plain dictionary (not a `List` and not an unwrapped envelope). `list`, `search`, `create`, `update`, `refresh` and `unlink` validate the `issues` marker and preserve `providers`, `github_destination`, `jira_destination` and unknown top-level keys alongside `issues`; `status_event` validates the `accepted` marker. A 200 body with `errors` but no marker raises `UnprocessableEntityError`. There is no paging or `next_page`. `idea_issues.search` requires `provider` and `query`, is a read-only POST allowlisted for read-only keys and never paginates. `idea_issues.create` is one POST used either to link an existing issue or to create a new one: link with `identifier`, and for Jira or external providers also pass explicit `confirm=True` and the current revision (`jira_revision` or `provider_revision`); create with `title`, the caller's own `request_id` and explicit `confirm=True` plus provider-specific destination or repository fields. `provider` defaults to Linear when omitted; Linear creation accepts `destination` and `projects_developer_app_id`, existing GitHub links accept `github_revision` when supplied, GitHub creation uses the strings from the `github_destination` returned by `idea_issues.list` (`repository`, `repository_id`, `visibility`), skipping creation when no GitHub destination is available, Jira creation takes `jira_revision` and a flat `fields` map of scalar strings or numbers (and requires `create_enabled`), and external providers take `provider_revision`. Only pass caller-approved `confirm=True`, `request_id`, revisions and destinations: the SDK never invents approval, request IDs, confirmations or destinations.

`idea_issues.update` sends exactly `sync` (strict JSON boolean; explicit `False` is preserved) and `confirm=True` and never infers or changes sync. `idea_issues.refresh` takes no attributes and sends a bodyless `POST` with no `Content-Type`. `idea_issues.unlink` sends `confirm=True` in the DELETE JSON body, never the query string, and does not infer confirmation. `idea_issues.status_event` sends caller-owned `delivery_id` (UUID string), integer Unix `timestamp` seconds within 300 seconds of server time, `external_id` and `state_type`; repeat a duplicate completed delivery with the same `delivery_id` and `timestamp` and it returns the complete accepted object including `accepted: True`. `idea_issues.list` and `idea_issues.search` require OAuth scope `read_ideas` or a workspace API key (read-only keys may list and search); `idea_issues.create`, `idea_issues.refresh` and `idea_issues.unlink` require `write_ideas` or a full workspace API key; `idea_issues.update` requires `publish_feedback` or a full workspace API key; controlling links (`sync: True`) additionally require `publish_feedback` for `refresh`, `status_event` and `unlink`. `idea_issues.status_event` requires a separate provider OAuth client authenticated with the linked external provider application's Gist OAuth grant; workspace API keys (including full keys) and other OAuth applications raise `PermissionError` (`403`). Hidden or unavailable workspaces, ideas, links or providers raise `NotFoundError` (`404`, message `Couldn't find Idea_issue`); validation failures raise `UnprocessableEntityError` (`422`, `invalid_record`, `Invalid Feedback parameters`); stale revisions, changed destinations or connections, outdated link snapshots and reused request IDs with different payloads raise plain `ApiError` (`409`, `not_valid`, message `Check the linked issues and request ID`); provider failures raise `ServerError` (`503`, `service_unavailable`). GET list follows the GET retry rules, while writes and search are never replayed after an uncertain delivery, read timeout, reset or `5xx`; `429` follows [Retries](#retries). The SDK applies no local business validation to `sync`, `confirm`, event UUIDs, timestamps or state types. Invalid `idea_id`/`issue_id` values and non-mapping attributes fail locally with `ValueError` or `TypeError` before any request.

Choose one linking or creation example for your provider. Replace the sample IDs, destinations and revisions with current values. Each new issue needs its own request ID.

### Sync idea issues example

```python
import os
import time
import uuid

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    # List linked issues; returns the whole response with providers and destinations
    issues = client.idea_issues.list(42)
    for issue in issues["issues"]:
        print(issue["provider"], issue["identifier"], issue["state"])
    print("providers:", [provider["provider"] for provider in issues.get("providers", [])])
    print("github:", (issues.get("github_destination") or {}).get("repository"))
    print("jira:", (issues.get("jira_destination") or {}).get("revision"))

    # Search one external provider (read-only keys may call this POST; there is no paging)
    matches = client.idea_issues.search(42, provider="app-27", query="Export report")
    print("matches:", [issue["external_id"] for issue in matches["issues"]])

    # Link an existing Linear issue; Linear and GitHub links need no confirm
    linked = client.idea_issues.create(42, identifier="ENG-7")
    print("linked:", linked["issues"][0]["identifier"])

    # Create a Linear issue using only caller-approved confirmation, request ID and destination
    client.idea_issues.create(
        42,
        title="Export reports",
        request_id="create-1",
        confirm=True,
        destination="linear-destination-v1",
        projects_developer_app_id=9,
    )

    # GitHub creation uses github_destination from idea_issues.list; skip when unavailable
    github_destination = issues.get("github_destination")
    if github_destination:
        client.idea_issues.create(
            42,
            provider="github",
            title="Export reports",
            request_id="gh-1",
            confirm=True,
            repository=github_destination["repository"],
            repository_id=github_destination["repository_id"],
            visibility=github_destination["visibility"],
        )
    else:
        print("GitHub destination unavailable; skipping GitHub creation.")

    # Jira links and creation require explicit confirm and current revision;
    # fields keep scalar string and number values
    client.idea_issues.create(
        42, provider="jira", identifier="ENG-7", jira_revision="jira-r1", confirm=True
    )
    client.idea_issues.create(
        42,
        provider="jira",
        title="Export reports",
        request_id="jira-1",
        confirm=True,
        jira_revision="jira-r1",
        fields={"priority": "3", "customfield_1": 2.5},
    )

    # External providers link or create with the current provider_revision
    client.idea_issues.create(
        42, provider="app-27", provider_revision="r1", identifier="stable-id", confirm=True
    )
    client.idea_issues.create(
        42,
        provider="app-27",
        provider_revision="r1",
        title="Export reports",
        request_id="app-1",
        confirm=True,
    )

    # Sync control: PATCH with sync and explicit confirmation; returns the whole updated list
    updated = client.idea_issues.update(42, 7, sync=False, confirm=True)
    print(
        "updated providers:",
        [provider["provider"] for provider in updated.get("providers", [])],
    )
    client.idea_issues.update(42, 7, sync=True, confirm=True)

    # Refresh a link from its provider (takes no attributes and sends no body)
    refreshed = client.idea_issues.refresh(42, 7)
    print("refreshed:", [issue["identifier"] for issue in refreshed["issues"]])

    # Unlink with explicit confirmation in the DELETE JSON body
    remaining = client.idea_issues.unlink(42, 7, confirm=True)
    print("remaining:", [issue["identifier"] for issue in remaining["issues"]])

    # Link 8 belongs to the external provider. Use its application's OAuth grant.
    # Reuse the same caller-owned delivery_id and timestamp when repeating a delivery.
    with Client(access_token=os.environ["GIST_PROVIDER_OAUTH_TOKEN"]) as provider_client:
        accepted = provider_client.idea_issues.status_event(
            42,
            8,
            delivery_id=str(uuid.uuid4()),
            timestamp=int(time.time()),
            external_id="ext-7",
            state_type="completed",
        )
    print("accepted:", accepted["accepted"])

    try:
        # A stale revision or reused request_id returns 409; the SDK does not retry or re-confirm
        client.idea_issues.create(
            42,
            provider="jira",
            title="Export reports",
            request_id="jira-2",
            confirm=True,
            jira_revision="jira-stale",
            fields={},
        )
    except ApiError as error:
        if error.status == 409:
            print("conflict:", error.code)
        else:
            raise
```

### Async idea issues example

```python
import asyncio
import os
import time
import uuid

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        # List linked issues; returns the whole response with providers and destinations
        issues = await client.idea_issues.list(42)
        for issue in issues["issues"]:
            print(issue["provider"], issue["identifier"], issue["state"])
        print("providers:", [provider["provider"] for provider in issues.get("providers", [])])
        print("github:", (issues.get("github_destination") or {}).get("repository"))
        print("jira:", (issues.get("jira_destination") or {}).get("revision"))

        # Search one external provider (read-only keys may call this POST; there is no paging)
        matches = await client.idea_issues.search(42, provider="app-27", query="Export report")
        print("matches:", [issue["external_id"] for issue in matches["issues"]])

        # Link an existing Linear issue; Linear and GitHub links need no confirm
        linked = await client.idea_issues.create(42, identifier="ENG-7")
        print("linked:", linked["issues"][0]["identifier"])

        # Create a Linear issue using only caller-approved confirmation, request ID and destination
        await client.idea_issues.create(
            42,
            title="Export reports",
            request_id="create-1",
            confirm=True,
            destination="linear-destination-v1",
            projects_developer_app_id=9,
        )

        # GitHub creation uses github_destination from idea_issues.list; skip when unavailable
        github_destination = issues.get("github_destination")
        if github_destination:
            await client.idea_issues.create(
                42,
                provider="github",
                title="Export reports",
                request_id="gh-1",
                confirm=True,
                repository=github_destination["repository"],
                repository_id=github_destination["repository_id"],
                visibility=github_destination["visibility"],
            )
        else:
            print("GitHub destination unavailable; skipping GitHub creation.")

        # Jira links and creation require explicit confirm and current revision;
        # fields keep scalar string and number values
        await client.idea_issues.create(
            42, provider="jira", identifier="ENG-7", jira_revision="jira-r1", confirm=True
        )
        await client.idea_issues.create(
            42,
            provider="jira",
            title="Export reports",
            request_id="jira-1",
            confirm=True,
            jira_revision="jira-r1",
            fields={"priority": "3", "customfield_1": 2.5},
        )

        # External providers link or create with the current provider_revision
        await client.idea_issues.create(
            42, provider="app-27", provider_revision="r1", identifier="stable-id", confirm=True
        )
        await client.idea_issues.create(
            42,
            provider="app-27",
            provider_revision="r1",
            title="Export reports",
            request_id="app-1",
            confirm=True,
        )

        # Sync control: PATCH with sync and explicit confirmation; returns the whole updated list
        updated = await client.idea_issues.update(42, 7, sync=False, confirm=True)
        print(
            "updated providers:",
            [provider["provider"] for provider in updated.get("providers", [])],
        )
        await client.idea_issues.update(42, 7, sync=True, confirm=True)

        # Refresh a link from its provider (takes no attributes and sends no body)
        refreshed = await client.idea_issues.refresh(42, 7)
        print("refreshed:", [issue["identifier"] for issue in refreshed["issues"]])

        # Unlink with explicit confirmation in the DELETE JSON body
        remaining = await client.idea_issues.unlink(42, 7, confirm=True)
        print("remaining:", [issue["identifier"] for issue in remaining["issues"]])

        # Link 8 belongs to the external provider. Use its application's OAuth grant.
        # Reuse the same caller-owned delivery_id and timestamp when repeating a delivery.
        async with AsyncClient(
            access_token=os.environ["GIST_PROVIDER_OAUTH_TOKEN"]
        ) as provider_client:
            accepted = await provider_client.idea_issues.status_event(
                42,
                8,
                delivery_id=str(uuid.uuid4()),
                timestamp=int(time.time()),
                external_id="ext-7",
                state_type="completed",
            )
        print("accepted:", accepted["accepted"])

        try:
            # A stale revision or reused request_id returns 409; the SDK does not retry or re-confirm
            await client.idea_issues.create(
                42,
                provider="jira",
                title="Export reports",
                request_id="jira-2",
                confirm=True,
                jira_revision="jira-stale",
                fields={},
            )
        except ApiError as error:
            if error.status == 409:
                print("conflict:", error.code)
            else:
                raise


asyncio.run(main())
```

## Insights

`insights.list(**params)` sends `GET /insights` and returns a `List`/`AsyncList` ordered by newest `said_at` then `id` descending. Filters are `q`, `origin` (`external` or `gist`), `source_name`, `kind` (`asked` or `struggled`), `idea_id`, and inclusive `from`/`to` calendar dates in `YYYY-MM-DD`. Python reserves the `from` keyword, so pass those date filters by unpacking a dictionary such as `**{"from": "2026-01-01", "to": "2026-02-01"}`; literal `"from"` and `"to"` keys are sent unchanged. `page` and `per_page` follow common paging (default 50, max 60), page links keep the filters, and `total_count` stays on the wire outside the page object. `insights.find(id)` sends `GET /insights/{id}` and unwraps the `insight` envelope. `insights.create(attrs)` sends `POST /insights` and `insights.update(id, attrs)` sends `PATCH /insights/{id}`; both accept a dictionary and/or keyword arguments (keywords win), preserve explicit Python `None` as JSON `null`, omit untouched keys, never mutate caller inputs, and unwrap the returned `insight`.

Capture external evidence with `origin="external"` plus `kind`, `quote`, `said_at` and nullable attribution (`source_name`, `source_url`, `external_id`, `idea_id`, `contact_id`); external capture fails with `NotFoundError` (`404`) unless enabled on the server. Capture native evidence from a customer message with `origin="gist"`, `conversation_id`, `message_id`, the exact normalized `quote`, and integer `quote_start`/`quote_length` offsets (zero `quote_start` is preserved). `request_id` is caller-owned and never generated: the same key and payload replays the existing insight, while a different payload raises plain `ApiError` (`409`, `not_unique`, field `request_id`, message `Request already used`). `insights.update` accepts flat fields only: Gist-origin insights accept only `kind` and `idea_id`; external-origin insights also accept `quote`, `said_at`, `contact_id`, `source_name`, `source_url` and `external_id`. Explicit `None` clears nullable links such as `idea_id` and `source_url` (and nullable external attribution); omission keeps the stored value. The SDK applies no business validation locally and surfaces server errors as typed errors.

`insights.list` and `insights.find` require OAuth scope `read_insights` or a workspace API key (read-only keys may read); `insights.create` and `insights.update` require `write_insights` or a full workspace API key (read-only keys get `PermissionError`, `403`). Missing credentials return `AuthenticationError` (`401`); hidden or unavailable workspaces and missing, foreign or dismissed insights return `NotFoundError` (`404`); validation failures return `UnprocessableEntityError` (`422`, `invalid_record`, `Invalid Feedback parameters`); scope and permission denials return `PermissionError` (`403`). GET list and find follow the GET retry rules; writes are never replayed after an uncertain delivery, read timeout, reset or `5xx`, while `429` and pre-connection retries apply. Invalid IDs and non-mapping attributes fail locally with `ValueError` or `TypeError` before any request.

`insights.extract(attrs)` posts a JSON transcript to `/insights/extractions` and unwraps the `extraction` object in any state (`queued`, `running`, `completed` or `failed`); `insights.extraction(request_id)` fetches it by the same opaque `request_id`. Both require a full workspace API key for the same workspace, never an OAuth token or read-only key. Only the same full key can retrieve the result: another full key, a missing request ID or an expired extraction raises `NotFoundError` (`404`, message `Couldn't find Insight_extraction`). An extraction expires one hour after creation or last state replacement; after expiry, resubmitting the request ID can queue new work. `extract` accepts a dictionary and/or keyword arguments (keywords win), preserves caller-owned `request_id`, explicit `confirm=True` and ordered `messages` with `from` and `text` exactly as supplied, and performs no transcript business validation; it never infers `confirm=True`, generates an ID, polls, fetches automatically or resubmits on timeout, conflict or `5xx`. The server validates 1–500 ordered `{from, text}` messages with at least one `customer`; missing confirmation returns `UnprocessableEntityError` (`422`, `invalid_record`, `Invalid Feedback parameters`), a reused request ID with a different payload raises plain `ApiError` (`409`, `not_unique`, field `request_id`, message `Request already used`), and read-only keys get `PermissionError` (`403`). OAuth tokens are API-key only and return `AuthenticationError` (`401`). `extraction` percent-encodes the opaque ID once as one path segment, follows GET retries and never sends a POST. Transcripts and credentials are not included in client/resource representations or error diagnostics. Invalid `request_id` values and non-mapping attributes fail locally with `ValueError` or `TypeError` before any request.

### Sync insights example

```python
import os

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    # Python reserves `from`, so unpack a dict for the from/to date filters
    insights = client.insights.list(
        origin="external",
        kind="asked",
        idea_id=7,
        page=1,
        per_page=20,
        **{"from": "2026-01-01", "to": "2026-02-01"},
    )
    for insight in insights:
        print(insight["quote"])
    print("has next:", insights.has_next_page)

    found = client.insights.find(42)
    print("found:", found["quote"], found["idea_id"])

    # External capture requires external insights enabled on the server
    external = client.insights.create(
        origin="external",
        kind="asked",
        quote="Export all results",
        said_at="2026-12-01T09:00:00Z",
        source_name="Support call",
        source_url="https://example.org/cases/12",
        external_id="case-12",
        idea_id=7,
        contact_id=9,
        request_id="case-12",
    )
    print("external:", external["id"], external["origin"])

    # Capture exact evidence from a customer message; zero quote_start is valid
    native = client.insights.create(
        origin="gist",
        conversation_id=42,
        message_id=7,
        quote="Export all results",
        quote_start=0,
        quote_length=18,
        kind="asked",
        idea_id=7,
        request_id="gist-1",
    )
    print("native:", native["id"], native["quote_start"], native["quote_length"])

    updated = client.insights.update(
        42,
        kind="struggled",
        quote="Export selected rows",
        source_url=None,
    )
    print("updated:", updated["kind"], updated["source_url"])

    # Explicit None clears nullable links; omission preserves them
    cleared = client.insights.update(42, {"idea_id": None, "source_url": None})
    print("cleared:", cleared["idea_id"], cleared["source_url"])

    try:
        # Reusing a request_id with a different payload returns 409; the SDK does not retry
        client.insights.create(
            origin="gist",
            conversation_id=42,
            message_id=7,
            quote="Export",
            quote_start=0,
            quote_length=6,
            kind="struggled",
            idea_id=7,
            request_id="gist-1",
        )
    except ApiError as error:
        if error.status == 409:
            print("conflict:", error.code)
        else:
            raise

    # Submit a confirmed transcript once with a caller-owned request ID.
    # The client never adds confirmation, generates request IDs or polls.
    transcript = client.insights.extract(
        request_id="interview-42",
        confirm=True,
        messages=[
            {"from": "teammate", "text": "We export every Friday."},
            {"from": "customer", "text": "Need a calendar for me@example.org"},
        ],
    )
    print("transcript:", transcript["status"])

    # Retrieve the current extraction state explicitly with the same full key and request ID.
    extraction = client.insights.extraction("interview-42")
    if extraction["status"] == "completed":
        print("extraction:", extraction["status"], len(extraction.get("candidates", [])))
    else:
        print("extraction:", extraction["status"])
```

### Async insights example

```python
import asyncio
import os

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        # Python reserves `from`, so unpack a dict for the from/to date filters
        insights = await client.insights.list(
            origin="external",
            kind="asked",
            idea_id=7,
            page=1,
            per_page=20,
            **{"from": "2026-01-01", "to": "2026-02-01"},
        )
        async for insight in insights:
            print(insight["quote"])
        print("has next:", insights.has_next_page)

        found = await client.insights.find(42)
        print("found:", found["quote"], found["idea_id"])

        # External capture requires external insights enabled on the server
        external = await client.insights.create(
            origin="external",
            kind="asked",
            quote="Export all results",
            said_at="2026-12-01T09:00:00Z",
            source_name="Support call",
            source_url="https://example.org/cases/12",
            external_id="case-12",
            idea_id=7,
            contact_id=9,
            request_id="case-12",
        )
        print("external:", external["id"], external["origin"])

        # Capture exact evidence from a customer message; zero quote_start is valid
        native = await client.insights.create(
            origin="gist",
            conversation_id=42,
            message_id=7,
            quote="Export all results",
            quote_start=0,
            quote_length=18,
            kind="asked",
            idea_id=7,
            request_id="gist-1",
        )
        print("native:", native["id"], native["quote_start"], native["quote_length"])

        updated = await client.insights.update(
            42,
            kind="struggled",
            quote="Export selected rows",
            source_url=None,
        )
        print("updated:", updated["kind"], updated["source_url"])

        # Explicit None clears nullable links; omission preserves them
        cleared = await client.insights.update(42, {"idea_id": None, "source_url": None})
        print("cleared:", cleared["idea_id"], cleared["source_url"])

        try:
            # Reusing a request_id with a different payload returns 409; the SDK does not retry
            await client.insights.create(
                origin="gist",
                conversation_id=42,
                message_id=7,
                quote="Export",
                quote_start=0,
                quote_length=6,
                kind="struggled",
                idea_id=7,
                request_id="gist-1",
            )
        except ApiError as error:
            if error.status == 409:
                print("conflict:", error.code)
            else:
                raise

        # Submit a confirmed transcript once with a caller-owned request ID.
        # The client never adds confirmation, generates request IDs or polls.
        transcript = await client.insights.extract(
            request_id="interview-42",
            confirm=True,
            messages=[
                {"from": "teammate", "text": "We export every Friday."},
                {"from": "customer", "text": "Need a calendar for me@example.org"},
            ],
        )
        print("transcript:", transcript["status"])

        # Retrieve the current extraction state explicitly with the same full key and request ID.
        extraction = await client.insights.extraction("interview-42")
        if extraction["status"] == "completed":
            print("extraction:", extraction["status"], len(extraction.get("candidates", [])))
        else:
            print("extraction:", extraction["status"])


asyncio.run(main())
```

## Boards and roadmap

```python
# Boards are paging-only: page/per_page, default per_page 50, maximum 60.
boards = client.boards.list(page=1, per_page=20)
for board in boards:
    print(board["id"], board["name"])
print(boards.pages)

# Retrieve one board by id.
board = client.boards.find(3)
print(board["name"])

# List live roadmap posts; optional board_id and status filters plus paging.
roadmap = client.roadmap.list(board_id=3, status="planned", page=1, per_page=20)
for post in roadmap:
    print(post["id"], post["title"], post["status"])
print(roadmap.pages)

# Retrieve one live post by its public post ID (not the idea ID).
post = client.roadmap.find(7)
print(post["id"], post["title"], post["status"])
```

`boards.list(**params)` sends `GET /boards` and returns a `List`/`AsyncList`; boards accept paging only (`page` and `per_page`, default 50, maximum 60). `boards.find(id)` sends `GET /boards/{id}` and unwraps the `board` envelope. `roadmap.list(**params)` sends `GET /roadmap` and returns a `List`/`AsyncList` of live published posts; optional filters are `board_id` and `status` (`open`, `considering`, `planned`, `in_progress`, `shipped`, `not_planned`) plus paging. `roadmap.find(post_id)` sends `GET /roadmap/{post_id}` and unwraps the live `post` envelope.

`boards.list`, `boards.find`, `roadmap.list` and `roadmap.find` require the `read_ideas` OAuth scope or a workspace API key; read-only keys may read. The API needs Feedback availability and a ready portal; otherwise, and for a hidden workspace, it returns `NotFoundError` (`404`, message `Couldn't find Public_roadmap`). `boards.list` is paging only—passing board filters such as `board_id` or `q` raises `UnprocessableEntityError` (`422`, code `invalid_record`, message `Invalid Feedback parameters`). `roadmap.list` accepts only `board_id` and `status` plus paging; invalid filters or paging raise `422` `UnprocessableEntityError`, and unknown boards return an empty page. Both lists retain filters and paging in page links, leave `total_count` on the wire outside the page object, and fetch `next_page()` or `auto_paging_iter()` lazily. `roadmap.find` looks up by the public post ID, never the idea ID, and returns the live `id`, `title`, `body_html`, `board_id`, `status`, `votes` and `published_at`; a missing, draft or unpublished post raises `NotFoundError` (`404`, message `Couldn't find Public_roadmap`) without a draft lookup or fallback to `/posts`. Unknown response fields are preserved. Path IDs reject missing, blank, `.` and `..` locally with `ValueError` before any request, percent-encode each segment once, and follow the shared GET retry rules.

### Sync boards and roadmap example

```python
import os

from gist_api import Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    boards = client.boards.list(page=1, per_page=20)
    for board in boards:
        print("board:", board["id"], board["name"])
    print("boards next:", boards.has_next_page)

    board = client.boards.find(3)
    print("found board:", board["name"])

    roadmap = client.roadmap.list(board_id=3, status="planned", page=1, per_page=20)
    for post in roadmap:
        print("post:", post["id"], post["title"], post["status"])
    print("roadmap next:", roadmap.has_next_page)

    post = client.roadmap.find(7)
    print("found post:", post["id"], post["title"], post["votes"])
```

### Async boards and roadmap example

```python
import asyncio
import os

from gist_api import AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        boards = await client.boards.list(page=1, per_page=20)
        async for board in boards:
            print("board:", board["id"], board["name"])
        print("boards next:", boards.has_next_page)

        board = await client.boards.find(3)
        print("found board:", board["name"])

        roadmap = await client.roadmap.list(board_id=3, status="planned", page=1, per_page=20)
        async for post in roadmap:
            print("post:", post["id"], post["title"], post["status"])
        print("roadmap next:", roadmap.has_next_page)

        post = await client.roadmap.find(7)
        print("found post:", post["id"], post["title"], post["votes"])


asyncio.run(main())
```

## Private posts

```python
# List private posts by state and idea; filters and paging are retained in page links.
posts = client.posts.list(state="draft", idea_id=42, page=1, per_page=20)
for post in posts:
    print(post["id"], post["state"], post["draft"]["title"], post["version"])

# Retrieve one private post by its post ID; draft and live payloads stay distinct.
post = client.posts.find(7)
print(post["draft"], post["live"])

# Create a draft from a visible idea.
draft = client.posts.create(idea_id=42)
print(draft["id"], draft["state"])

# Replace the complete draft and version; explicit None clears nullable fields.
updated = client.posts.update(
    7,
    title="Export filtered reports",
    body_html="<p>Download the selected rows.</p>",
    board_id=3,
    assignee_id=None,
    version=2,
)
print(updated["version"], updated["draft"]["board_id"], updated["draft"]["assignee_id"])
```

`posts.list(**params)` sends `GET /posts` and returns a `List`/`AsyncList` of private `posts` records; optional filters are `state` (`draft`, `published` or `unpublished`), `idea_id`, `page` and `per_page` (default 50, maximum 60). Page links retain filters, leave `total_count` on the wire outside the page object and are followed lazily by `next_page()` and `auto_paging_iter()`. `posts.find(id)` sends `GET /posts/{id}` and unwraps the `post` envelope; each private post carries `id`, `idea_id`, `state`, integer `version`, `status`, separate `draft` and `live` objects (`live` is `None` until published) and `votes`. `posts.create(attrs)` sends `POST /posts` with a flat `idea_id` and no query parameters, unwraps the returned draft post and never turns a duplicate `409` conflict (`not_valid`, message `Feedback changed or already exists`) into an update. `posts.update(id, attrs)` sends `PATCH /posts/{id}` with the complete flat draft (`title`, `body_html`, `board_id`, `assignee_id` and integer `version`), unwraps the updated post and preserves explicit `None` as JSON `null` for `board_id` and `assignee_id`. A stale or mismatched version raises plain `ApiError` with status `409`, code `not_valid` and message `Feedback changed or already exists`. `posts.preview(id, attrs)` sends exact `version` and `status` and returns the unwrapped `preview` with its `review`, warning fields and draft snapshot without writing. `posts.publish(id, attrs)` sends exact `version`, `status` and the caller-reviewed `review`; a stale or mismatched review or version raises plain `ApiError` with status `409`, code `not_valid` and message `Feedback changed or already exists` and never publishes. `posts.unpublish(id, attrs)` sends only `version` and returns the unpublished post with its version incremented. `posts.status_preview(id, attrs)` requires `version` and `status` plus optional strict boolean `update_both` (explicit `False` is preserved in the JSON body and never omitted; `True` needs a live post with sync disabled); `posts.change_status(id, attrs)` requires the same `version`, `status`, `update_both` and the caller-approved `review` from the preview, and a stale review or version raises `409` without refreshing it. The SDK never infers approval, review, status, `update_both` or version, never chains preview to publish or `status_preview` to `change_status`, and percent-encodes path segments once.

`posts.list`, `posts.find`, `posts.create`, `posts.update`, `posts.preview`, `posts.publish`, `posts.unpublish`, `posts.status_preview` and `posts.change_status` require OAuth scope `publish_feedback` or a full workspace API key; read-only API keys and OAuth tokens without the scope receive `PermissionError` (`403`, message `Feedback access denied` even on GET, or `This API key is read only` when the read-only guard blocks a write). Missing or invalid credentials return `AuthenticationError` (`401`); hidden, unavailable or foreign posts and ideas return `NotFoundError` (`404`, message `Couldn't find Post`); server validation failures return `UnprocessableEntityError` (`422`, code `invalid_record`, message `Invalid Feedback parameters`). GET requests follow the shared retry rules, while writes retry only `429` and pre-connection failures and are never retried after an uncertain delivery, read timeout, reset or `5xx`; see [Retries](#retries). Invalid IDs and non-mapping attributes fail locally with `ValueError` or `TypeError` before any request; the SDK adds no business validation beyond local ID and argument checks.

### Sync private posts example

```python
import os

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    posts = client.posts.list(state="draft", idea_id=42, page=1, per_page=20)
    for post in posts:
        print("post:", post["id"], post["state"], post["draft"]["title"])
    print("posts next:", posts.has_next_page)

    found = client.posts.find(7)
    print("found:", found["state"], found["version"], found["draft"]["assignee_id"])

    created = client.posts.create(idea_id=42)
    print("created:", created["id"], created["idea_id"], created["state"])

    updated = client.posts.update(
        7,
        title="Export filtered reports",
        body_html="<p>Download the selected rows.</p>",
        board_id=3,
        assignee_id=None,
        version=2,
    )
    print(
        "updated:",
        updated["version"],
        updated["draft"]["board_id"],
        updated["draft"]["assignee_id"],
    )

    try:
        client.posts.create(idea_id=42)
    except ApiError as error:
        if error.status == 409:
            print("duplicate:", error.code)
        else:
            raise
```

### Async private posts example

```python
import asyncio
import os

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        posts = await client.posts.list(state="draft", idea_id=42, page=1, per_page=20)
        async for post in posts:
            print("post:", post["id"], post["state"], post["draft"]["title"])
        print("posts next:", posts.has_next_page)

        found = await client.posts.find(7)
        print("found:", found["state"], found["version"], found["draft"]["assignee_id"])

        created = await client.posts.create(idea_id=42)
        print("created:", created["id"], created["idea_id"], created["state"])

        updated = await client.posts.update(
            7,
            title="Export filtered reports",
            body_html="<p>Download the selected rows.</p>",
            board_id=3,
            assignee_id=None,
            version=2,
        )
        print(
            "updated:",
            updated["version"],
            updated["draft"]["board_id"],
            updated["draft"]["assignee_id"],
        )

        try:
            await client.posts.create(idea_id=42)
        except ApiError as error:
            if error.status == 409:
                print("duplicate:", error.code)
            else:
                raise


asyncio.run(main())
```

### Sync private post publication example

```python
import os

from gist_api import ApiError, Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    # Preview version 2 and inspect the proposed publication before approval.
    preview = client.posts.preview(7, version=2, status="planned")
    print(
        "preview:",
        preview["post"]["draft"]["title"],
        preview["status"],
        preview["idea_status"],
        preview["audience"]["ideas_on"],
        preview["images"],
        bool(preview["review"]),
    )
    answer = input("Publish this version? [y/N]: ").strip().lower()
    if answer in {"y", "yes"}:
        try:
            published = client.posts.publish(
                7, version=2, status="planned", review=preview["review"]
            )
            print("published:", published["state"], published["version"], published["status"])
        except ApiError as error:
            if error.status == 409:
                print("Review is stale (409); stop and preview again for new approval.")
            else:
                raise
    else:
        print("Declined; no publication submitted.")

    # Unpublish an explicitly versioned post independently (version only).
    answer = input("Unpublish post 9 at version 4? [y/N]: ").strip().lower()
    if answer in {"y", "yes"}:
        unpublished = client.posts.unpublish(9, version=4)
        print("unpublished:", unpublished["state"], unpublished["version"])
    else:
        print("Declined; no unpublish submitted.")

    # Preview a status change with explicit update_both false, inspect it, then apply separately.
    status_preview = client.posts.status_preview(8, version=4, status="planned", update_both=False)
    print(
        "status preview:",
        status_preview["idea"],
        "->",
        status_preview["next_idea"],
        "post:",
        status_preview["post"],
        "->",
        status_preview["next_post"],
        status_preview["state"],
        status_preview["can_update_both"],
        status_preview["notification"],
    )
    answer = input("Change this status? [y/N]: ").strip().lower()
    if answer in {"y", "yes"}:
        try:
            changed = client.posts.change_status(
                8,
                version=4,
                status="planned",
                update_both=False,
                review=status_preview["review"],
            )
            print("changed:", changed["status"], changed["version"], changed["state"])
        except ApiError as error:
            if error.status == 409:
                print("Review is stale (409); stop and preview again for new approval.")
            else:
                raise
    else:
        print("Declined; no status change submitted.")
```

### Async private post publication example

```python
import asyncio
import os

from gist_api import ApiError, AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        # Preview version 2 and inspect the proposed publication before approval.
        preview = await client.posts.preview(7, version=2, status="planned")
        print(
            "preview:",
            preview["post"]["draft"]["title"],
            preview["status"],
            preview["idea_status"],
            preview["audience"]["ideas_on"],
            preview["images"],
            bool(preview["review"]),
        )
        answer = input("Publish this version? [y/N]: ").strip().lower()
        if answer in {"y", "yes"}:
            try:
                published = await client.posts.publish(
                    7, version=2, status="planned", review=preview["review"]
                )
                print("published:", published["state"], published["version"], published["status"])
            except ApiError as error:
                if error.status == 409:
                    print("Review is stale (409); stop and preview again for new approval.")
                else:
                    raise
        else:
            print("Declined; no publication submitted.")

        # Unpublish an explicitly versioned post independently (version only).
        answer = input("Unpublish post 9 at version 4? [y/N]: ").strip().lower()
        if answer in {"y", "yes"}:
            unpublished = await client.posts.unpublish(9, version=4)
            print("unpublished:", unpublished["state"], unpublished["version"])
        else:
            print("Declined; no unpublish submitted.")

        # Preview a status change with explicit update_both false, inspect it, then apply separately.
        status_preview = await client.posts.status_preview(
            8, version=4, status="planned", update_both=False
        )
        print(
            "status preview:",
            status_preview["idea"],
            "->",
            status_preview["next_idea"],
            "post:",
            status_preview["post"],
            "->",
            status_preview["next_post"],
            status_preview["state"],
            status_preview["can_update_both"],
            status_preview["notification"],
        )
        answer = input("Change this status? [y/N]: ").strip().lower()
        if answer in {"y", "yes"}:
            try:
                changed = await client.posts.change_status(
                    8,
                    version=4,
                    status="planned",
                    update_both=False,
                    review=status_preview["review"],
                )
                print("changed:", changed["status"], changed["version"], changed["state"])
            except ApiError as error:
                if error.status == 409:
                    print("Review is stale (409); stop and preview again for new approval.")
                else:
                    raise
        else:
            print("Declined; no status change submitted.")


asyncio.run(main())
```

## Assets

```python
# Upload a file by path; the result has url, content_type and size
client.assets.upload("cover.png")

# Or pass a readable binary stream and content_type
with open("cover.png", "rb") as file:
    client.assets.upload(file, content_type="image/png")
```

`assets.upload(file, filename=None, content_type=None)` accepts a path string, `os.PathLike`, or a readable binary stream; `filename` and `content_type` are keyword-only. A path is read once in binary mode and closed by the client; a caller stream is read once to the end and left open. The default filename is the path basename (or the basename of a stream's `.path`/`.name` when available), falling back to `upload`; the default content type is `application/octet-stream`. Multipart headers sanitise CR/LF, quotes (`%22`) and backslashes (`%5C`). The API accepts JPEG, PNG, GIF and WebP files up to 5 MB and sniffs content; an oversized file returns HTTP 413 as plain `ApiError`. Uploads are POSTs and are not retried after a 503 or read timeout. Assets are API key only.

## News

```python
# News centers
client.news_centers.list()
client.news_centers.find(1)

# News items in a news center
client.news_items.list(1, status="live")
client.news_items.find(1, 4)
# cover_image_url can be an assets.upload url
client.news_items.create(
    1,
    author_id=9,
    status="draft",
    translations={"en": {"title": "New reports", "content": "<p>...</p>"}},
)
client.news_items.update(1, 4, translations={"en": {"title": "Updated reports"}})
client.news_items.delete(1, 4)

# Preview shipping ordered ideas in a news center slug ID without publishing.
preview = client.news_items.shipping_preview(3, idea_ids=[42, 57], ship_posts_on_publish=False)
print([change["topic_id"] for change in preview["changes"]])
```

News centers are not paginated. News item status transitions are server-validated (`draft`, `live`, `paused`); deletes return the whole `{"message": ...}` body. News operations are API key only. `news_items.shipping_preview(news_center_id, attrs)` sends one `POST /news_centers/{news_center_id}/news_items/shipping_preview` request using the news center slug ID only (never a news item ID) with ordered `idea_ids` and optional `ship_posts_on_publish`; explicit `False` is preserved and omission stays omitted, and the request has no query parameters. It returns the unwrapped `preview` preserving `review`, ordered `changes` and unknown fields without publishing or creating a news item and makes no follow-up request. `idea_ids` is 1–20 distinct positive IDs validated by the server (duplicates or malformed values return `422`, code `invalid_record`, message `Invalid News shipping parameters`), and non-boolean `ship_posts_on_publish` values are also rejected by the server; the SDK adds no local business validation. The client rejects missing/blank/`.`/`..` center IDs, non-mapping attributes and any `shipping_review` key (map key or keyword) locally with `ValueError` or `TypeError` before I/O without mutating inputs, and never sends `shipping_review`. `news_items.shipping_preview` requires a full workspace API key with publish access: OAuth tokens raise `AuthenticationError` (`401`) and read-only keys raise `PermissionError` (`403`, message `This API key is read only`). The POST retries only `429` and pre-connection failures and is never retried after an uncertain delivery, read timeout, reset or `5xx`.

### Sync news shipping preview example

```python
import os

from gist_api import Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    preview = client.news_items.shipping_preview(
        3,
        idea_ids=[42, 57],
        ship_posts_on_publish=False,
    )
    for change in preview["changes"]:
        print(
            "change:",
            change["topic_id"],
            change["idea"],
            "->",
            change["next_idea"],
            change["post"],
            "->",
            change["next_post"],
            change["state"],
        )
    print("review present:", bool(preview["review"]))
```

### Async news shipping preview example

```python
import asyncio
import os

from gist_api import AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        preview = await client.news_items.shipping_preview(
            3,
            idea_ids=[42, 57],
            ship_posts_on_publish=False,
        )
        for change in preview["changes"]:
            print(
                "change:",
                change["topic_id"],
                change["idea"],
                "->",
                change["next_idea"],
                change["post"],
                "->",
                change["next_post"],
                change["state"],
            )
        print("review present:", bool(preview["review"]))


asyncio.run(main())
```

## Ecommerce

```python
# client.ecommerce groups the ecommerce resources. Stores are identified by the
# store_id the API returns; customers, products, variants, categories and orders
# by the ids you send when you create them. Only stores can be listed, and only
# carts can be deleted.
store = client.ecommerce.stores.create(
    name="Acme Store", domain="https://shop.acme.com", currency_code="USD"
)
store_id = store["store_id"]
client.ecommerce.stores.list()
client.ecommerce.stores.find(store_id)
client.ecommerce.stores.update(store_id, name="Acme")

client.ecommerce.customers.create(
    store_id, customer_id="c1", email_address="ada@example.com", first_name="Ada"
)
client.ecommerce.customers.find(store_id, "c1")
client.ecommerce.customers.update(store_id, "c1", last_name="Lovelace")

client.ecommerce.categories.create(store_id, category_id="cat1", name="Widgets")
client.ecommerce.categories.find(store_id, "cat1")
client.ecommerce.categories.update(store_id, "cat1", name="Widgets and gadgets")

client.ecommerce.products.create(store_id, product_id="p1", title="Widget", price=1000)
client.ecommerce.products.find(store_id, "p1")
client.ecommerce.products.update(store_id, "p1", price=1200)

client.ecommerce.variants.create(
    store_id, "p1", product_variant_id="v1", title="Large widget", price=1200
)
client.ecommerce.variants.find(store_id, "p1", "v1")
client.ecommerce.variants.update(store_id, "p1", "v1", price=1300)

line_items = [{"product_id": "p1", "product_variant_id": "v1", "quantity": 1, "price": 1200}]

# Create or replace the customer's active cart, then remove it
client.ecommerce.carts.create(
    store_id,
    "c1",
    currency_code="USD",
    order_total=1200,
    line_items=line_items,
    checkout_url="https://shop.acme.com/cart",
)
client.ecommerce.carts.delete(store_id, "c1")

# Orders need processed_at; updates must send line_items too
client.ecommerce.orders.create(
    store_id,
    order_id="o1",
    customer_id="c1",
    currency_code="USD",
    order_total=1200,
    financial_status="pending",
    processed_at="2026-12-18T10:00:00",
    line_items=line_items,
)
client.ecommerce.orders.update(store_id, "o1", financial_status="paid", line_items=line_items)
```

`client.ecommerce` is a namespace with seven resource readers (`stores`, `customers`, `orders`, `products`, `variants`, `categories`, `carts`). `ecommerce.stores` is the only list method and list pages have empty metadata; only carts can be deleted, at `DELETE /ecommerce/stores/:store_id/customers/:customer_id/cart`. Order updates must include `line_items` too. Ecommerce operations are API key only.

## Workspace

```python
client.token_info()
# => {"workspace_id": "abcd1234", "token_type": "Bearer", "expires_in": 0}
```

The workspace comes from the authenticated token; there is no public workspace ID or secret parameter. Any valid token, including OAuth and read-only API keys, can call `token_info`. The expected marker is `workspace_id`; a 200 body with `errors` but no `workspace_id` raises `UnprocessableEntityError`.

## Pagination

List methods return a `List` (sync) or `AsyncList` (async), which wraps the records from **one page**. The page holds a snapshot of the records array and the pagination metadata from the response (`pages`, falling back to `page`, otherwise `{}`). Unpaginated endpoints still return a page object with `pages == {}` and `has_next_page` false.

A page supports ordinary iteration (never fetches another page), `len(page)` and `page.size`, indexing (`page[0]`), `page.to_list()`, `page.pages`, `page.has_next_page`, explicit `page.next_page()`, and lazy `page.auto_paging_iter()`.

- Ordinary iteration, length, indexing and reading metadata never perform network I/O.
- `next_page()` returns `None` when there is no non-empty string `next` link; otherwise it fetches exactly one page and returns a new page of the same type. Await it for `AsyncList`.
- `auto_paging_iter()` starts with the current page's records and lazily fetches later pages as iteration advances. It stops when there is no next link or a link repeats; stopping or cancelling iteration does not prefetch. Sync returns an iterator; async returns an async iterator and is consumed with `async for`.
- Links accept relative links and absolute `http`/`https` links. Invalid or unsupported links (for example `mailto:` or opaque schemes) raise `gist_api.Error` before any request. Only the link's path and query are used on the configured `base_url`; the link's host, userinfo and scheme are ignored, so a token is never sent to a foreign host. The configured base path prefix is preserved exactly once. `next_page()` and auto-paging use the same retry, error, marker and parsing rules as direct calls; list page fetches expect the records key, so an HTTP 200 `errors` body raises `UnprocessableEntityError`.

### Sync pagination example

```python
import os

from gist_api import Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    page = client.contacts.list(per_page=1)
    print([contact["id"] for contact in page])  # [1]
    print(len(page), page.has_next_page)  # 1 True

    following = page.next_page()
    if following is not None:
        print([contact["id"] for contact in following])  # [2]
```

### Auto-paging example

```python
import os

from gist_api import Client

with Client(access_token=os.environ["GIST_API_KEY"]) as client:
    page = client.contacts.list(per_page=1)
    print([contact["id"] for contact in page.auto_paging_iter()])  # [1, 2]
```

### Async pagination example

```python
import asyncio
import os

from gist_api import AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        page = await client.contacts.list(per_page=1)
        print([contact["id"] for contact in page])  # [1]
        print(len(page), page.has_next_page)  # 1 True

        following = await page.next_page()
        if following is not None:
            print([contact["id"] for contact in following])  # [2]


asyncio.run(main())
```

### Async auto-paging example

```python
import asyncio
import os

from gist_api import AsyncClient


async def main() -> None:
    async with AsyncClient(access_token=os.environ["GIST_API_KEY"]) as client:
        page = await client.contacts.list(per_page=1)
        ids = [contact["id"] async for contact in page.auto_paging_iter()]
        print(ids)  # [1, 2]


asyncio.run(main())
```

### Conversations cursor

`conversations.list` accepts `starting_after` for cursor pagination. Send the same `order` and `order_by` with every request; cursors only work with `order_by="updated_at"` or `order_by="created_at"`. When more rows exist, `pages` can include `starting_after` (the next cursor) alongside `next`:

```python
params = {"order": "asc", "order_by": "updated_at", "updated_since": 1_700_000_000}
while True:
    conversations = client.conversations.list(**params)
    for conversation in conversations:
        print(conversation["id"])

    cursor = conversations.pages.get("starting_after")
    if not cursor:
        break
    params["starting_after"] = cursor
```

`next_page()` and `auto_paging_iter()` also work for conversations because they follow `pages["next"]`, which already carries the cursor and filters. Invalid or mismatched cursor queries return HTTP 400 `BadRequestError` with the server message. `conversations.search` preserves its POST body across pages; see [Search](#search).

## Errors

All SDK errors inherit from `gist_api.Error`; local misuse arguments raise `ValueError` or `TypeError` and are not SDK errors.

| Class | HTTP status | Notes |
| --- | --- | --- |
| `gist_api.Error` | — | Base class for all SDK errors. |
| `gist_api.ApiError` | any non-2xx | Base API error class; other statuses including 409, 413 and 3xx raise it directly. Exposes `status`, `headers` (lowercase keys), `body`, `errors` (only dictionary entries), `code` and `message`. |
| `gist_api.BadRequestError` | 400 | |
| `gist_api.AuthenticationError` | 401 | Invalid token, or an OAuth token on a resource it cannot access. |
| `gist_api.PermissionError` | 403 | Also raised when a read-only API key attempts a write outside the allowlisted searches such as `conversations.search` and `tickets.search`, on full-key-only GETs such as `posts.*` GETs and `insights.extraction`, or when a workspace API key or other OAuth token calls `idea_issues.status_event`. |
| `gist_api.NotFoundError` | 404 | |
| `gist_api.UnprocessableEntityError` | 422, or 200 with `errors` | Also raised when the API answers HTTP 200 with an `errors` list instead of the expected record or list key (`status` stays 200). |
| `gist_api.RateLimitError` | 429 | Adds `limit` and `reset_at` parsed from `X-RateLimit-Limit` and `X-RateLimit-Reset`; invalid or absent values yield `None`. `reset_at` is a timezone-aware UTC `datetime`. |
| `gist_api.ServerError` | 5xx | |
| `gist_api.ConnectionError` | — | Timeouts, refused connections, DNS and TLS failures; the original exception is available as `cause` and `__cause__`. |

Some API failures come back as HTTP 200 with a body such as `{"errors": ["Something went wrong. Please try again later."]}`. When a method expects a record or list key and gets that instead, it raises `UnprocessableEntityError` whose message is the first error message in the body, or `The API returned errors with HTTP 200` when the body has none. The presence of the expected key wins even if `errors` is also present. Whole-body methods without a marker (`contacts.batch_status`, `subscription_types.subscribe`, `subscription_types.unsubscribe`, `forms.subscribe`, `campaigns.subscribe`, `campaigns.unsubscribe`) return such bodies unchanged. Whole-body marker operations (`client.token_info` expects `workspace_id`, `contacts.batch_create` expects `batch_id`, `collections.update_contents` and `help_center.update_contents` expect `success`, `article_redirects.delete` expects `deleted`, deletes of articles, collections and news items expect `message`, `idea_issues.list`, `idea_issues.search`, `idea_issues.create`, `idea_issues.update`, `idea_issues.refresh` and `idea_issues.unlink` expect `issues`, and `idea_issues.status_event` expects `accepted`) raise the same `UnprocessableEntityError`.

Error messages use the first structured error's `code` and `message`, then the first usable string when there are no structured errors, then top-level `message`, top-level `error`, and finally `HTTP <status>` (or `The API returned errors with HTTP <status>` for HTTP 200 error bodies). Non-JSON error bodies preserve the raw body and fallback status message. An empty 2xx response returns `None` before list wrapping (an empty page for list methods); invalid nonempty JSON in a 2xx response raises plain `ApiError` with message `Invalid JSON in response (HTTP <status>)` and is not retried. Non-object 2xx JSON is returned unchanged or wraps as an empty page, never as a field error.

Misuse raises `ValueError` for invalid values (a null or blank ID, a null parent ID such as `contact_id is required`, `find_by` with zero or two identifiers, invalid client options) and `TypeError` for wrong types or call signatures.

```python
from gist_api import ApiError, ConnectionError, NotFoundError, RateLimitError

try:
    client.contacts.find(42)
except NotFoundError as error:
    print(f"Contact not found (HTTP {error.status}): {error.message}")
except RateLimitError as error:
    print(f"Rate limited; limit={error.limit} reset_at={error.reset_at}")
except ApiError as error:
    print(f"API error (HTTP {error.status}): {error.message} code={error.code}")
except ConnectionError as error:
    print(f"Could not reach Gist: {error.message} (caused by {type(error.cause).__name__})")
```

## Retries

The client makes up to `max_retries` extra attempts (default `2`; `0` disables retries). All retry reasons in a call share one attempt budget, so a call makes at most `max_retries + 1` total attempts; after the last attempt the final error is raised. Hidden transport retries are disabled (`httpx.HTTPTransport(retries=0)`).

- **429 on any method** waits until the `X-RateLimit-Reset` timestamp when it is in the future, capped at 10 seconds; without that header, or when the timestamp is invalid or in the past, it uses the exponential fallback (1 second, 2 seconds, 4, 8, then capped at 10 seconds).
- **Connection never established** (open/connect timeout, refused connection, DNS failure, host unreachable during connect) on any method retries with backoff `0.5 s × 2^attempt` plus up to 25% positive jitter, capped at 10 seconds.
- **GET only** retries failures after the connection is open (read timeouts, connection resets, malformed or truncated responses, post-connect TLS errors) and `502`, `503` or `504` responses, with the same `0.5 s` exponential backoff and cap.
- **TLS handshake or certificate verification failures while connecting** are never retried.
- **POST, PATCH and DELETE are never retried** after the request may have reached the server: read timeouts, resets, lost responses and `502`, `503` or `504` raise immediately (a POST that gets 503 makes exactly one request, including uploads). `500` and other `4xx` responses are never retried; neither are 2xx invalid JSON or 2xx error bodies, or 3xx responses.

## Supported Python versions

Python 3.10 and later, tested in CI on 3.10, 3.14 and 3.15. The only direct runtime dependency is `httpx`. The full public surface is typed and `mypy --strict` runs against `src`; `gist_api` ships a `py.typed` marker.

## Development

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src
uv run pytest
uv run python scripts/parity.py
uv build
uv run python scripts/release.py inspect-dist dist
```

Tests are offline and use `pytest` with `respx` to mock HTTP; unmatched requests are blocked. Unit tests and CI never call the live Gist API. The parity script runs standalone against the checked-in `scripts/inventory.json` (189 operations and 560 contract cases); when a contract checkout is available, pass its path to also check for drift: `uv run python scripts/parity.py <path-to-contract.md>`.

The live smoke script is a manual check only and writes live data across most resources (contacts, conversations, tags, companies, notes, pipelines, stages, deals, draft content, uploads, and ecommerce records the API cannot delete). Run it only against the demo workspace and never in CI:

```sh
GIST_API_KEY=your-demo-key uv run python scripts/smoke.py
```

Use only the authorized demo workspace credential loaded into `GIST_API_KEY` for the smoke process; never use the internal workspace key. The script calls `token_info` first and aborts before any mutation unless `workspace_id` equals `4uowcpnl`. It combines the lifecycle checks, uses unique `t3test-<run>-<case>` names and example.com emails, records counts, record IDs and skip reasons without credentials or customer data, and requires zero failures. It skips only `collections.update` until external-api #97 is fixed and the same data-dependent skips as the reference suite when prerequisites are absent; a failed prerequisite remains a failure. Teammate HTTP 500 (#111) gets no blanket exemption.

## Releasing

1. Update the version in `pyproject.toml` and `src/gist_api/_version.py`, and add a matching dated section to `CHANGELOG.md`, for example `## 1.0.1 (2026-12-18)`. Undated, unreleased, empty or duplicate sections are rejected.
2. Merge the change to the default branch (`main`).
3. The owner pushes a tag matching the version (`vX.Y.Z`), for example `git tag v1.0.1 && git push origin v1.0.1`. Never push, tag or publish without the owner's explicit authorization.

The `.github/workflows/release.yml` workflow runs the offline release guard (`scripts/release.py check --tag "$GITHUB_REF_NAME" --notes-file notes.md`), which checks the exact tag against both the package and source versions and the dated changelog, and extracts only the matching changelog notes. It then runs the locked test matrix, Ruff lint and format checks, `mypy --strict src`, standalone parity and pytest on Python 3.10, 3.14 and 3.15, builds the wheel and source archive, inspects their allowlisted contents (library files, `py.typed`, README, CHANGELOG, LICENSE and required distribution metadata only; no scripts, tests, caches, secrets or workspace files), and installs the wheel in a clean environment to confirm the package version and the public clients and page types. The publish job uploads the checked artifacts to PyPI using trusted publishing (OIDC, no API key) with least privilege, and the final job creates the GitHub release from the extracted notes.

One-time setup: on PyPI add a trusted publisher for the `gist-sdk` package with repository `gistplatform/gist-api-python`, workflow `release.yml`, and no environment. Local guard checks and offline release tests:

```sh
uv run python scripts/release.py check --tag v1.0.0
uv run pytest -q tests/test_release.py tests/test_readme.py
```

## License

MIT. See [LICENSE](LICENSE).
