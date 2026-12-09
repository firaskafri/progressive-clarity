#!/usr/bin/env python3
"""Build website downloads from the canonical Progressive Clarity source."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import date
from pathlib import Path, PurePosixPath, PureWindowsPath

PROJECT_NAME = "progressive-clarity"
PROTOCOL_VERSION = "0.5"
SOURCE_REPOSITORY = "https://github.com/firaskafri/progressive-clarity"
PUBLIC_DOWNLOAD_BASE = (
    "https://firaskafri.com/progressive-clarity/downloads/"
)
OPENAI_MANIFEST_PATH = Path(".codex-plugin/plugin.json")
CLAUDE_MANIFEST_PATH = Path(".claude-plugin/plugin.json")
FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
MINIMUM_BUILD_PYTHON = (3, 11)
VALIDATOR_MODULE = "tools.validate_repository"
OPENAI_PACKAGER_MODULE = "tools.package_openai_plugin"
CLAUDE_PLUGIN_PACKAGER_MODULE = "tools.package_claude_plugin"
CLAUDE_SKILL_PACKAGER_MODULE = "tools.package_claude_skill"
TOOL_MODULES = {
    VALIDATOR_MODULE: Path("tools/validate_repository.py"),
    OPENAI_PACKAGER_MODULE: Path("tools/package_openai_plugin.py"),
    CLAUDE_PLUGIN_PACKAGER_MODULE: Path("tools/package_claude_plugin.py"),
    CLAUDE_SKILL_PACKAGER_MODULE: Path("tools/package_claude_skill.py"),
    "tools.package_common": Path("tools/package_common.py"),
}
WEB_FILENAMES = {
    "chatgpt-plugin": f"{PROJECT_NAME}-openai-plugin.zip",
    "claude-free-skill": f"{PROJECT_NAME}-claude-ai-skill.zip",
    "claude-plugin": f"{PROJECT_NAME}-claude-plugin.zip",
    "cursor-skill": f"{PROJECT_NAME}-skill.zip",
}
ARTIFACT_MANIFEST_NAME = "artifacts.json"
ARTIFACT_LEDGER_NAME = "artifacts-v2.json"
MANIFEST_V1_VERSION = "1.0.0"
MANIFEST_V2_VERSION = "2.0.0"
MEDIA_TYPE = "application/zip"
PACKAGE_LICENSE = "Apache-2.0"
ARTIFACT_DESCRIPTIONS = {
    "chatgpt-plugin": "ChatGPT skills-only plugin package",
    "claude-free-skill": "Claude.ai custom Skill package",
    "claude-plugin": "Claude Code plugin package",
    "cursor-skill": "Portable Cursor and Agent Skill package",
}
PACKAGE_PREFIXES = {
    "chatgpt-plugin": f"{PROJECT_NAME}-openai-plugin-",
    "claude-free-skill": f"{PROJECT_NAME}-claude-ai-skill-",
    "claude-plugin": f"{PROJECT_NAME}-claude-plugin-",
    "cursor-skill": f"{PROJECT_NAME}-agent-skill-",
}
PUBLICATION_LOCK_NAME = ".progressive-clarity-artifacts.lock"
STABLE_VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+")
RELEASE_DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")
SOURCE_COPY_IGNORES = shutil.ignore_patterns(
    ".git",
    ".pc-core",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "*.pyc",
)


def write_zip_entry(
    archive: zipfile.ZipFile,
    content: bytes,
    archive_path: str,
) -> None:
    """Write one deterministic file entry to a ZIP archive."""

    info = zipfile.ZipInfo(archive_path, FIXED_TIMESTAMP)
    info.compress_type = zipfile.ZIP_STORED
    info.external_attr = 0o100644 << 16
    info.create_system = 3
    archive.writestr(info, content)


def sha256(path: Path) -> str:
    """Return the SHA-256 digest for a file."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_release_date(value: object) -> str:
    """Return one canonical calendar date or reject alternate ISO forms."""

    if not isinstance(value, str) or not RELEASE_DATE_PATTERN.fullmatch(value):
        raise ValueError("Published release date must use YYYY-MM-DD")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Published release date must use YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise ValueError("Published release date must use YYYY-MM-DD")
    return value


def validate_stable_version(value: object, label: str) -> str:
    """Return one stable semantic version or reject alternate forms."""

    if not isinstance(value, str) or not STABLE_VERSION_PATTERN.fullmatch(value):
        raise ValueError(f"{label} must be a stable semantic version (X.Y.Z)")
    return value


def _unique_json_object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """Build one JSON object while rejecting duplicate member names."""

    parsed: dict[str, object] = {}
    for key, value in pairs:
        if key in parsed:
            raise ValueError("JSON objects must not contain duplicate members")
        parsed[key] = value
    return parsed


def _reject_json_constant(_value: str) -> object:
    """Reject non-standard NaN and infinity values."""

    raise ValueError("JSON must not contain non-standard numeric constants")


