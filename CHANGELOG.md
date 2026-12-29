# Changelog

## 1.1.0 (2026-12-29)

### Added

- Native coverage for all 59 remaining public API operations: article redirects; collection and Help Center contents; ticket types, states and tickets (search, creation, conversion, updates, notes, assignment, status, linking, sharing and deletion); ideas and idea issues; insights and transcript extractions; Feedback boards, roadmap and posts; and news shipping previews.
- Caller-controlled preview, review, confirmation and versioned operations require explicit caller-supplied IDs, versions, reviews, confirmation flags and credentials. Previews do not write, and the client never infers approval, chains follow-up actions or polls; writes are not replayed after an uncertain delivery.

## 1.0.0 (2026-12-18)

### Added

- Synchronous `Client` and asynchronous `AsyncClient` for Python 3.10+, with 130 public API operations covering contacts, conversations, events, tags, subscription types, segments, forms, campaigns, teams, teammates, companies, company properties, contact and company notes, pipelines, stages, deals, articles, collections, assets, news centers, news items, and ecommerce.
- `List` and `AsyncList` page objects with one-page iteration, explicit `next_page()`, lazy `auto_paging_iter()`, repeat-link protection, and safe handling of relative and foreign pagination links.
- Plain dictionary results with unwrapped envelopes, local validation using `ValueError` and `TypeError`, typed HTTP errors, HTTP 200 error-body detection, and connection errors retaining their cause.
- Safe retries for rate limits, pre-connection failures, and idempotent GET requests, with disabled hidden transport retries.
- Multipart file uploads that buffer paths or readable streams once, leave caller streams open, and sanitise part headers.
- `httpx` as the only runtime dependency, complete type annotations with `py.typed`, and `mypy --strict` coverage of the public surface.
- Offline test suite with `pytest` and `respx`, contract parity checks, CI across Python 3.10, 3.14, and 3.15, and a tagged OIDC release workflow.
