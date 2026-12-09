"""Name: Progressive Clarity website artifact verification suite.

Description: Exercises compatibility and release manifests, retained immutable
artifacts, monotonic mutable aliases, archive integrity, version coherence,
canonical-source byte equivalence, strict release identity types, immutable
publication provenance, serialized concurrent publication, packager-path
confinement, and source-snapshot hygiene including symlink confinement.
Assumptions: The checked-in website downloads retain prior releases and expose
current 0.5.1 aliases synchronized from canonical source.
Expectations: Coherent releases pass and tampering, unsafe paths or symlinks,
false provenance, or incompatible aliases fail closed.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest import mock

import sync_downloads
from sync_downloads import (
    SOURCE_COPY_IGNORES,
    WEB_FILENAMES,
    build_page_artifacts,
    prepare_source_snapshot,
    public_archive_filenames,
    reject_alias_downgrade,
    release_publication_for_rebuild,
    reported_archive,
    validate_release_date,
    verify_zip_safety,
    verify_output,
    write_zip_entry,
)

PACKAGE_VERSION = "0.5.1"
EXPECTED_RELEASE_VERSIONS = (
    "0.3.1",
    "0.3.2",
    "0.4.0",
    "0.4.1",
    "0.4.2",
    "0.4.3",
    "0.4.4",
    "0.5.0",
    PACKAGE_VERSION,
)
EXPECTED_PUBLIC_ARCHIVE_COUNT = (
    len(EXPECTED_RELEASE_VERSIONS) * len(WEB_FILENAMES)
    + len(WEB_FILENAMES)
)
CANONICAL_SOURCE_ROOT = Path(__file__).resolve().parents[2]


def _read_json(path: Path) -> dict[str, Any]:
    """Read one mutable JSON test fixture."""

    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _write_json(path: Path, value: dict[str, Any]) -> None:
    """Write one mutable JSON test fixture in repository format."""

    path.write_text(
        json.dumps(value, indent=2) + "\n",
        encoding="utf-8",
    )


class SyncDownloadsTests(unittest.TestCase):
    """Name: Website artifact publication checks.

    Description: Verifies source-copy exclusions and symlink confinement,
    complete retained releases, alias compatibility and monotonicity, package
    metadata, canonical-source byte equivalence, stable release identities,
    immutable published provenance, exclusive publication locking, ZIP safety,
    and packager paths.
    Assumptions: artifacts-v2.json is canonical while artifacts.json preserves
    the public v1 compatibility contract.
    Expectations: Verification accepts reproducible exact output and rejects
    malformed release identities, modified bytes, false provenance, escaping
    symlinks, or paths outside the canonical source snapshot.
    """

    def setUp(self) -> None:
        """Name: Isolated artifact fixture.

        Description: Copies the public downloads into a temporary directory.
        Assumptions: Repository downloads are small regular files.
        Expectations: Each test can mutate its own copy without shared state.
        """
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.output_root = Path(self.temporary_directory.name) / "downloads"
        source_root = Path(__file__).resolve().parents[1] / "downloads"
        shutil.copytree(source_root, self.output_root)

    def test_checked_in_artifacts_verify(self) -> None:
        """Name: Canonical website downloads.

        Description: Verifies the complete copied artifact set.
        Assumptions: The v2 ledger describes all releases and current aliases.
        Expectations: Verification returns every checked-in download file once.
        """
        verified = verify_output(self.output_root)
        expected = set(self.output_root.iterdir())
        self.assertEqual(set(verified), expected)
        self.assertEqual(len(verified), len(expected))

    def test_checked_in_release_matches_canonical_source(self) -> None:
        """Name: Canonical source and website byte equivalence.

        Description: Rebuilds the current published package from its pinned
        source tag against an isolated copy of every checked-in website download.
        Assumptions: The sibling canonical source contains the published tag
        recorded in the v2 ledger; its main branch may have moved on.
        Expectations: Rebuilding succeeds without changing any checked-in
        archive, alias, or manifest byte.
        """
        ledger = _read_json(self.output_root / "artifacts-v2.json")
        version = ledger["current_package_version"]
        release = next(
            entry for entry in ledger["releases"] if entry["version"] == version
        )
        self.assertEqual(release["release_status"], "published")
        before = {
            path.name: path.read_bytes()
            for path in self.output_root.iterdir()
        }
        build_page_artifacts(
            CANONICAL_SOURCE_ROOT,
            self.output_root,
            source_ref=release["source_ref"],
            source_revision=release["source_revision"],
            release_date=release["release_date"],
        )
        after = {
            path.name: path.read_bytes()
            for path in self.output_root.iterdir()
        }
        self.assertEqual(after, before)

    def test_source_snapshot_excludes_local_runtime_directories(self) -> None:
        """Name: Canonical source snapshot exclusions.

        Description: Applies source-copy rules to local virtualenv and state dirs.
        Assumptions: Neither directory is a canonical package input.
        Expectations: Both are ignored while tracked source remains copyable.
        """
        ignored = SOURCE_COPY_IGNORES(
            Path("/source"),
            [".git", ".pc-core", ".venv", "README.md"],
        )
        self.assertEqual(ignored, {".git", ".pc-core", ".venv"})

    def test_local_source_snapshot_rejects_symlinks(self) -> None:
        """Name: Local source symlink confinement.

        Description: Copies a draft source containing a link to an outside file.
        Assumptions: Package inputs must be regular content inside the snapshot.
        Expectations: Snapshot preparation fails and removes the unsafe copy.
        """
        root = Path(self.temporary_directory.name)
        source_root = root / "local-source"
        source_root.mkdir()
        outside = root / "outside.txt"
        outside.write_text("outside\n", encoding="utf-8")
        (source_root / "linked.txt").symlink_to(outside)
        destination = root / "source-snapshot"

        with self.assertRaisesRegex(ValueError, "contains symlinks"):
            prepare_source_snapshot(
                source_root,
                destination,
                None,
                None,
                None,
            )
        self.assertFalse(destination.exists())

    def test_published_provenance_survives_equivalent_rebuild(self) -> None:
        """Name: Immutable published provenance.

        Description: Rebuilds published artifact metadata without publication arguments.
        Assumptions: Versioned artifact records and bytes remain identical.
        Expectations: The original tag, revision, and date are retained exactly.
        """
        artifacts = [{"id": "cursor-skill", "sha256": "a" * 64}]
        existing = {
            "release_status": "published",
            "source_ref": "v0.4.0",
            "source_revision": "b" * 40,
            "release_date": "2026-08-19",
            "artifacts": artifacts,
        }
        publication = release_publication_for_rebuild(
            existing,
            artifacts,
            {
                "release_status": "unpublished",
                "source_ref": None,
                "source_revision": None,
                "release_date": None,
            },
        )
        self.assertEqual(
            publication,
            {
                "release_status": "published",
                "source_ref": "v0.4.0",
                "source_revision": "b" * 40,
                "release_date": "2026-08-19",
            },
        )

    def test_alias_downgrade_is_rejected(self) -> None:
        """Name: Monotonic mutable aliases.

        Description: Attempts to rebuild an older package beside retained history.
        Assumptions: Ordinary synchronization always advances or retains aliases.
        Expectations: Older versions fail before any output mutation.
        """
        releases = [{"version": "0.3.2"}, {"version": "0.4.0"}]
        with self.assertRaisesRegex(ValueError, "older version"):
            reject_alias_downgrade(releases, "0.3.2")
        reject_alias_downgrade(releases, "0.4.0")

    def test_manifest_version_must_match_packaged_version(self) -> None:
        """Name: Public package version coherence.

        Description: Changes one recorded version without changing package bytes.
        Assumptions: Archive manifests and canonical filenames declare versions.
        Expectations: Output verification rejects the inconsistent page claim.
        """
        manifest_path = self.output_root / "artifacts.json"
        manifest = _read_json(manifest_path)
        original_version = manifest["artifacts"][0]["version"]
        manifest["artifacts"][0]["version"] = f"{original_version}-mismatch"
        _write_json(manifest_path, manifest)
        with self.assertRaisesRegex(ValueError, "alias metadata mismatch"):
            verify_output(self.output_root)

    def test_artifact_manifest_rejects_duplicate_members(self) -> None:
        """Name: Unambiguous artifact manifest JSON.

        Description: Repeats the top-level schema_version member.
        Assumptions: Package metadata uses standards-compliant unique JSON keys.
        Expectations: Verification rejects the ambiguous manifest before use.
        """
        manifest_path = self.output_root / "artifacts.json"
        manifest_text = manifest_path.read_text(encoding="utf-8")
        manifest_path.write_text(
            manifest_text.replace(
                '"schema_version": "1.0.0",',
                (
                    '"schema_version": "1.0.0",\n'
                    '  "schema_version": "1.0.0",'
                ),
                1,
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate members"):
            verify_output(self.output_root)

    def test_zip_safety_rejects_duplicates_and_backslash_paths(self) -> None:
        """Name: Public archive path and inventory safety.

        Description: Builds archives with a duplicate name or Windows separator.
        Assumptions: Served ZIPs contain unique portable regular-file paths.
        Expectations: Safety verification rejects both malformed inventories.
        """
        cases = (
            ("duplicate.zip", ("safe.txt", "safe.txt"), "Duplicate ZIP entry"),
            ("backslash.zip", ("..\\escape.txt",), "Unsafe ZIP path"),
        )
        for filename, names, expected_error in cases:
            with self.subTest(filename=filename):
                archive_path = Path(self.temporary_directory.name) / filename
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    with zipfile.ZipFile(archive_path, "w") as archive:
                        for name in names:
                            write_zip_entry(archive, b"content", name)
                with self.assertRaisesRegex(ValueError, expected_error):
                    verify_zip_safety(archive_path)

    def test_tampered_archive_fails_verification(self) -> None:
        """Name: Download tamper detection.

        Description: Appends bytes to one public archive.
        Assumptions: Artifact SHA-256 values cover complete file bytes.
        Expectations: Verification raises before accepting the set.
        """
        archive_path = self.output_root / "progressive-clarity-skill.zip"
        archive_path.write_bytes(archive_path.read_bytes() + b"tampered")
        with self.assertRaisesRegex(ValueError, "alias bytes differ"):
            verify_output(self.output_root)

    def test_reported_archive_rejects_parent_traversal(self) -> None:
        """Name: Packager path confinement.

        Description: Supplies a packager report that escapes its source root.
        Assumptions: Only relative child paths are valid packager results.
        Expectations: Parent traversal is rejected before filesystem access.
        """
        source_root = Path(self.temporary_directory.name) / "source"
        source_root.mkdir()
        with self.assertRaisesRegex(ValueError, "unsafe archive path"):
            reported_archive(
                source_root,
                f"archive=../outside.zip\narchive_sha256={'0' * 64}\n",
            )

    def test_unexpected_download_file_fails_verification(self) -> None:
        """Name: Exact public download inventory.

        Description: Adds an unmanifested file to the download directory.
        Assumptions: The producer owns every regular file in that directory.
        Expectations: Verification rejects stale or unrelated artifacts.
        """
        (self.output_root / "stale.zip").write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            verify_output(self.output_root)

    def test_directory_or_symlink_fails_inventory_verification(self) -> None:
        """Name: Regular-file-only download inventory.

        Description: Adds an unexpected directory and a symlink in turn.
        Assumptions: Public download directories must contain regular files only.
        Expectations: Either non-regular entry causes verification to fail.
        """
        directory = self.output_root / "unexpected"
        directory.mkdir()
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            verify_output(self.output_root)
        directory.rmdir()

        symlink = self.output_root / "alias.zip"
        symlink.symlink_to("progressive-clarity-skill.zip")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            verify_output(self.output_root)

    def test_release_ledger_retains_history_and_current_aliases(self) -> None:
        """Name: Retained releases and current aliases.

        Description: Reads the v2 ledger and compares aliases with current files.
        Assumptions: Every expected release is retained in order.
        Expectations: History is retained, current is published with immutable
        provenance, and every alias is byte-identical to its current target.
        """
        ledger = _read_json(self.output_root / "artifacts-v2.json")
        releases = ledger["releases"]
        self.assertEqual(
            [release["version"] for release in releases],
            list(EXPECTED_RELEASE_VERSIONS),
        )
        expected_statuses = (
            ["legacy-unpinned"]
            + ["unpublished"] * (len(EXPECTED_RELEASE_VERSIONS) - 3)
            + ["published", "published"]
        )
        self.assertEqual(
            [release["release_status"] for release in releases],
            expected_statuses,
        )
        self.assertEqual(releases[-1]["source_ref"], "v0.5.1")
        self.assertEqual(
            releases[-1]["source_revision"],
            "3e6eb8f1b85e33c4c7386d55584f2666ade9836c",
        )
        self.assertEqual(releases[-1]["release_date"], "2026-10-22")
        self.assertEqual(ledger["current_package_version"], PACKAGE_VERSION)
        for alias in ledger["aliases"]:
            self.assertEqual(alias["target_version"], PACKAGE_VERSION)
            self.assertEqual(
                (self.output_root / alias["filename"]).read_bytes(),
                (self.output_root / alias["target_filename"]).read_bytes(),
            )
        public_files = public_archive_filenames(self.output_root)
        self.assertEqual(len(public_files), EXPECTED_PUBLIC_ARCHIVE_COUNT)
        self.assertEqual(len(set(public_files)), len(public_files))
        self.assertEqual(
            public_files[0],
            "progressive-clarity-openai-plugin-0.3.1.zip",
        )
        self.assertEqual(public_files[-1], "progressive-clarity-skill.zip")

    def test_malformed_release_identity_fails_closed(self) -> None:
        """Name: Strict release identity validation.

        Description: Supplies malformed semantic versions and a non-string
        release status through direct helpers and the checked-in ledger path.
        Assumptions: Public package versions use stable X.Y.Z syntax and release
        statuses are strings from the supported provenance states.
        Expectations: Every malformed identity is rejected with a clear
        validation error before artifact publication or sorting.
        """
        base_release: dict[str, object] = {
            "version": PACKAGE_VERSION,
            "release_status": "unpublished",
            "source_ref": None,
            "source_revision": None,
            "release_date": None,
        }
        malformed_releases = (
            (
                {**base_release, "version": "not-semver"},
                "Release version must be a stable semantic version",
            ),
            (
                {**base_release, "release_status": []},
                "Release status must be a string",
            ),
        )
        for release, message in malformed_releases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    sync_downloads._validate_release_provenance(release)

        with self.assertRaisesRegex(ValueError, "stable semantic version"):
            sync_downloads.package_version_from_filename(
                "progressive-clarity-openai-plugin-not-semver.zip",
                sync_downloads.PACKAGE_PREFIXES["chatgpt-plugin"],
            )

        ledger_path = self.output_root / "artifacts-v2.json"
        ledger = _read_json(ledger_path)
        ledger["current_package_version"] = "not-semver"
        _write_json(ledger_path, ledger)
        with self.assertRaisesRegex(ValueError, "stable semantic version"):
            verify_output(self.output_root)

    def test_unpublished_release_rejects_publication_provenance(self) -> None:
        """Name: Unpublished provenance boundary.

        Description: Adds a source ref to the unpublished current release.
        Assumptions: Ref, revision, and release date are all publication claims.
        Expectations: Verification rejects any claim on an unpublished release.
        """
        ledger_path = self.output_root / "artifacts-v2.json"
        ledger = _read_json(ledger_path)
        unpublished = next(
            release
            for release in reversed(ledger["releases"])
            if release["release_status"] == "unpublished"
        )
        unpublished["source_ref"] = f"v{unpublished['version']}"
        _write_json(ledger_path, ledger)
        with self.assertRaisesRegex(ValueError, "must not claim"):
            verify_output(self.output_root)

    def test_partial_published_build_arguments_fail_closed(self) -> None:
        """Name: Complete published provenance arguments.

        Description: Requests a tagged build without revision or release date.
        Assumptions: Published mode is selected when any publication value exists.
        Expectations: Building stops before source validation or artifact writes.
        """
        output_root = Path(self.temporary_directory.name) / "partial-publication"
        with self.assertRaisesRegex(ValueError, "require source ref"):
            build_page_artifacts(
                CANONICAL_SOURCE_ROOT,
                output_root,
                source_ref="v0.4.0",
            )
        self.assertFalse(output_root.exists())

    def test_release_date_requires_canonical_calendar_syntax(self) -> None:
        """Name: Canonical release date.

        Description: Exercises compact, week-date, and impossible date forms.
        Assumptions: Public metadata promises the literal YYYY-MM-DD contract.
        Expectations: One calendar date passes and alternate ISO forms fail.
        """
        self.assertEqual(validate_release_date("2026-08-19"), "2026-08-19")
        for value in ("20260819", "2026-W34-3", "2026-02-30"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
                    validate_release_date(value)

    def test_read_only_cli_rejects_publication_arguments(self) -> None:
        """Name: Read-only CLI argument boundary.

        Description: Combines output verification with a publication source ref.
        Assumptions: Read-only modes must not silently ignore build-only options.
        Expectations: Argument parsing fails before reading or writing output.
        """
        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("sync_downloads.py")),
                "--verify-output",
                "--source-ref",
                "v0.4.0",
                "--output",
                str(Path(self.temporary_directory.name) / "missing-output"),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("not valid with read-only", result.stderr)

    def test_published_snapshot_uses_exact_tagged_commit(self) -> None:
        """Name: Exact tagged publication snapshot.

        Description: Tags one source file, changes the worktree, then extracts.
        Assumptions: Published packaging reads a peeled Git commit, not dirty
        or untracked worktree bytes.
        Expectations: Extracted bytes match the tag and a mismatched SHA fails.
        """
        source_root = Path(self.temporary_directory.name) / "tagged-source"
        source_root.mkdir()
        subprocess.run(["git", "init", "-q", source_root], check=True)
        tracked = source_root / "tracked.txt"
        tracked.write_text("tagged\n", encoding="utf-8")
        subprocess.run(["git", "-C", source_root, "add", "tracked.txt"], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                source_root,
                "-c",
                "user.name=Progressive Clarity Tests",
                "-c",
                "user.email=tests@example.invalid",
                "commit",
                "-qm",
                "tagged source",
            ],
            check=True,
        )
        subprocess.run(
            ["git", "-C", source_root, "tag", "v0.4.0"],
            check=True,
        )
        revision = subprocess.run(
            ["git", "-C", source_root, "rev-parse", "HEAD"],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        ).stdout.strip()
        tracked.write_text("dirty\n", encoding="utf-8")
        (source_root / "untracked.txt").write_text("untracked\n", encoding="utf-8")

        destination = Path(self.temporary_directory.name) / "published-source"
        metadata = prepare_source_snapshot(
            source_root,
            destination,
            "v0.4.0",
            revision,
            "2026-08-19",
        )
        self.assertEqual(
            metadata,
            {
                "release_status": "published",
                "source_ref": "v0.4.0",
                "source_revision": revision,
                "release_date": "2026-08-19",
            },
        )
        self.assertEqual((destination / "tracked.txt").read_text(), "tagged\n")
        self.assertFalse((destination / "untracked.txt").exists())

        with self.assertRaisesRegex(ValueError, "does not match"):
            prepare_source_snapshot(
                source_root,
                Path(self.temporary_directory.name) / "mismatch",
                "v0.4.0",
                "0" * 40,
                "2026-08-19",
            )

    def test_existing_version_with_different_bytes_is_not_replaced(self) -> None:
        """Name: Immutable version collision.

        Description: Makes one current release and alias self-consistently differ.
        Assumptions: ZIP readers permit trailing bytes and both manifests can be
        updated to describe those bytes before the next source build.
        Expectations: Publication refuses to replace the occupied versioned path.
        """
        artifact_id = "chatgpt-plugin"
        versioned_name = (
            f"progressive-clarity-openai-plugin-{PACKAGE_VERSION}.zip"
        )
        alias_name = "progressive-clarity-openai-plugin.zip"
        changed = (self.output_root / versioned_name).read_bytes() + b"collision"
        (self.output_root / versioned_name).write_bytes(changed)
        (self.output_root / alias_name).write_bytes(changed)
        digest = hashlib.sha256(changed).hexdigest()

        ledger_path = self.output_root / "artifacts-v2.json"
        ledger = _read_json(ledger_path)
        current = ledger["releases"][-1]
        release_record = next(
            item for item in current["artifacts"] if item["id"] == artifact_id
        )
        release_record["sha256"] = digest
        release_record["bytes"] = len(changed)
        alias_record = next(
            item for item in ledger["aliases"] if item["id"] == artifact_id
        )
        alias_record["sha256"] = digest
        alias_record["bytes"] = len(changed)
        _write_json(ledger_path, ledger)

        manifest_path = self.output_root / "artifacts.json"
        manifest = _read_json(manifest_path)
        compatibility = next(
            item for item in manifest["artifacts"] if item["id"] == artifact_id
        )
        compatibility["sha256"] = digest
        compatibility["bytes"] = len(changed)
        _write_json(manifest_path, manifest)
        verify_output(self.output_root)

        with self.assertRaisesRegex(ValueError, "different bytes"):
            build_page_artifacts(CANONICAL_SOURCE_ROOT, self.output_root)

    def test_concurrent_publication_remains_coherent(self) -> None:
        """Name: Exclusive-lock artifact publication.

        Description: Runs two complete publishers against one destination while
        recording their publication-lock calls.
        Assumptions: The canonical sibling checkout passes its own validation.
        Expectations: Both runs acquire an exclusive lock, finish, and leave a
        final generation that verifies.
        """
        output_root = Path(self.temporary_directory.name) / "concurrent-downloads"

        def publish(_: int) -> None:
            build_page_artifacts(CANONICAL_SOURCE_ROOT, output_root)

        real_flock = fcntl.flock
        with mock.patch(
            "sync_downloads.fcntl.flock",
            wraps=real_flock,
        ) as publication_lock:
            with ThreadPoolExecutor(max_workers=2) as executor:
                list(executor.map(publish, range(2)))
        self.assertEqual(publication_lock.call_count, 2)
        self.assertTrue(
            all(
                call.args[1] == fcntl.LOCK_EX
                for call in publication_lock.call_args_list
            )
        )
        verify_output(output_root)


if __name__ == "__main__":
    unittest.main()