def _parse_json_object(text: str, label: str) -> dict[str, object]:
    """Parse one strict JSON object without ambiguous members."""

    try:
        value = json.loads(
            text,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    return value


def run_source_module(source_root: Path, module: str) -> str:
    """Run one canonical source tool without writing bytecode."""

    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(
        [sys.executable, "-m", module],
        cwd=source_root,
        check=True,
        env=environment,
        stdout=subprocess.PIPE,
        text=True,
    )
    print(result.stdout, end="")
    return result.stdout


def reported_archive(source_root: Path, output: str) -> Path:
    """Resolve the single safe archive path reported by a packager."""

    archive_lines = [
        line.removeprefix("archive=")
        for line in output.splitlines()
        if line.startswith("archive=")
    ]
    if len(archive_lines) != 1:
        raise RuntimeError("Packager did not report exactly one archive path")
    digest_lines = [
        line.removeprefix("archive_sha256=")
        for line in output.splitlines()
        if line.startswith("archive_sha256=")
    ]
    if len(digest_lines) != 1:
        raise RuntimeError("Packager did not report exactly one archive digest")

    relative_path = Path(archive_lines[0])
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError(f"Packager reported an unsafe archive path: {relative_path}")
    archive_path = (source_root / relative_path).resolve()
    archive_path.relative_to(source_root.resolve())
    if not archive_path.is_file():
        raise FileNotFoundError(f"Missing generated package: {archive_path}")
    if sha256(archive_path) != digest_lines[0]:
        raise ValueError(f"Packager digest mismatch: {archive_path}")
    return archive_path


def package_version_from_filename(filename: str, prefix: str) -> str:
    """Extract a stable package version from a canonical archive name."""

    suffix = ".zip"
    if not filename.startswith(prefix) or not filename.endswith(suffix):
        raise ValueError(f"Unexpected canonical archive name: {filename}")
    version = filename[len(prefix) : -len(suffix)]
    return validate_stable_version(version, "Canonical archive version")


def compatibility_artifact_record(
    artifact_id: str,
    alias_path: Path,
    package_filename: str,
    version: str,
) -> dict[str, object]:
    """Describe one current alias using the public v1 manifest contract."""

    return {
        "id": artifact_id,
        "filename": alias_path.name,
        "package_filename": package_filename,
        "version": version,
        "sha256": sha256(alias_path),
        "bytes": alias_path.stat().st_size,
    }


def release_artifact_record(
    artifact_id: str,
    versioned_path: Path,
    version: str,
) -> dict[str, object]:
    """Describe one immutable release artifact in the v2 ledger."""

    return {
        "id": artifact_id,
        "filename": versioned_path.name,
        "url": f"{PUBLIC_DOWNLOAD_BASE}{versioned_path.name}",
        "version": version,
        "description": ARTIFACT_DESCRIPTIONS[artifact_id],
        "media_type": MEDIA_TYPE,
        "license": PACKAGE_LICENSE,
        "sha256": sha256(versioned_path),
        "bytes": versioned_path.stat().st_size,
    }


def alias_record(
    artifact_id: str,
    alias_path: Path,
    target_filename: str,
    target_version: str,
) -> dict[str, object]:
    """Describe one mutable compatibility alias in the v2 ledger."""

    return {
        "id": artifact_id,
        "filename": alias_path.name,
        "url": f"{PUBLIC_DOWNLOAD_BASE}{alias_path.name}",
        "target_filename": target_filename,
        "target_version": target_version,
        "sha256": sha256(alias_path),
        "bytes": alias_path.stat().st_size,
    }


def verify_zip_safety(archive_path: Path) -> None:
    """Reject corrupt, duplicate, escaping, or non-regular ZIP entries."""

    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate ZIP entry in {archive_path.name}")
        if archive.comment:
            raise ValueError(f"ZIP comment is not allowed in {archive_path.name}")
        invalid_entry = archive.testzip()
        if invalid_entry:
            raise ValueError(
                f"Corrupt ZIP entry in {archive_path.name}: {invalid_entry}"
            )
        for info in archive.infolist():
            name = info.filename
            path = PurePosixPath(name)
            raw_parts = name.split("/")
            mode = info.external_attr >> 16
            if (
                not name
                or "\\" in name
                or "\x00" in name
                or path.is_absolute()
                or bool(PureWindowsPath(name).drive)
                or any(part in {"", ".", ".."} for part in raw_parts)
            ):
                raise ValueError(f"Unsafe ZIP path in {archive_path.name}: {path}")
            if info.is_dir() or mode & 0o170000 != 0o100000:
                raise ValueError(
                    f"Non-regular ZIP entry in {archive_path.name}: {path}"
                )


def read_archive_manifest(archive_path: Path, member: str) -> dict[str, object]:
    """Read one required UTF-8 JSON object from a verified package archive."""

    try:
        with zipfile.ZipFile(archive_path) as archive:
            raw_manifest = archive.read(member)
        manifest_text = raw_manifest.decode("utf-8")
    except (
        KeyError,
        UnicodeError,
        zipfile.BadZipFile,
    ) as exc:
        raise ValueError(
            f"Invalid package manifest {member} in {archive_path.name}"
        ) from exc
    return _parse_json_object(
        manifest_text,
        f"Package manifest {member} in {archive_path.name}",
    )


def verify_portable_archive(
    archive_path: Path,
    expected_entries: dict[str, bytes],
) -> None:
    """Verify portable archive paths, metadata, and bytes."""

    with zipfile.ZipFile(archive_path) as archive:
        if archive.namelist() != sorted(expected_entries):
            raise ValueError("Portable skill archive has an unexpected inventory")
        for name, expected_content in expected_entries.items():
            info = archive.getinfo(name)
            if (
                info.date_time != FIXED_TIMESTAMP
                or info.compress_type != zipfile.ZIP_STORED
                or info.create_system != 3
                or info.external_attr >> 16 != 0o100644
                or info.extra
                or info.comment
            ):
                raise ValueError(f"Portable skill metadata is not normalized: {name}")
            if archive.read(name) != expected_content:
                raise ValueError(f"Portable skill bytes differ from source: {name}")


def verify_package_relationships(
    archives: dict[str, Path],
    records: dict[str, dict[str, object]],
) -> None:
    """Verify package identities, versions, and shared portable skill bytes."""

    openai_archive = archives["chatgpt-plugin"]
    openai_manifest = read_archive_manifest(
        openai_archive,
        str(OPENAI_MANIFEST_PATH),
    )
    package_name = openai_manifest.get("name")
    openai_version = openai_manifest.get("version")
    skills_path = openai_manifest.get("skills")
    if (
        package_name != PROJECT_NAME
        or not isinstance(openai_version, str)
        or not isinstance(skills_path, str)
    ):
        raise ValueError(
            "OpenAI package identity does not match the public contract"
        )

    claude_manifest = read_archive_manifest(
        archives["claude-plugin"],
        str(CLAUDE_MANIFEST_PATH),
    )
    claude_version = claude_manifest.get("version")
    if (
        claude_manifest.get("name") != PROJECT_NAME
        or not isinstance(claude_version, str)
    ):
        raise ValueError(
            "Claude package identity does not match the public contract"
        )

    declared_versions = {
        "chatgpt-plugin": openai_version,
        "claude-free-skill": None,
        "claude-plugin": claude_version,
        "cursor-skill": None,
    }
    for artifact_id, declared_version in declared_versions.items():
        record = records[artifact_id]
        filename = record.get("filename")
        recorded_version = record.get("version")
        if not isinstance(filename, str) or not isinstance(recorded_version, str):
            raise ValueError(f"Artifact metadata has invalid types: {artifact_id}")
        filename_version = package_version_from_filename(
            filename,
            PACKAGE_PREFIXES[artifact_id],
        )
        if recorded_version != filename_version or (
            declared_version is not None
            and recorded_version != declared_version
        ):
            raise ValueError(
                f"Artifact version metadata mismatch: {artifact_id}"
            )

    with zipfile.ZipFile(openai_archive) as archive:
        skill_prefix = f"{skills_path.removeprefix('./')}{package_name}/"
        expected_skill_entries = {
            f"{package_name}/{Path(name).name}": archive.read(name)
            for name in archive.namelist()
            if name.startswith(skill_prefix)
        }
        if not expected_skill_entries:
            raise ValueError("OpenAI package contains no portable skill files")
    verify_portable_archive(
        archives["cursor-skill"],
        expected_skill_entries,
    )


def verify_legacy_output(output_root: Path) -> list[Path]:
    """Verify one legacy v1-only artifact set before migration."""

    manifest_path = output_root / ARTIFACT_MANIFEST_NAME
    manifest = _parse_json_object(
        manifest_path.read_text(encoding="utf-8"),
        "Artifact manifest",
    )
    artifacts = manifest.get("artifacts")
    if (
        manifest.get("schema_version") != MANIFEST_V1_VERSION
        or manifest.get("source_repository") != SOURCE_REPOSITORY
        or not isinstance(artifacts, list)
    ):
        raise ValueError("Artifact manifest has an invalid top-level contract")

    records: dict[str, dict[str, object]] = {}
    expected_record_keys = {
        "id",
        "filename",
        "package_filename",
        "version",
        "sha256",
        "bytes",
    }
    for record in artifacts:
        if (
            not isinstance(record, dict)
            or set(record) != expected_record_keys
            or not isinstance(record.get("id"), str)
            or not isinstance(record.get("package_filename"), str)
            or not isinstance(record.get("version"), str)
        ):
            raise ValueError("Artifact manifest contains an invalid record")
        records[record["id"]] = record
    if len(records) != len(artifacts) or set(records) != set(WEB_FILENAMES):
        raise ValueError("Artifact manifest does not describe every public package")

    expected_files = {ARTIFACT_MANIFEST_NAME, *WEB_FILENAMES.values()}
    output_entries = list(output_root.iterdir())
    actual_files = {path.name for path in output_entries}
    if actual_files != expected_files or any(
        path.is_symlink() or not path.is_file() for path in output_entries
    ):
        raise ValueError("Download directory inventory differs from the manifest")

    archive_paths: list[Path] = []
    for artifact_id, expected_filename in WEB_FILENAMES.items():
        record = records[artifact_id]
        if record.get("filename") != expected_filename:
            raise ValueError(f"Artifact filename mismatch: {artifact_id}")
        if (
            not isinstance(record.get("package_filename"), str)
            or not isinstance(record.get("version"), str)
            or not isinstance(record.get("sha256"), str)
            or not isinstance(record.get("bytes"), int)
            or isinstance(record.get("bytes"), bool)
        ):
            raise ValueError(f"Artifact metadata has invalid types: {artifact_id}")
        archive_path = output_root / expected_filename
        if record.get("sha256") != sha256(archive_path):
            raise ValueError(f"Artifact checksum mismatch: {artifact_id}")
        if record.get("bytes") != archive_path.stat().st_size:
            raise ValueError(f"Artifact byte-count mismatch: {artifact_id}")
        verify_zip_safety(archive_path)
        archive_paths.append(archive_path)

    relationship_records = {
        artifact_id: {
            **record,
            "filename": record["package_filename"],
        }
        for artifact_id, record in records.items()
    }
    verify_package_relationships(
        {
            artifact_id: output_root / WEB_FILENAMES[artifact_id]
            for artifact_id in WEB_FILENAMES
        },
        relationship_records,
    )
    return [*archive_paths, manifest_path]


def _records_by_id(
    records: object,
    expected_keys: set[str],
    label: str,
) -> dict[str, dict[str, object]]:
    """Return strict, uniquely keyed artifact records."""

    if not isinstance(records, list):
        raise ValueError(f"{label} must be an array")
    by_id: dict[str, dict[str, object]] = {}
    for record in records:
        if (
            not isinstance(record, dict)
            or set(record) != expected_keys
            or not isinstance(record.get("id"), str)
        ):
            raise ValueError(f"{label} contains an invalid record")
        artifact_id = record["id"]
        if artifact_id in by_id:
            raise ValueError(f"{label} contains duplicate artifact IDs")
        by_id[artifact_id] = record
    if set(by_id) != set(WEB_FILENAMES):
        raise ValueError(f"{label} does not describe every public package")
    return by_id


def _validate_release_provenance(release: dict[str, object]) -> None:
    """Validate legacy, unpublished, or published source provenance."""

    version = validate_stable_version(release["version"], "Release version")
    status = release["release_status"]
    source_ref = release["source_ref"]
    source_revision = release["source_revision"]
    release_date = release["release_date"]
    if not isinstance(status, str):
        raise ValueError("Release status must be a string")
    if status in {"legacy-unpinned", "unpublished"}:
        publication_values = (source_ref, source_revision, release_date)
        if any(value is not None for value in publication_values):
            raise ValueError(f"{status} release must not claim publication provenance")
        return
    if status != "published":
        raise ValueError(f"Unsupported release status: {status}")
    if source_ref != f"v{version}":
        raise ValueError("Published release ref must match its package version")
    if (
        not isinstance(source_revision, str)
        or not re.fullmatch(r"[a-f0-9]{40}", source_revision)
    ):
        raise ValueError("Published release revision must be a full Git SHA")
    validate_release_date(release_date)


def verify_versioned_output(
    output_root: Path,
    expected_protocol_version: str | None = PROTOCOL_VERSION,
) -> list[Path]:
    """Verify v1 compatibility metadata and the complete v2 release ledger."""

    manifest_path = output_root / ARTIFACT_MANIFEST_NAME
    ledger_path = output_root / ARTIFACT_LEDGER_NAME
    manifest = _parse_json_object(
        manifest_path.read_text(encoding="utf-8"),
        "Artifact compatibility manifest",
    )
    ledger = _parse_json_object(
        ledger_path.read_text(encoding="utf-8"),
        "Artifact release ledger",
    )
    if set(manifest) != {"schema_version", "source_repository", "artifacts"}:
        raise ValueError("Artifact compatibility manifest has invalid fields")
    if (
        manifest.get("schema_version") != MANIFEST_V1_VERSION
        or manifest.get("source_repository") != SOURCE_REPOSITORY
    ):
        raise ValueError("Artifact compatibility manifest has an invalid contract")
    compatibility_records = _records_by_id(
        manifest.get("artifacts"),
        {
            "id",
            "filename",
            "package_filename",
            "version",
            "sha256",
            "bytes",
        },
        "Artifact compatibility manifest",
    )

    expected_ledger_keys = {
        "schema_version",
        "protocol_version",
        "current_package_version",
        "source_repository",
        "releases",
        "aliases",
    }
    if set(ledger) != expected_ledger_keys:
        raise ValueError("Artifact release ledger has invalid fields")
    current_version = ledger.get("current_package_version")
    if (
        ledger.get("schema_version") != MANIFEST_V2_VERSION
        or not isinstance(ledger.get("protocol_version"), str)
        or (
            expected_protocol_version is not None
            and ledger.get("protocol_version") != expected_protocol_version
        )
        or ledger.get("source_repository") != SOURCE_REPOSITORY
    ):
        raise ValueError("Artifact release ledger has an invalid top-level contract")
    current_version = validate_stable_version(
        current_version,
        "Current package version",
    )

    releases = ledger.get("releases")
    if not isinstance(releases, list) or not releases:
        raise ValueError("Artifact release ledger must contain releases")
    release_keys = {
        "version",
        "release_status",
        "source_ref",
        "source_revision",
        "release_date",
        "artifacts",
    }
    artifact_keys = {
        "id",
        "filename",
        "url",
        "version",
        "description",
        "media_type",
        "license",
        "sha256",
        "bytes",
    }
    releases_by_version: dict[str, dict[str, object]] = {}
    versioned_paths: list[Path] = []
    release_records: dict[str, dict[str, dict[str, object]]] = {}
    for release in releases:
        if not isinstance(release, dict) or set(release) != release_keys:
            raise ValueError("Artifact release ledger contains an invalid release")
        _validate_release_provenance(release)
        version = release["version"]
        if version in releases_by_version:
            raise ValueError("Artifact release ledger contains duplicate versions")
        releases_by_version[version] = release
        records = _records_by_id(
            release["artifacts"],
            artifact_keys,
            f"Release {version}",
        )
        release_records[version] = records
        archives: dict[str, Path] = {}
        for artifact_id, record in records.items():
            filename = record.get("filename")
            if (
                not isinstance(filename, str)
                or Path(filename).name != filename
                or package_version_from_filename(
                    filename,
                    PACKAGE_PREFIXES[artifact_id],
                )
                != version
                or record.get("version") != version
                or record.get("url") != f"{PUBLIC_DOWNLOAD_BASE}{filename}"
                or record.get("description") != ARTIFACT_DESCRIPTIONS[artifact_id]
                or record.get("media_type") != MEDIA_TYPE
                or record.get("license") != PACKAGE_LICENSE
                or not isinstance(record.get("sha256"), str)
                or not re.fullmatch(r"[a-f0-9]{64}", record["sha256"])
                or not isinstance(record.get("bytes"), int)
                or isinstance(record.get("bytes"), bool)
                or record["bytes"] <= 0
            ):
                raise ValueError(f"Invalid release artifact: {version}/{artifact_id}")
            archive_path = output_root / filename
            if archive_path.is_symlink() or not archive_path.is_file():
                raise ValueError(f"Missing versioned artifact: {filename}")
            if sha256(archive_path) != record["sha256"]:
                raise ValueError(f"Versioned artifact checksum mismatch: {filename}")
            if archive_path.stat().st_size != record["bytes"]:
                raise ValueError(f"Versioned artifact byte-count mismatch: {filename}")
            verify_zip_safety(archive_path)
            archives[artifact_id] = archive_path
            versioned_paths.append(archive_path)
        verify_package_relationships(archives, records)
    if current_version not in releases_by_version:
        raise ValueError("Current package version is missing from the release ledger")

    alias_keys = {
        "id",
        "filename",
        "url",
        "target_filename",
        "target_version",
        "sha256",
        "bytes",
    }
    aliases = _records_by_id(ledger.get("aliases"), alias_keys, "Artifact aliases")
    current_records = release_records[current_version]
    alias_paths: list[Path] = []
    for artifact_id, alias in aliases.items():
        target = current_records[artifact_id]
        filename = alias.get("filename")
        alias_path = output_root / str(filename)
        target_path = output_root / str(target["filename"])
        compatibility = compatibility_records[artifact_id]
        if (
            filename != WEB_FILENAMES[artifact_id]
            or alias.get("url") != f"{PUBLIC_DOWNLOAD_BASE}{filename}"
            or alias.get("target_filename") != target["filename"]
            or alias.get("target_version") != current_version
            or alias.get("sha256") != target["sha256"]
            or alias.get("bytes") != target["bytes"]
            or compatibility.get("filename") != filename
            or compatibility.get("package_filename") != target["filename"]
            or compatibility.get("version") != current_version
            or compatibility.get("sha256") != target["sha256"]
            or compatibility.get("bytes") != target["bytes"]
        ):
            raise ValueError(f"Artifact alias metadata mismatch: {artifact_id}")
        if alias_path.is_symlink() or not alias_path.is_file():
            raise ValueError(f"Missing artifact alias: {filename}")
        if alias_path.read_bytes() != target_path.read_bytes():
            raise ValueError(f"Artifact alias bytes differ: {artifact_id}")
        alias_paths.append(alias_path)

    expected_files = {
        ARTIFACT_MANIFEST_NAME,
        ARTIFACT_LEDGER_NAME,
        *(path.name for path in versioned_paths),
        *WEB_FILENAMES.values(),
    }
    output_entries = list(output_root.iterdir())
    if {path.name for path in output_entries} != expected_files or any(
        path.is_symlink() or not path.is_file() for path in output_entries
    ):
        raise ValueError("Download directory inventory differs from both manifests")
    return [*versioned_paths, *alias_paths, ledger_path, manifest_path]


def verify_output(output_root: Path) -> list[Path]:
    """Verify either a legacy v1 set or a complete versioned release set."""

    if (output_root / ARTIFACT_LEDGER_NAME).is_file():
        return verify_versioned_output(output_root)
    return verify_legacy_output(output_root)


def public_archive_filenames(output_root: Path) -> list[str]:
    """Return verified public ZIP filenames in stable release-first order."""

    verify_output(output_root)
    ledger_path = output_root / ARTIFACT_LEDGER_NAME
    if not ledger_path.is_file():
        manifest = _parse_json_object(
            (output_root / ARTIFACT_MANIFEST_NAME).read_text(encoding="utf-8"),
            "Artifact compatibility manifest",
        )
        return [record["filename"] for record in manifest["artifacts"]]

    ledger = _parse_json_object(
        ledger_path.read_text(encoding="utf-8"),
        "Artifact release ledger",
    )
    names = [
        artifact["filename"]
        for release in ledger["releases"]
        for artifact in release["artifacts"]
    ]
    names.extend(alias["filename"] for alias in ledger["aliases"])
    return list(dict.fromkeys(names))


def _release_sort_key(release: dict[str, object]) -> tuple[int, ...]:
    """Return a numeric semantic-version key for one release record."""

    version = validate_stable_version(
        release.get("version"),
        "Package version",
    )
    return tuple(int(part) for part in version.split("."))


def release_publication_for_rebuild(
    existing_release: dict[str, object] | None,
    current_artifacts: list[dict[str, object]],
    requested_publication: dict[str, object],
) -> dict[str, object]:
    """Preserve immutable publication provenance across equivalent rebuilds."""

    if existing_release is None:
        return requested_publication
    if existing_release.get("artifacts") != current_artifacts:
        raise ValueError(
            "Existing release metadata differs for identical artifact bytes"
        )

    existing_status = existing_release.get("release_status")
    requested_status = requested_publication.get("release_status")
    if existing_status == "published":
        published_metadata = {
            key: existing_release[key]
            for key in (
                "release_status",
                "source_ref",
                "source_revision",
                "release_date",
            )
        }
        if (
            requested_status == "published"
            and requested_publication != published_metadata
        ):
            raise ValueError("Published release provenance is immutable")
        return published_metadata
    if existing_status == "unpublished" and requested_status in {
        "unpublished",
        "published",
    }:
        return requested_publication
    raise ValueError("Unsupported release provenance transition")


def reject_alias_downgrade(
    retained_releases: list[dict[str, object]],
    package_version: str,
) -> None:
    """Prevent an ordinary rebuild from repointing aliases to older bytes."""

    if not retained_releases:
        return
    highest_release = max(retained_releases, key=_release_sort_key)
    if _release_sort_key({"version": package_version}) < _release_sort_key(
        highest_release
    ):
        raise ValueError("Refusing to move current artifact aliases to an older version")


def stage_existing_releases(
    output_root: Path,
    staged_downloads: Path,
) -> list[dict[str, object]]:
    """Copy retained releases into staging or migrate one legacy v1 set."""

    entries = list(output_root.iterdir())
    if not entries:
        return []
    ledger_path = output_root / ARTIFACT_LEDGER_NAME
    if ledger_path.is_file():
        verify_versioned_output(output_root, expected_protocol_version=None)
        ledger = _parse_json_object(
            ledger_path.read_text(encoding="utf-8"),
            "Existing artifact release ledger",
        )
        releases = ledger["releases"]
        if not isinstance(releases, list):
            raise ValueError("Existing artifact release ledger has no releases")
        for release in releases:
            if not isinstance(release, dict):
                raise ValueError("Existing artifact release ledger is malformed")
            artifacts = release.get("artifacts")
            if not isinstance(artifacts, list):
                raise ValueError("Existing release has no artifact records")
            for artifact in artifacts:
                if not isinstance(artifact, dict) or not isinstance(
                    artifact.get("filename"),
                    str,
                ):
                    raise ValueError("Existing release artifact is malformed")
                filename = artifact["filename"]
                shutil.copyfile(
                    output_root / filename,
                    staged_downloads / filename,
                )
        return releases

    verify_legacy_output(output_root)
    manifest = _parse_json_object(
        (output_root / ARTIFACT_MANIFEST_NAME).read_text(encoding="utf-8"),
        "Legacy artifact manifest",
    )
    records = _records_by_id(
        manifest["artifacts"],
        {
            "id",
            "filename",
            "package_filename",
            "version",
            "sha256",
            "bytes",
        },
        "Legacy artifact manifest",
    )
    versions = {record["version"] for record in records.values()}
    if len(versions) != 1:
        raise ValueError("Legacy artifact manifest contains mixed versions")
    version = versions.pop()
    if not isinstance(version, str):
        raise ValueError("Legacy artifact version must be a string")
    migrated_artifacts: list[dict[str, object]] = []
    for artifact_id in WEB_FILENAMES:
        record = records[artifact_id]
        package_filename = record["package_filename"]
        if not isinstance(package_filename, str):
            raise ValueError("Legacy package filename must be a string")
        versioned_path = staged_downloads / package_filename
        shutil.copyfile(
            output_root / WEB_FILENAMES[artifact_id],
            versioned_path,
        )
        migrated_artifacts.append(
            release_artifact_record(
                artifact_id,
                versioned_path,
                version,
            )
        )
    return [
        {
            "version": version,
            "release_status": "legacy-unpinned",
            "source_ref": None,
            "source_revision": None,
            "release_date": None,
            "artifacts": migrated_artifacts,
        }
    ]


def prepare_source_snapshot(
    source_root: Path,
    destination: Path,
    source_ref: str | None,
    source_revision: str | None,
    release_date: str | None,
) -> dict[str, object]:
    """Copy a local draft or extract an exact published Git tag."""

    publication_values = (source_ref, source_revision, release_date)
    if all(value is None for value in publication_values):
        shutil.copytree(
            source_root,
            destination,
            ignore=SOURCE_COPY_IGNORES,
            symlinks=True,
        )
        source_symlinks = sorted(
            path.relative_to(destination).as_posix()
            for path in destination.rglob("*")
            if path.is_symlink()
        )
        if source_symlinks:
            names = ", ".join(source_symlinks)
            shutil.rmtree(destination)
            raise ValueError(f"Local source snapshot contains symlinks: {names}")
        return {
            "release_status": "unpublished",
            "source_ref": None,
            "source_revision": None,
            "release_date": None,
        }
    if any(value is None for value in publication_values):
        raise ValueError(
            "Published builds require source ref, full revision, and release date"
        )
    if (
        not isinstance(source_ref, str)
        or not re.fullmatch(rf"v{STABLE_VERSION_PATTERN.pattern}", source_ref)
        or not isinstance(source_revision, str)
        or not re.fullmatch(r"[a-f0-9]{40}", source_revision)
    ):
        raise ValueError("Published source provenance is malformed")
    validate_release_date(release_date)

    resolved = subprocess.run(
        [
            "git",
            "-C",
            str(source_root),
            "rev-parse",
            f"refs/tags/{source_ref}^{{commit}}",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ).stdout.strip()
    if resolved != source_revision:
        raise ValueError("Published source ref does not match the declared revision")
    archive_bytes = subprocess.run(
        [
            "git",
            "-C",
            str(source_root),
            "archive",
            "--format=tar",
            source_revision,
        ],
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    destination.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:") as archive:
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if (
                not member.name
                or path.is_absolute()
                or any(part in {"", ".", ".."} for part in path.parts)
                or not (member.isdir() or member.isreg())
            ):
                raise ValueError(f"Unsafe published source entry: {member.name}")
            target = destination.joinpath(*path.parts)
            target.resolve().relative_to(destination.resolve())
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise ValueError(f"Unreadable published source entry: {member.name}")
            target.write_bytes(source.read())
            target.chmod(member.mode & 0o777)
    return {
        "release_status": "published",
        "source_ref": source_ref,
        "source_revision": source_revision,
        "release_date": release_date,
    }


def build_generated_archives(
    packaged_source: Path,
    work_root: Path,
    publication: dict[str, object],
) -> tuple[str, dict[str, Path]]:
    """Build the four deterministic archives from one validated source snapshot."""

    openai_manifest = _parse_json_object(
        (packaged_source / OPENAI_MANIFEST_PATH).read_text(encoding="utf-8"),
        "OpenAI source manifest",
    )
    claude_manifest = _parse_json_object(
        (packaged_source / CLAUDE_MANIFEST_PATH).read_text(encoding="utf-8"),
        "Claude source manifest",
    )
    package_name = openai_manifest.get("name")
    package_version = openai_manifest.get("version")
    skills_path = openai_manifest.get("skills")
    if (
        package_name != PROJECT_NAME
        or not isinstance(package_version, str)
        or not STABLE_VERSION_PATTERN.fullmatch(package_version)
        or not isinstance(skills_path, str)
    ):
        raise ValueError("OpenAI plugin manifest has invalid package paths")
    if (
        claude_manifest.get("name") != package_name
        or claude_manifest.get("version") != package_version
    ):
        raise ValueError("Claude plugin manifest has invalid package identity")
    if (
        publication["release_status"] == "published"
        and publication["source_ref"] != f"v{package_version}"
    ):
        raise ValueError("Published source ref must match the package version")

    skill_root = packaged_source / skills_path.removeprefix("./") / package_name
    skill_files = sorted(path for path in skill_root.iterdir() if path.is_file())
    openai_archive = reported_archive(
        packaged_source,
        run_source_module(packaged_source, OPENAI_PACKAGER_MODULE),
    )
    claude_plugin_archive = reported_archive(
        packaged_source,
        run_source_module(packaged_source, CLAUDE_PLUGIN_PACKAGER_MODULE),
    )
    claude_skill_archive = reported_archive(
        packaged_source,
        run_source_module(packaged_source, CLAUDE_SKILL_PACKAGER_MODULE),
    )

    cursor_archive = work_root / (
        f"{package_name}-agent-skill-{package_version}.zip"
    )
    with zipfile.ZipFile(cursor_archive, "w") as archive:
        for source_file in skill_files:
            write_zip_entry(
                archive,
                source_file.read_bytes(),
                f"{package_name}/{source_file.name}",
            )
    return package_version, {
        "chatgpt-plugin": openai_archive,
        "claude-free-skill": claude_skill_archive,
        "claude-plugin": claude_plugin_archive,
        "cursor-skill": cursor_archive,
    }


def publish_generated_archives(
    output_root: Path,
    generated_archives: dict[str, Path],
    package_version: str,
    publication: dict[str, object],
) -> list[Path]:
    """Merge one current release with retained history and replace aliases."""

    lock_key = hashlib.sha256(
        str(output_root.resolve()).encode("utf-8")
    ).hexdigest()[:16]
    lock_path = (
        Path(tempfile.gettempdir()) / f"{PUBLICATION_LOCK_NAME}.{lock_key}"
    )
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(
            prefix=".downloads-",
            dir=output_root.parent,
        ) as staging_directory:
            staged_downloads = Path(staging_directory) / "downloads"
            staged_downloads.mkdir()
            retained_releases = stage_existing_releases(
                output_root,
                staged_downloads,
            )

            current_paths: dict[str, Path] = {}
            for artifact_id, source_path in generated_archives.items():
                destination = staged_downloads / source_path.name
                if destination.exists():
                    if destination.read_bytes() != source_path.read_bytes():
                        raise ValueError(
                            "Refusing to overwrite versioned artifact with "
                            f"different bytes: {destination.name}"
                        )
                else:
                    shutil.copyfile(source_path, destination)
                current_paths[artifact_id] = destination

            current_artifacts = [
                release_artifact_record(
                    artifact_id,
                    current_paths[artifact_id],
                    package_version,
                )
                for artifact_id in WEB_FILENAMES
            ]
            reject_alias_downgrade(retained_releases, package_version)
            existing_release = next(
                (
                    release
                    for release in retained_releases
                    if release.get("version") == package_version
                ),
                None,
            )
            effective_publication = release_publication_for_rebuild(
                existing_release,
                current_artifacts,
                publication,
            )
            current_release = {
                "version": package_version,
                **effective_publication,
                "artifacts": current_artifacts,
            }
            releases = [
                release
                for release in retained_releases
                if release.get("version") != package_version
            ]
            releases.append(current_release)
            releases.sort(key=_release_sort_key)

            alias_paths: dict[str, Path] = {}
            aliases: list[dict[str, object]] = []
            compatibility_artifacts: list[dict[str, object]] = []
            for artifact_id in WEB_FILENAMES:
                alias_path = staged_downloads / WEB_FILENAMES[artifact_id]
                shutil.copyfile(current_paths[artifact_id], alias_path)
                alias_paths[artifact_id] = alias_path
                aliases.append(
                    alias_record(
                        artifact_id,
                        alias_path,
                        current_paths[artifact_id].name,
                        package_version,
                    )
                )
                compatibility_artifacts.append(
                    compatibility_artifact_record(
                        artifact_id,
                        alias_path,
                        current_paths[artifact_id].name,
                        package_version,
                    )
                )

            compatibility_manifest = {
                "schema_version": MANIFEST_V1_VERSION,
                "source_repository": SOURCE_REPOSITORY,
                "artifacts": compatibility_artifacts,
            }
            release_ledger = {
                "schema_version": MANIFEST_V2_VERSION,
                "protocol_version": PROTOCOL_VERSION,
                "current_package_version": package_version,
                "source_repository": SOURCE_REPOSITORY,
                "releases": releases,
                "aliases": aliases,
            }
            staged_manifest = staged_downloads / ARTIFACT_MANIFEST_NAME
            staged_ledger = staged_downloads / ARTIFACT_LEDGER_NAME
            staged_manifest.write_text(
                json.dumps(compatibility_manifest, indent=2) + "\n",
                encoding="utf-8",
            )
            staged_ledger.write_text(
                json.dumps(release_ledger, indent=2) + "\n",
                encoding="utf-8",
            )
            verify_versioned_output(staged_downloads)

            expected_output_files = {
                path.name for path in staged_downloads.iterdir()
            }
            unexpected_files = {
                path.name
                for path in output_root.iterdir()
                if path.name not in expected_output_files
                or path.is_symlink()
                or not path.is_file()
            }
            if unexpected_files:
                unexpected = ", ".join(sorted(unexpected_files))
                raise ValueError(f"Unexpected download files: {unexpected}")

            versioned_filenames = {
                artifact["filename"]
                for release in releases
                for artifact in release["artifacts"]
                if isinstance(artifact, dict)
            }
            for filename in sorted(versioned_filenames):
                staged_path = staged_downloads / filename
                final_path = output_root / filename
                if final_path.exists():
                    if final_path.read_bytes() != staged_path.read_bytes():
                        raise ValueError(
                            f"Refusing to replace immutable artifact: {filename}"
                        )
                else:
                    os.replace(staged_path, final_path)
            for artifact_id in WEB_FILENAMES:
                os.replace(
                    alias_paths[artifact_id],
                    output_root / WEB_FILENAMES[artifact_id],
                )
            os.replace(staged_ledger, output_root / ARTIFACT_LEDGER_NAME)
            os.replace(staged_manifest, output_root / ARTIFACT_MANIFEST_NAME)
            return verify_versioned_output(output_root)


def build_page_artifacts(
    source_root: Path,
    output_root: Path,
    *,
    source_ref: str | None = None,
    source_revision: str | None = None,
    release_date: str | None = None,
) -> list[Path]:
    """Validate canonical source and publish a coherent versioned artifact set."""

    with tempfile.TemporaryDirectory(prefix="progressive-clarity-source-") as temp_dir:
        packaged_source = Path(temp_dir) / "source"
        publication = prepare_source_snapshot(
            source_root,
            packaged_source,
            source_ref,
            source_revision,
            release_date,
        )
        required_files = [
            packaged_source / path for path in TOOL_MODULES.values()
        ]
        missing_files = [path for path in required_files if not path.is_file()]
        if missing_files:
            missing = "\n".join(f"- {path}" for path in missing_files)
            raise FileNotFoundError(f"Missing canonical source files:\n{missing}")
        run_source_module(packaged_source, VALIDATOR_MODULE)
        package_version, generated_archives = build_generated_archives(
            packaged_source,
            Path(temp_dir),
            publication,
        )
        output_root.mkdir(parents=True, exist_ok=True)
        return publish_generated_archives(
            output_root,
            generated_archives,
            package_version,
            publication,
        )


def main() -> None:
    """Parse paths, build downloads, and report their hashes."""

    script_path = Path(__file__).resolve()
    page_root = script_path.parents[1]
    source_root = page_root.parent
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        type=Path,
        default=source_root,
        help="Path to the canonical Progressive Clarity repository.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=page_root / "downloads",
        help="Directory for website download archives.",
    )
    parser.add_argument(
        "--verify-output",
        action="store_true",
        help="Verify an existing output directory without rebuilding artifacts.",
    )
    parser.add_argument(
        "--list-public-files",
        action="store_true",
        help="Verify output and list every public ZIP filename.",
    )
    parser.add_argument(
        "--source-ref",
        help="Published Git tag, such as v0.4.0.",
    )
    parser.add_argument(
        "--source-revision",
        help="Full published Git commit SHA.",
    )
    parser.add_argument(
        "--release-date",
        help="Published release date in ISO YYYY-MM-DD form.",
    )
    args = parser.parse_args()

    if args.verify_output and args.list_public_files:
        parser.error("--verify-output and --list-public-files are mutually exclusive")
    publication_values = (
        args.source_ref,
        args.source_revision,
        args.release_date,
    )
    if (args.verify_output or args.list_public_files) and any(
        value is not None for value in publication_values
    ):
        parser.error(
            "Publication arguments are not valid with read-only output modes"
        )
    if not (args.verify_output or args.list_public_files) and any(
        value is not None for value in publication_values
    ) and not all(value is not None for value in publication_values):
        parser.error(
            "Published builds require source ref, full revision, and release date"
        )
    if args.list_public_files:
        for filename in public_archive_filenames(args.output.resolve()):
            print(filename)
        return
    if args.verify_output:
        artifacts = verify_output(args.output.resolve())
    else:
        if sys.version_info < MINIMUM_BUILD_PYTHON:
            required = ".".join(map(str, MINIMUM_BUILD_PYTHON))
            raise RuntimeError(f"Python {required}+ is required to build artifacts")
        artifacts = build_page_artifacts(
            args.source.resolve(),
            args.output.resolve(),
            source_ref=args.source_ref,
            source_revision=args.source_revision,
            release_date=args.release_date,
        )
    for artifact in artifacts:
        print(
            f"{artifact.name} sha256={sha256(artifact)} "
            f"bytes={artifact.stat().st_size}"
        )


if __name__ == "__main__":
    main()
