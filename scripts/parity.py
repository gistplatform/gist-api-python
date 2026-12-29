"""Check public Python client parity against the checked-in contract inventory."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import io
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
INVENTORY_PATH = Path(__file__).with_name("inventory.json")
EXPECTED_OPERATIONS: tuple[str, ...] = (
    "client.token_info",
    "contacts.list",
    "contacts.find",
    "contacts.find_by",
    "contacts.create",
    "contacts.delete",
    "contacts.delete_by",
    "contacts.batch_create",
    "contacts.batch_status",
    "contacts.companies",
    "contacts.add_company",
    "contacts.remove_company",
    "conversations.list",
    "conversations.search",
    "conversations.find",
    "conversations.create",
    "conversations.update",
    "conversations.delete",
    "conversations.messages",
    "conversations.reply",
    "conversations.assign",
    "conversations.unassign",
    "conversations.prioritize",
    "conversations.counts",
    "conversations.team_counts",
    "conversations.teammate_counts",
    "conversations.tag",
    "conversations.untag",
    "events.list",
    "events.track",
    "tags.list",
    "tags.create",
    "tags.update",
    "tags.tag_contacts",
    "tags.untag_contacts",
    "tags.delete",
    "subscription_types.list",
    "subscription_types.find",
    "subscription_types.subscribe",
    "subscription_types.unsubscribe",
    "segments.list",
    "segments.find",
    "forms.list",
    "forms.find",
    "forms.submissions",
    "forms.subscribe",
    "campaigns.list",
    "campaigns.find",
    "campaigns.subscribe",
    "campaigns.unsubscribe",
    "teams.list",
    "teams.find",
    "teammates.list",
    "teammates.find",
    "teammates.find_by",
    "companies.list",
    "companies.find",
    "companies.find_by",
    "companies.create",
    "companies.update",
    "companies.delete",
    "companies.contacts",
    "company_properties.list",
    "company_properties.create",
    "contact_notes.list",
    "contact_notes.find",
    "contact_notes.create",
    "contact_notes.update",
    "contact_notes.delete",
    "company_notes.list",
    "company_notes.find",
    "company_notes.create",
    "company_notes.update",
    "company_notes.delete",
    "pipelines.list",
    "pipelines.find",
    "pipelines.create",
    "pipelines.update",
    "pipelines.delete",
    "stages.list",
    "stages.find",
    "stages.create",
    "stages.update",
    "stages.delete",
    "deals.list",
    "deals.find",
    "deals.find_by",
    "deals.create",
    "deals.update",
    "deals.delete",
    "articles.list",
    "articles.find",
    "articles.create",
    "articles.update",
    "articles.delete",
    "articles.search",
    "articles.settings",
    "collections.list",
    "collections.find",
    "collections.create",
    "collections.update",
    "collections.delete",
    "assets.upload",
    "news_centers.list",
    "news_centers.find",
    "news_items.list",
    "news_items.find",
    "news_items.create",
    "news_items.update",
    "news_items.delete",
    "ecommerce.stores.list",
    "ecommerce.stores.find",
    "ecommerce.stores.create",
    "ecommerce.stores.update",
    "ecommerce.customers.find",
    "ecommerce.customers.create",
    "ecommerce.customers.update",
    "ecommerce.orders.create",
    "ecommerce.orders.update",
    "ecommerce.products.find",
    "ecommerce.products.create",
    "ecommerce.products.update",
    "ecommerce.variants.find",
    "ecommerce.variants.create",
    "ecommerce.variants.update",
    "ecommerce.categories.find",
    "ecommerce.categories.create",
    "ecommerce.categories.update",
    "ecommerce.carts.create",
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
)
OPERATION_COUNT = len(EXPECTED_OPERATIONS)
_EXPECTED_CORE_CASES = tuple(f"CORE-{index:03d}" for index in range(1, 133))
_EXPECTED_BASE_RESOURCE_CASES = tuple(f"RES-{index:03d}" for index in range(1, 311))
# Each slice appends its own explicit block, supporting noncontiguous IDs.
_EXPECTED_ARTICLE_REDIRECT_CASES = (
    "RES-311",
    "RES-312",
    "RES-313",
    "RES-314",
    "RES-315",
    "RES-316",
    "RES-317",
    "RES-318",
    "RES-319",
    "RES-320",
)
_EXPECTED_CONTENTS_CASES = (
    "RES-321",
    "RES-322",
    "RES-323",
    "RES-324",
    "RES-325",
    "RES-326",
    "RES-327",
    "RES-328",
)
_EXPECTED_TICKET_READ_CASES = (
    "RES-329",
    "RES-330",
    "RES-331",
    "RES-332",
    "RES-333",
    "RES-334",
    "RES-335",
    "RES-336",
    "RES-337",
    "RES-338",
)
_EXPECTED_TICKET_SEARCH_CASES = (
    "RES-339",
    "RES-340",
)
_EXPECTED_TICKET_WRITE_CASES = (
    "RES-341",
    "RES-342",
    "RES-343",
    "RES-344",
    "RES-345",
    "RES-346",
)
_EXPECTED_TICKET_PRIVATE_CASES = (
    "RES-347",
    "RES-348",
    "RES-349",
    "RES-350",
    "RES-351",
    "RES-352",
    "RES-353",
    "RES-354",
)
_EXPECTED_TICKET_LINK_SHARE_DELETE_CASES = (
    "RES-355",
    "RES-356",
    "RES-357",
    "RES-358",
    "RES-359",
    "RES-360",
    "RES-361",
    "RES-362",
)
_EXPECTED_IDEAS_CASES = (
    "RES-363",
    "RES-364",
    "RES-365",
    "RES-366",
    "RES-367",
    "RES-368",
    "RES-369",
    "RES-370",
    "RES-371",
    "RES-372",
    "RES-373",
    "RES-374",
)
_EXPECTED_IDEA_ISSUES_CASES = (
    "RES-375",
    "RES-376",
    "RES-377",
    "RES-378",
    "RES-379",
    "RES-380",
)
_EXPECTED_ISSUE_SYNC_CASES = (
    "RES-381",
    "RES-382",
    "RES-383",
    "RES-384",
    "RES-385",
    "RES-386",
    "RES-387",
    "RES-388",
)
_EXPECTED_INSIGHTS_CASES = (
    "RES-389",
    "RES-390",
    "RES-391",
    "RES-392",
    "RES-393",
    "RES-394",
    "RES-395",
    "RES-396",
)
_EXPECTED_INSIGHT_EXTRACTION_CASES = (
    "RES-397",
    "RES-398",
    "RES-399",
    "RES-400",
)
_EXPECTED_BOARDS_CASES = (
    "RES-401",
    "RES-402",
    "RES-403",
    "RES-404",
)
_EXPECTED_ROADMAP_CASES = (
    "RES-405",
    "RES-406",
    "RES-407",
    "RES-408",
)
_EXPECTED_POSTS_CASES = (
    "RES-409",
    "RES-410",
    "RES-411",
    "RES-412",
    "RES-413",
    "RES-414",
    "RES-415",
    "RES-416",
)
_EXPECTED_POST_PUBLICATION_CASES = (
    "RES-417",
    "RES-418",
    "RES-419",
    "RES-420",
    "RES-421",
    "RES-422",
    "RES-423",
    "RES-424",
    "RES-425",
    "RES-426",
)
_EXPECTED_NEWS_SHIPPING_PREVIEW_CASES = (
    "RES-427",
    "RES-428",
)
EXPECTED_CASES = (
    _EXPECTED_CORE_CASES
    + _EXPECTED_BASE_RESOURCE_CASES
    + _EXPECTED_ARTICLE_REDIRECT_CASES
    + _EXPECTED_CONTENTS_CASES
    + _EXPECTED_TICKET_READ_CASES
    + _EXPECTED_TICKET_SEARCH_CASES
    + _EXPECTED_TICKET_WRITE_CASES
    + _EXPECTED_TICKET_PRIVATE_CASES
    + _EXPECTED_TICKET_LINK_SHARE_DELETE_CASES
    + _EXPECTED_IDEAS_CASES
    + _EXPECTED_IDEA_ISSUES_CASES
    + _EXPECTED_ISSUE_SYNC_CASES
    + _EXPECTED_INSIGHTS_CASES
    + _EXPECTED_INSIGHT_EXTRACTION_CASES
    + _EXPECTED_BOARDS_CASES
    + _EXPECTED_ROADMAP_CASES
    + _EXPECTED_POSTS_CASES
    + _EXPECTED_POST_PUBLICATION_CASES
    + _EXPECTED_NEWS_SHIPPING_PREVIEW_CASES
)
CASE_PATTERN = re.compile(r"(?:CORE|RES)-\d{3}")
_CLIENT_NON_OPERATIONS = frozenset({"DEFAULT_BASE_URL", "base_url", "close", "aclose"})
_MODES = ("sync", "async")


class ParityError(Exception):
    """Raised when the checked-in parity expectations do not hold."""


@dataclass(frozen=True)
class Inventory:
    operations: tuple[str, ...]
    cases: tuple[str, ...]


@dataclass(frozen=True)
class Implementation:
    ref: str
    is_async: bool


@dataclass(frozen=True)
class TestRecord:
    nodeid: str
    mode: str | None
    operations: tuple[str, ...]
    cases: tuple[str, ...]


@dataclass(frozen=True)
class TestCoverage:
    collected: int
    operation_tests: dict[str, dict[str, tuple[str, ...]]]


def _duplicates(values: Sequence[str]) -> list[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def _validate_inventory_completeness(inventory: Inventory, label: str) -> None:
    errors: list[str] = []
    if len(inventory.operations) != len(EXPECTED_OPERATIONS):
        errors.append(
            f"expected {len(EXPECTED_OPERATIONS)} operations, found {len(inventory.operations)}"
        )
    duplicate_operations = _duplicates(inventory.operations)
    if duplicate_operations:
        errors.append(f"duplicate operations: {', '.join(duplicate_operations)}")
    expected_operations = set(EXPECTED_OPERATIONS)
    actual_operations = set(inventory.operations)
    missing_operations = [
        operation for operation in EXPECTED_OPERATIONS if operation not in actual_operations
    ]
    extra_operations = [
        operation for operation in inventory.operations if operation not in expected_operations
    ]
    if missing_operations:
        errors.append(f"missing operations: {', '.join(missing_operations)}")
    if extra_operations:
        errors.append(f"unexpected operations: {', '.join(extra_operations)}")
    if (
        not missing_operations
        and not extra_operations
        and inventory.operations != EXPECTED_OPERATIONS
    ):
        errors.append("operation order differs from expected inventory")
    duplicate_cases = _duplicates(inventory.cases)
    if duplicate_cases:
        errors.append(f"duplicate cases: {', '.join(duplicate_cases)}")
    if len(inventory.cases) != len(EXPECTED_CASES):
        errors.append(f"expected {len(EXPECTED_CASES)} cases, found {len(inventory.cases)}")
    expected_cases = set(EXPECTED_CASES)
    actual_cases = set(inventory.cases)
    missing_cases = [case for case in EXPECTED_CASES if case not in actual_cases]
    extra_cases = [case for case in inventory.cases if case not in expected_cases]
    if missing_cases:
        errors.append(f"missing cases: {', '.join(missing_cases)}")
    if extra_cases:
        errors.append(f"unexpected cases: {', '.join(extra_cases)}")
    if not missing_cases and not extra_cases and inventory.cases != EXPECTED_CASES:
        errors.append("case order differs from expected inventory")
    if errors:
        raise ParityError(f"invalid {label}: " + "; ".join(errors))


def load_inventory(path: Path | None = None) -> Inventory:
    inventory_path = INVENTORY_PATH if path is None else Path(path)
    try:
        raw = json.loads(inventory_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ParityError(f"cannot load inventory {inventory_path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ParityError(f"invalid inventory {inventory_path}: expected an object")
    operations = raw.get("operations")
    cases = raw.get("cases")
    if not isinstance(operations, list) or not all(
        isinstance(operation, str) for operation in operations
    ):
        raise ParityError(f"invalid inventory {inventory_path}: operations must be strings")
    if not isinstance(cases, list) or not all(isinstance(case, str) for case in cases):
        raise ParityError(f"invalid inventory {inventory_path}: cases must be strings")

    duplicate_operations = _duplicates(operations)
    if duplicate_operations:
        raise ParityError(f"duplicate inventory operations: {', '.join(duplicate_operations)}")
    duplicate_cases = _duplicates(cases)
    if duplicate_cases:
        raise ParityError(f"duplicate inventory cases: {', '.join(duplicate_cases)}")

    inventory = Inventory(tuple(operations), tuple(cases))
    _validate_inventory_completeness(inventory, str(inventory_path))
    return inventory


def parse_contract(text: str) -> Inventory:
    lines = text.splitlines()
    operation_start: int | None = None
    for index, line in enumerate(lines):
        if line.strip() == "## Operation inventory":
            operation_start = index
            break
    if operation_start is None:
        raise ParityError("contract is missing the '## Operation inventory' section")

    operations: list[str] = []
    index = operation_start + 1
    while index < len(lines) and not lines[index].startswith("## "):
        line = lines[index]
        index += 1
        if not line.startswith("|"):
            continue
        first = line.split("|")[1].strip()
        if not first or first == "Operation" or set(first) <= set("-: "):
            continue
        operations.append(first)

    if not operations:
        raise ParityError("contract operation inventory has no entries")
    duplicate_operations = _duplicates(operations)
    if duplicate_operations:
        raise ParityError(f"duplicate contract operations: {', '.join(duplicate_operations)}")

    cases: list[str] = []
    for line in lines:
        if not line.startswith("|"):
            continue
        first = line.split("|")[1].strip()
        if not (first.startswith("CORE-") or first.startswith("RES-")):
            continue
        if not CASE_PATTERN.fullmatch(first):
            raise ParityError(f"invalid contract case ID: {first!r}")
        cases.append(first)

    if not cases:
        raise ParityError("contract named behavioural cases have no entries")
    duplicate_cases = _duplicates(cases)
    if duplicate_cases:
        raise ParityError(f"duplicate contract cases: {', '.join(duplicate_cases)}")

    return Inventory(tuple(operations), tuple(cases))


def compare_contract_inventory(expected: Inventory, contract: Inventory) -> None:
    differences: list[str] = []
    if expected.operations != contract.operations:
        expected_operations = set(expected.operations)
        contract_operations = set(contract.operations)
        missing = [op for op in expected.operations if op not in contract_operations]
        extra = [op for op in contract.operations if op not in expected_operations]
        if missing:
            differences.append(f"operations missing from contract: {', '.join(missing)}")
        if extra:
            differences.append(f"operations unexpected in contract: {', '.join(extra)}")
        if not missing and not extra:
            differences.append("operation order differs from inventory")
    if expected.cases != contract.cases:
        expected_cases = set(expected.cases)
        contract_cases = set(contract.cases)
        missing = [case for case in expected.cases if case not in contract_cases]
        extra = [case for case in contract.cases if case not in expected_cases]
        if missing:
            differences.append(f"cases missing from contract: {', '.join(missing)}")
        if extra:
            differences.append(f"cases unexpected in contract: {', '.join(extra)}")
        if not missing and not extra:
            differences.append("case order differs from inventory")
    if differences:
        raise ParityError("contract drift: " + "; ".join(differences))


def _implementation(value: object) -> Implementation:
    func: Any = getattr(value, "__func__", value)
    module = getattr(func, "__module__", type(value).__module__)
    qualname = getattr(func, "__qualname__", type(value).__qualname__)
    return Implementation(ref=f"{module}.{qualname}", is_async=inspect.iscoroutinefunction(func))


def _discover_on(client: object) -> dict[str, Implementation]:
    found: dict[str, Implementation] = {}

    def walk_resource(obj: object, prefix: str) -> None:
        for name in sorted(dir(obj)):
            if name.startswith("_"):
                continue
            value = getattr(obj, name)
            if inspect.isroutine(value):
                found[prefix + name] = _implementation(value)
            elif not callable(value) and type(value).__module__.startswith("gist_api.resources"):
                walk_resource(value, f"{prefix}{name}.")

    for name in sorted(dir(client)):
        if name.startswith("_") or name in _CLIENT_NON_OPERATIONS:
            continue
        value = getattr(client, name)
        if inspect.isroutine(value):
            found[f"client.{name}"] = _implementation(value)
        elif not callable(value) and type(value).__module__.startswith("gist_api.resources"):
            walk_resource(value, f"{name}.")
    return found


def discover_clients() -> dict[str, dict[str, Implementation]]:
    from gist_api import AsyncClient, Client

    sync_client = Client(access_token="parity-token")
    try:
        sync_operations = _discover_on(sync_client)
    finally:
        sync_client.close()
    async_client = AsyncClient(access_token="parity-token")
    try:
        async_operations = _discover_on(async_client)
    finally:
        asyncio.run(async_client.aclose())
    return {"sync": sync_operations, "async": async_operations}


def validate_discovery(
    inventory: Inventory, discovered: Mapping[str, Mapping[str, Implementation]]
) -> None:
    errors: list[str] = []
    expected = set(inventory.operations)
    unexpected_modes = sorted(set(discovered) - set(_MODES))
    if unexpected_modes:
        errors.append(f"unexpected client modes: {', '.join(unexpected_modes)}")
    for mode in _MODES:
        should_be_async = mode == "async"
        actual = discovered.get(mode)
        if actual is None:
            errors.append(f"missing {mode} client discovery")
            continue
        missing = [operation for operation in inventory.operations if operation not in actual]
        extra = sorted(set(actual) - expected)
        if missing:
            errors.append(f"missing {mode} operations: {', '.join(missing)}")
        if extra:
            errors.append(f"unexpected {mode} operations: {', '.join(extra)}")
        for operation in inventory.operations:
            implementation = actual.get(operation)
            if implementation is None:
                continue
            if implementation.is_async != should_be_async:
                kind = "async" if implementation.is_async else "sync"
                errors.append(
                    f"wrong asyncness for {mode} operation {operation}: "
                    f"{implementation.ref} is {kind}"
                )
    if errors:
        raise ParityError("\n".join(errors))


def _marker_values(item: Any, name: str) -> tuple[str, ...]:
    values: list[str] = []
    for marker in item.iter_markers(name):
        if len(marker.args) != 1 or not isinstance(marker.args[0], str):
            raise ParityError(f"test {item.nodeid} has malformed {name} marker: {marker.args!r}")
        values.append(marker.args[0])
    return tuple(values)


def collect_test_records(root: Path | None = None) -> list[TestRecord]:
    tests_root = ROOT if root is None else Path(root)

    class Collector:
        def __init__(self) -> None:
            self.records: list[TestRecord] = []

        def pytest_collection_finish(self, session: Any) -> None:
            records: list[TestRecord] = []
            for item in session.items:
                callspec = getattr(item, "callspec", None)
                params = getattr(callspec, "params", {}) if callspec is not None else {}
                raw_mode = params.get("mode")
                mode = raw_mode if isinstance(raw_mode, str) else None
                records.append(
                    TestRecord(
                        nodeid=item.nodeid,
                        mode=mode,
                        operations=_marker_values(item, "operation"),
                        cases=_marker_values(item, "case"),
                    )
                )
            self.records = records

    collector = Collector()
    args = [
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
        "--rootdir",
        str(tests_root),
        "-c",
        str(tests_root / "pyproject.toml"),
        str(tests_root / "tests"),
    ]
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        code = pytest.main(args, plugins=[collector])
    if code != 0:
        raise ParityError(f"pytest collection failed (exit {code}):\n{output.getvalue()}")
    return collector.records


def analyze_tests(inventory: Inventory, tests: Sequence[TestRecord]) -> TestCoverage:
    errors: list[str] = []
    expected_operations = set(inventory.operations)
    expected_cases = set(inventory.cases)
    operation_tests: dict[str, dict[str, set[str]]] = {
        mode: {operation: set() for operation in inventory.operations} for mode in _MODES
    }
    case_tests: dict[str, dict[str, set[str]]] = {
        mode: {case: set() for case in inventory.cases} for mode in _MODES
    }

    for record in tests:
        if record.mode not in _MODES:
            if record.operations or record.cases:
                errors.append(
                    f"test {record.nodeid} has invalid or missing mode in callspec.params: "
                    f"{record.mode!r}"
                )
            continue
        mode = record.mode
        for operation in record.operations:
            if operation not in expected_operations:
                errors.append(f"unknown operation marker {operation!r} on {record.nodeid}")
            else:
                operation_tests[mode][operation].add(record.nodeid)
        for case in record.cases:
            if case not in expected_cases:
                errors.append(f"unknown case marker {case!r} on {record.nodeid}")
            else:
                case_tests[mode][case].add(record.nodeid)

    for mode in _MODES:
        for operation in inventory.operations:
            if not operation_tests[mode][operation]:
                errors.append(f"uncovered operation in {mode}: {operation}")
        for case in inventory.cases:
            if not case_tests[mode][case]:
                errors.append(f"uncovered case in {mode}: {case}")

    if errors:
        raise ParityError("\n".join(errors))

    covered_operation_tests = {
        mode: {
            operation: tuple(sorted(operation_tests[mode][operation]))
            for operation in inventory.operations
        }
        for mode in _MODES
    }
    return TestCoverage(collected=len(tests), operation_tests=covered_operation_tests)


def format_report(
    inventory: Inventory,
    discovered: Mapping[str, Mapping[str, Implementation]],
    coverage: TestCoverage,
) -> str:
    lines = ["OPERATION PARITY"]
    for operation in inventory.operations:
        sync_ref = discovered["sync"][operation].ref
        async_ref = discovered["async"][operation].ref
        sync_tests = ",".join(coverage.operation_tests["sync"][operation])
        async_tests = ",".join(coverage.operation_tests["async"][operation])
        lines.append(
            f"{operation} | sync={sync_ref} | async={async_ref} | "
            f"sync_tests={sync_tests} | async_tests={async_tests}"
        )
    total_operations = len(inventory.operations)
    total_cases = len(inventory.cases)
    lines.append(
        f"SUMMARY: operations={total_operations}/{total_operations} sync, "
        f"{total_operations}/{total_operations} async; "
        f"cases={total_cases}/{total_cases} sync, {total_cases}/{total_cases} async; "
        f"collected_tests={coverage.collected}"
    )
    lines.append("PARITY OK")
    return "\n".join(lines)


def run_parity(
    inventory: Inventory,
    discovered: Mapping[str, Mapping[str, Implementation]] | None = None,
    tests: Sequence[TestRecord] | None = None,
) -> str:
    if discovered is None:
        discovered = discover_clients()
    validate_discovery(inventory, discovered)
    records = collect_test_records() if tests is None else tests
    coverage = analyze_tests(inventory, records)
    return format_report(inventory, discovered, coverage)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) > 1:
        print("usage: parity.py [path-to-contract.md]", file=sys.stderr)
        return 2
    try:
        inventory = load_inventory()
        if arguments:
            contract_path = Path(arguments[0])
            try:
                contract_text = contract_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise ParityError(f"cannot read contract {contract_path}: {exc}") from exc
            contract_inventory = parse_contract(contract_text)
            compare_contract_inventory(inventory, contract_inventory)
        output = run_parity(inventory)
    except ParityError as exc:
        print(f"PARITY FAILED: {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
