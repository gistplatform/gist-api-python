from __future__ import annotations

import importlib.util
import io
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
RELEASE_PATH = ROOT / "scripts" / "release.py"
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
RELEASE_WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"

CHANGELOG = """# Changelog

## 1.0.1 (unreleased)

Future notes.

## 1.0.0 (2026-12-18)

### Added

- First thing.

### Fixed

- Second thing.

## 0.9.0 (2026-01-01)

Old notes.
"""

NOTES = "### Added\n\n- First thing.\n\n### Fixed\n\n- Second thing."


def load_release() -> ModuleType:
    assert RELEASE_PATH.is_file(), f"missing release script at {RELEASE_PATH}"
    spec = importlib.util.spec_from_file_location("gist_release", RELEASE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    return module


def make_release_root(
    tmp_path: Path,
    *,
    project_version: str = "1.0.0",
    source_version: str = "1.0.0",
    changelog: str = CHANGELOG,
) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "gist-sdk"\nversion = "{project_version}"\n',
        encoding="utf-8",
    )
    package = tmp_path / "src" / "gist_api"
    package.mkdir(parents=True)
    (package / "_version.py").write_text(
        f'"""Package version."""\n\n__version__ = "{source_version}"\n',
        encoding="utf-8",
    )
    (tmp_path / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return tmp_path


def metadata(version: str, dependencies: list[str] | None = None) -> str:
    lines = [
        "Metadata-Version: 2.5",
        "Name: gist-sdk",
        f"Version: {version}",
        "Requires-Python: >=3.10",
    ]
    for dependency in dependencies if dependencies is not None else ["httpx>=0.27"]:
        lines.append(f"Requires-Dist: {dependency}")
    return "\n".join(lines) + "\n"


def wheel_entries(version: str = "1.0.0", dependencies: list[str] | None = None) -> dict[str, str]:
    dist_info = f"gist_sdk-{version}.dist-info"
    return {
        "gist_api/__init__.py": '"""Gist API."""\n',
        "gist_api/py.typed": "",
        "gist_api/resources/__init__.py": "",
        f"{dist_info}/METADATA": metadata(version, dependencies),
        f"{dist_info}/WHEEL": "Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{dist_info}/RECORD": "",
        f"{dist_info}/licenses/LICENSE": "MIT License\n",
    }


def sdist_entries(version: str = "1.0.0", dependencies: list[str] | None = None) -> dict[str, str]:
    prefix = f"gist_sdk-{version}"
    return {
        f"{prefix}/pyproject.toml": '[project]\nname = "gist-sdk"\nversion = "1.0.0"\n',
        f"{prefix}/PKG-INFO": metadata(version, dependencies),
        f"{prefix}/README.md": "# gist-sdk\n",
        f"{prefix}/CHANGELOG.md": CHANGELOG,
        f"{prefix}/LICENSE": "MIT License\n",
        f"{prefix}/src/gist_api/__init__.py": '"""Gist API."""\n',
        f"{prefix}/src/gist_api/py.typed": "",
    }


def write_wheel(path: Path, entries: dict[str, str]) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        for name, contents in entries.items():
            archive.writestr(name, contents)


def write_sdist(path: Path, entries: dict[str, str]) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for name, contents in entries.items():
            data = contents.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


def make_dist(
    tmp_path: Path,
    *,
    version: str = "1.0.0",
    wheel: dict[str, str] | None = None,
    sdist: dict[str, str] | None = None,
) -> Path:
    dist = tmp_path / "dist"
    dist.mkdir(parents=True)
    (dist / ".gitignore").write_text("*\n", encoding="utf-8")
    write_wheel(dist / f"gist_sdk-{version}-py3-none-any.whl", wheel or wheel_entries(version))
    write_sdist(dist / f"gist_sdk-{version}.tar.gz", sdist or sdist_entries(version))
    return dist


def test_release_guard_accepts_current_repository() -> None:
    release = load_release()
    info = release.check_release(ROOT, "v1.1.0")

    assert info.version == "1.1.0"
    assert info.date == "2026-12-29"
    assert info.tag == "v1.1.0"
    assert info.notes
    assert "## 1.1.0" not in info.notes
    assert "### Added" in info.notes


def test_release_guard_extracts_only_the_matching_section(tmp_path: Path) -> None:
    release = load_release()
    root = make_release_root(tmp_path)

    info = release.check_release(root, "v1.0.0")

    assert info.notes == NOTES
    assert "Future notes" not in info.notes
    assert "Old notes" not in info.notes


@pytest.mark.parametrize("tag", ["v1.0.1", "1.0.0", "v1.0.0-rc1", "v1.0.00"])
def test_release_guard_rejects_tag_mismatch(tmp_path: Path, tag: str) -> None:
    release = load_release()
    root = make_release_root(tmp_path)

    with pytest.raises(release.ReleaseError, match="tag"):
        release.check_release(root, tag)


@pytest.mark.parametrize(
    ("project_version", "source_version"),
    [("1.0.1", "1.0.0"), ("1.0.0", "1.0.1")],
)
def test_release_guard_rejects_package_and_source_version_mismatch(
    tmp_path: Path, project_version: str, source_version: str
) -> None:
    release = load_release()
    root = make_release_root(
        tmp_path,
        project_version=project_version,
        source_version=source_version,
    )

    with pytest.raises(release.ReleaseError, match="version"):
        release.check_release(root, f"v{project_version}")


@pytest.mark.parametrize(
    "changelog",
    [
        "# Changelog\n\n## 0.9.0 (2026-01-01)\n\nOld notes.\n",
        "# Changelog\n\n## 1.0.0\n\n- Undated.\n",
        "# Changelog\n\n## 1.0.0 (unreleased)\n\n- Undated.\n",
        "# Changelog\n\n## 1.0.0 (2026-02-30)\n\n- Bad date.\n",
        "# Changelog\n\n## 1.0.0 (2026-12-18)\n\n## 1.0.1 (2026-12-19)\n\nNext.\n",
    ],
)
def test_release_guard_rejects_missing_undated_or_empty_changelog_section(
    tmp_path: Path, changelog: str
) -> None:
    release = load_release()
    root = make_release_root(tmp_path, changelog=changelog)

    with pytest.raises(release.ReleaseError):
        release.check_release(root, "v1.0.0")


def test_release_guard_rejects_duplicate_changelog_sections(tmp_path: Path) -> None:
    release = load_release()
    root = make_release_root(
        tmp_path,
        changelog=(
            "# Changelog\n\n## 1.0.0 (2026-12-18)\n\nFirst.\n\n## 1.0.0 (2026-12-18)\n\nSecond.\n"
        ),
    )

    with pytest.raises(release.ReleaseError, match="duplicate"):
        release.check_release(root, "v1.0.0")


def test_release_guard_cli_writes_notes_only_on_success(tmp_path: Path) -> None:
    release = load_release()
    root = make_release_root(tmp_path)
    notes_path = tmp_path / "notes.md"

    code = release.main(
        [
            "check",
            "--tag",
            "v1.0.0",
            "--root",
            str(root),
            "--notes-file",
            str(notes_path),
        ]
    )

    assert code == 0
    assert notes_path.read_text(encoding="utf-8") == NOTES + "\n"

    failed_notes = tmp_path / "failed-notes.md"
    failed_notes.write_text("keep me\n", encoding="utf-8")
    code = release.main(
        [
            "check",
            "--tag",
            "v1.0.1",
            "--root",
            str(root),
            "--notes-file",
            str(failed_notes),
        ]
    )

    assert code == 1
    assert failed_notes.read_text(encoding="utf-8") == "keep me\n"


def test_inspect_distributions_accepts_allowlisted_wheel_and_sdist(tmp_path: Path) -> None:
    release = load_release()
    root = make_release_root(tmp_path)
    dist = make_dist(tmp_path)

    checked = release.inspect_distributions(dist, root)

    assert {Path(path).name for path in checked} == {
        "gist_sdk-1.0.0-py3-none-any.whl",
        "gist_sdk-1.0.0.tar.gz",
    }


@pytest.mark.parametrize(
    ("unexpected_name", "builder"),
    [
        ("tests/test_readme.py", "wheel"),
        ("gist_api/__pycache__/client.cpython-314.pyc", "wheel"),
        (".env", "sdist"),
        ("gist_sdk-1.0.0/scripts/smoke.py", "sdist"),
        ("gist_sdk-1.0.0/tests/test_release.py", "sdist"),
        ("gist_sdk-1.0.0/.gitignore", "sdist"),
        ("gist_sdk-1.0.0/uv.lock", "sdist"),
    ],
)
def test_inspect_distributions_rejects_unexpected_entries(
    tmp_path: Path, unexpected_name: str, builder: str
) -> None:
    release = load_release()
    root = make_release_root(tmp_path)
    if builder == "wheel":
        wheel = wheel_entries()
        wheel[unexpected_name] = "unexpected\n"
        dist = make_dist(tmp_path, wheel=wheel)
    else:
        sdist = sdist_entries()
        sdist[unexpected_name] = "unexpected\n"
        dist = make_dist(tmp_path, sdist=sdist)

    with pytest.raises(release.ReleaseError):
        release.inspect_distributions(dist, root)


def test_inspect_distributions_requires_py_typed_and_only_httpx_dependency(tmp_path: Path) -> None:
    release = load_release()
    root = make_release_root(tmp_path)

    missing_py_typed = wheel_entries()
    del missing_py_typed["gist_api/py.typed"]
    with pytest.raises(release.ReleaseError, match="py\\.typed"):
        release.inspect_distributions(make_dist(tmp_path / "missing", wheel=missing_py_typed), root)

    extra_dependency = sdist_entries()
    extra_dependency["gist_sdk-1.0.0/PKG-INFO"] = metadata("1.0.0", ["httpx>=0.27", "requests>=2"])
    with pytest.raises(release.ReleaseError, match="httpx"):
        release.inspect_distributions(make_dist(tmp_path / "extra", sdist=extra_dependency), root)


def test_inspect_distributions_cli_fails_on_invalid_archive(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    release = load_release()
    root = make_release_root(tmp_path)
    wheel = wheel_entries()
    wheel["tests/test_smoke.py"] = "unexpected\n"
    dist = make_dist(tmp_path, wheel=wheel)

    code = release.main(["inspect-dist", str(dist), "--root", str(root)])
    captured = capsys.readouterr()

    assert code == 1
    assert "unexpected" in captured.err


def test_pyproject_distribution_metadata_and_allowlists() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert 'name = "gist-sdk"' in text
    assert 'version = "1.1.0"' in text
    assert 'readme = "README.md"' in text
    assert 'requires-python = ">=3.10"' in text
    assert 'license = "MIT"' in text
    assert 'license-files = ["LICENSE"]' in text
    assert 'dependencies = ["httpx>=0.27"]' in text
    assert 'requires = ["hatchling"]' in text
    assert 'build-backend = "hatchling.build"' in text
    assert 'packages = ["src/gist_api"]' in text
    assert "README.md" in text.split("[tool.hatch.build.targets.sdist]", 1)[1]
    assert "CHANGELOG.md" in text.split("[tool.hatch.build.targets.sdist]", 1)[1]
    assert "LICENSE" in text.split("[tool.hatch.build.targets.sdist]", 1)[1]
    assert "scripts/sdist_hook.py" in text.split("[tool.hatch.build.targets.sdist]", 1)[1]


def test_license_and_changelog_match_release() -> None:
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License\n")
    assert "Copyright (c) 2022 Gist" in license_text
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## 1.0.0 (2026-12-18)" in changelog


def test_workflows_cover_required_checks_without_live_calls_or_secrets() -> None:
    assert CI_WORKFLOW.is_file(), "missing CI workflow"
    assert RELEASE_WORKFLOW.is_file(), "missing release workflow"
    ci = CI_WORKFLOW.read_text(encoding="utf-8")
    release = RELEASE_WORKFLOW.read_text(encoding="utf-8")

    for workflow in (ci, release):
        assert "uv sync --locked" in workflow
        assert "ruff check ." in workflow
        assert "ruff format --check ." in workflow
        assert "mypy --strict src" in workflow
        assert "uv run pytest" in workflow
        assert "scripts/parity.py" in workflow
        assert "uv build" in workflow
        assert "scripts/release.py inspect-dist" in workflow
        for version in ('"3.10"', '"3.14"', '"3.15"'):
            assert version in workflow
        assert "smoke.py" not in workflow
        assert "GIST_API_KEY" not in workflow
        assert "password" not in workflow.lower()
        assert "permissions:" in workflow
        assert "contents: read" in workflow

    assert "scripts/release.py check --tag" in release
    assert "notes-file" in release
    assert "pypa/gh-action-pypi-publish" in release
    assert "id-token: write" in release
    assert "gh release create" in release
    assert "contents: write" in release
    assert "tags:" in release
    assert '"v*"' in release


def test_release_job_has_repository_without_checkout():
    job = RELEASE_WORKFLOW.read_text().split("  github-release:", 1)[1]
    assert "GH_REPO: ${{ github.repository }}" in job
    assert "--verify-tag" in job
    for workflow in (CI_WORKFLOW, RELEASE_WORKFLOW):
        assert 'gist_api.__version__ == version("gist-sdk")' in workflow.read_text()
