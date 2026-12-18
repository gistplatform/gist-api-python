#!/usr/bin/env python3
"""Release guard and distribution checks for gist-api."""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
import tarfile
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

try:  # pragma: no cover - hatchling is installed only in the isolated build environment
    from hatchling.builders.hooks.plugin.interface import BuildHookInterface
except ImportError:  # pragma: no cover

    class BuildHookInterface:  # type: ignore[no-redef]
        pass


class CustomBuildHook(BuildHookInterface):
    """Keep hatchling from force-including the repository .gitignore in the sdist."""

    PLUGIN_NAME = "custom"

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        force_include = build_data.get("force_include")
        if isinstance(force_include, dict):
            for source in list(force_include):
                if os.path.basename(source) == ".gitignore":
                    force_include.pop(source)


class ReleaseError(Exception):
    """Raised when release metadata or built distributions are invalid."""


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag: str
    date: str
    notes: str


_PROJECT_VERSION = re.compile(r'^\s*version\s*=\s*"([^"]*)"\s*(?:#.*)?$')
_LIBRARY_FILE = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*/)*[A-Za-z_][A-Za-z0-9_]*\.py$")
_DIST_FILES = frozenset({"README.md", "CHANGELOG.md", "LICENSE"})
_WHEEL_DIST_INFO = frozenset({"METADATA", "WHEEL", "RECORD", "LICENSE", "licenses/LICENSE"})
_SDIST_METADATA = frozenset({"pyproject.toml", "PKG-INFO", "README.md", "CHANGELOG.md", "LICENSE"})


def _read_text(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReleaseError(f"cannot read {label} at {path}: {exc}") from exc


def _project_version(text: str) -> str:
    section: str | None = None
    versions: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            continue
        if section == "project":
            match = _PROJECT_VERSION.match(line)
            if match:
                versions.append(match.group(1))
    if len(versions) != 1 or not versions[0]:
        raise ReleaseError("pyproject.toml must define exactly one [project] version")
    return versions[0]


def _source_version(text: str) -> str:
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        raise ReleaseError(f"cannot parse source version file: {exc}") from exc
    values: list[object] = []
    for node in tree.body:
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
        if not any(
            isinstance(target, ast.Name) and target.id == "__version__" for target in targets
        ):
            continue
        try:
            values.append(ast.literal_eval(node.value))  # type: ignore[arg-type]
        except (ValueError, TypeError) as exc:
            raise ReleaseError("source __version__ must be a string literal") from exc
    if len(values) != 1 or not isinstance(values[0], str) or not values[0].strip():
        raise ReleaseError("source must define exactly one string __version__")
    return values[0]


def _changelog_section(text: str, version: str) -> tuple[str, str]:
    sections: list[tuple[str, list[str]]] = []
    heading: str | None = None
    body: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, body))
            heading = line[3:].strip()
            body = []
        elif heading is not None:
            body.append(line)
    if heading is not None:
        sections.append((heading, body))

    matches: list[tuple[str, str | None, list[str]]] = []
    for heading_text, section_body in sections:
        match = re.fullmatch(r"(\S+)(?:\s+\((.*)\))?", heading_text)
        if match is None or match.group(1) != version:
            continue
        matches.append((heading_text, match.group(2), section_body))
    if not matches:
        raise ReleaseError(f"CHANGELOG.md has no section for {version}")
    if len(matches) > 1:
        raise ReleaseError(f"CHANGELOG.md has duplicate sections for {version}")
    _, raw_date, section_body = matches[0]
    if raw_date is None:
        raise ReleaseError(
            f"CHANGELOG.md section for {version} must be dated, for example "
            f"'## {version} (YYYY-MM-DD)'"
        )
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date) is None:
        raise ReleaseError(f"CHANGELOG.md section for {version} has invalid date {raw_date!r}")
    try:
        date.fromisoformat(raw_date)
    except ValueError as exc:
        raise ReleaseError(
            f"CHANGELOG.md section for {version} has invalid date {raw_date!r}"
        ) from exc
    notes = "\n".join(section_body).strip()
    if not notes:
        raise ReleaseError(f"CHANGELOG.md section for {version} is empty")
    return raw_date, notes


