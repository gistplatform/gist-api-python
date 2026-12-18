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
    assert len(operations) == 130
    assert len(set(operations)) == 130
    assert len(cases) == 442
    assert len(set(cases)) == 442
    expected_cases = [f"CORE-{index:03d}" for index in range(1, 133)]
    expected_cases += [f"RES-{index:03d}" for index in range(1, 311)]
    assert set(cases) == set(expected_cases)
    assert {
        "client.token_info",
        "contact_notes.list",
        "company_notes.list",
        "ecommerce.stores.list",
        "ecommerce.carts.delete",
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
    assert "operations=130/130 sync, 130/130 async" in output
    assert "cases=442/442 sync, 442/442 async" in output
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