def check_release(root: Path, tag: str) -> ReleaseInfo:
    root = Path(root)
    project_version = _project_version(_read_text(root / "pyproject.toml", "pyproject.toml"))
    source_version = _source_version(
        _read_text(root / "src" / "gist_api" / "_version.py", "src/gist_api/_version.py")
    )
    if project_version != source_version:
        raise ReleaseError(
            f"pyproject.toml version {project_version} does not match "
            f"source version {source_version}"
        )
    expected_tag = f"v{project_version}"
    if tag != expected_tag:
        raise ReleaseError(f"tag {tag} does not match expected release tag {expected_tag}")
    release_date, notes = _changelog_section(
        _read_text(root / "CHANGELOG.md", "CHANGELOG.md"), project_version
    )
    return ReleaseInfo(version=project_version, tag=tag, date=release_date, notes=notes)


def write_notes(info: ReleaseInfo, path: Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(info.notes + "\n", encoding="utf-8")


def _check_metadata(text: str, version: str, label: str) -> None:
    headers: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.strip() == "":
            break
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers.setdefault(key.strip().lower(), []).append(value.strip())
    if headers.get("name") != ["gist-api"]:
        raise ReleaseError(f"{label} metadata must name the package gist-api")
    if headers.get("version") != [version]:
        raise ReleaseError(f"{label} metadata version must be {version}")
    if headers.get("requires-python") != [">=3.10"]:
        raise ReleaseError(f"{label} metadata must require Python >=3.10")
    dependencies = headers.get("requires-dist", [])
    if len(dependencies) != 1 or not dependencies[0].lower().startswith("httpx"):
        raise ReleaseError(f"{label} metadata must declare httpx as its only runtime dependency")


def _validate_archive_name(name: str, label: str) -> None:
    if (
        not name
        or name.startswith("/")
        or "\\" in name
        or any(part in {"", ".", ".."} for part in name.rstrip("/").split("/"))
    ):
        raise ReleaseError(f"{label} contains an unsafe entry {name!r}")


def _is_library_file(prefix: str, name: str) -> bool:
    if not name.startswith(prefix):
        return False
    relative = name[len(prefix) :]
    if relative == "py.typed":
        return True
    parts = relative.split("/")
    if any(part == "__pycache__" or part.startswith(".") for part in parts):
        return False
    return _LIBRARY_FILE.fullmatch(relative) is not None


def _inspect_wheel(path: Path, version: str) -> None:
    label = path.name
    if label != f"gist_api-{version}-py3-none-any.whl":
        raise ReleaseError(f"unexpected wheel filename {label}")
    dist_info = f"gist_api-{version}.dist-info/"
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            metadata_text = archive.read(f"{dist_info}METADATA").decode("utf-8")
    except (OSError, zipfile.BadZipFile, KeyError, UnicodeDecodeError) as exc:
        raise ReleaseError(f"invalid wheel {label}: {exc}") from exc

    _check_metadata(metadata_text, version, label)
    entries: set[str] = set()
    for name in names:
        _validate_archive_name(name, label)
        if name in entries:
            raise ReleaseError(f"{label} contains duplicate entry {name!r}")
        entries.add(name)
        if name in _DIST_FILES:
            continue
        if _is_library_file("gist_api/", name):
            continue
        if name.startswith(dist_info) and name[len(dist_info) :] in _WHEEL_DIST_INFO:
            continue
        raise ReleaseError(f"{label} contains unexpected entry {name!r}")

    required = {
        "gist_api/__init__.py",
        "gist_api/py.typed",
        f"{dist_info}METADATA",
        f"{dist_info}WHEEL",
        f"{dist_info}RECORD",
    }
    missing = sorted(required - entries)
    if missing:
        raise ReleaseError(f"{label} is missing required entries: {', '.join(missing)}")
    if not any(f"{dist_info}{name}" in entries for name in ("LICENSE", "licenses/LICENSE")):
        raise ReleaseError(f"{label} is missing the LICENSE file")


def _inspect_sdist(path: Path, version: str) -> None:
    label = path.name
    if label != f"gist_api-{version}.tar.gz":
        raise ReleaseError(f"unexpected source archive filename {label}")
    prefix = f"gist_api-{version}/"
    entries: set[str] = set()
    pkg_info: str | None = None
    try:
        with tarfile.open(path, "r:gz") as archive:
            for member in archive.getmembers():
                name = member.name
                _validate_archive_name(name, label)
                if not name.startswith(prefix):
                    raise ReleaseError(f"{label} contains unexpected entry {name!r}")
                relative = name[len(prefix) :]
                if member.isdir():
                    continue
                if relative in _SDIST_METADATA or _is_library_file("src/gist_api/", relative):
                    if relative in entries:
                        raise ReleaseError(f"{label} contains duplicate entry {name!r}")
                    entries.add(relative)
                    if relative == "PKG-INFO":
                        stream = archive.extractfile(member)
                        if stream is not None:
                            pkg_info = stream.read().decode("utf-8")
                else:
                    raise ReleaseError(f"{label} contains unexpected entry {name!r}")
    except (OSError, tarfile.TarError, UnicodeDecodeError) as exc:
        raise ReleaseError(f"invalid source archive {label}: {exc}") from exc

    required = {
        "pyproject.toml",
        "PKG-INFO",
        "README.md",
        "CHANGELOG.md",
        "LICENSE",
        "src/gist_api/__init__.py",
        "src/gist_api/py.typed",
    }
    missing = sorted(required - entries)
    if missing:
        raise ReleaseError(f"{label} is missing required entries: {', '.join(missing)}")
    if pkg_info is None:
        raise ReleaseError(f"{label} is missing PKG-INFO metadata")
    _check_metadata(pkg_info, version, label)


def inspect_distributions(dist_dir: Path, root: Path = ROOT) -> list[str]:
    directory = Path(dist_dir)
    root = Path(root)
    project_version = _project_version(_read_text(root / "pyproject.toml", "pyproject.toml"))
    source_version = _source_version(
        _read_text(root / "src" / "gist_api" / "_version.py", "src/gist_api/_version.py")
    )
    if project_version != source_version:
        raise ReleaseError(
            f"pyproject.toml version {project_version} does not match "
            f"source version {source_version}"
        )
    version = project_version
    if not directory.is_dir():
        raise ReleaseError(f"distribution directory not found: {directory}")
    wheel_name = f"gist_api-{version}-py3-none-any.whl"
    sdist_name = f"gist_api-{version}.tar.gz"
    actual = sorted(
        entry.name
        for entry in directory.iterdir()
        if not (entry.is_file() and entry.name == ".gitignore")
    )
    expected = sorted([wheel_name, sdist_name])
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        details: list[str] = []
        if missing:
            details.append("missing: " + ", ".join(missing))
        if unexpected:
            details.append("unexpected files: " + ", ".join(unexpected))
        raise ReleaseError(f"invalid distribution directory {directory}: " + "; ".join(details))
    _inspect_wheel(directory / wheel_name, version)
    _inspect_sdist(directory / sdist_name, version)
    return [wheel_name, sdist_name]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    check = subparsers.add_parser("check", help="check tag, versions and dated changelog")
    check.add_argument("--tag", required=True)
    check.add_argument("--root", type=Path, default=ROOT)
    check.add_argument("--notes-file", type=Path)
    inspect = subparsers.add_parser("inspect-dist", help="validate built wheel and sdist files")
    inspect.add_argument("dist_dir", type=Path)
    inspect.add_argument("--root", type=Path, default=ROOT)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        if args.command == "check":
            info = check_release(args.root, args.tag)
            if args.notes_file is not None:
                write_notes(info, args.notes_file)
            print(f"release {info.tag} matches version {info.version} ({info.date})")
            return 0
        checked = inspect_distributions(args.dist_dir, args.root)
        print("distributions OK: " + ", ".join(checked))
        return 0
    except ReleaseError as exc:
        print(f"release check failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
