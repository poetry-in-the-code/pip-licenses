# test_distribution_fixture.py
import base64
import csv
import hashlib
import io
import re
import tempfile
from dataclasses import dataclass
from importlib.metadata import Distribution
from pathlib import Path, PurePosixPath
from typing import Union

from . import unittest


@dataclass(frozen=True)
class PackageSpec:
    """trivial test fixture for package metadata mocking in tests."""

    name: str = "sample"
    version: str = "1.0"
    author: str = "Fixture Author"
    license: str = "MIT"
    license_files: tuple[tuple[str, str], ...] = (
        ("LICENSE", "Fixture license text.\n"),
    )
    project_urls: tuple[tuple[str, str], ...] = (
        ("Homepage", "https://example.invalid/sample"),
    )
    # Set these to test deliberately malformed input.
    raw_metadata: Union[str, None] = None
    raw_record: Union[str, None] = None


def _single_line(value: str, field: str) -> str:
    """helper to test if value is on a single line or raise if not."""
    if not value or "\r" in value or "\n" in value:
        raise ValueError(f"{field} must be a non-empty, single-line value")
    return value


def _safe_license_path(value: str) -> PurePosixPath:
    """Test fixture helper function.

    RECORD and license-file paths use POSIX separators. Reject Windows
    separators too, so the same fixture behaves consistently across OSes.
    """
    if "\\" in value:
        raise ValueError(f"Use POSIX separators in license path: {value!r}")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or any(part in ("", ".", "..") for part in path.parts)
    ):
        raise ValueError(f"Expected a safe relative license path: {value!r}")
    return path


def _metadata_text(spec: PackageSpec) -> str:
    """trivial test fixture transformer for mocking in tests."""
    name = _single_line(spec.name, "name")
    version = _single_line(spec.version, "version")

    lines = [
        "Metadata-Version: 2.4",
        f"Name: {name}",
        f"Version: {version}",
        f"Author: {_single_line(spec.author, 'author')}",
        f"License: {_single_line(spec.license, 'license')}",
    ]

    for relative_name, _contents in spec.license_files:
        rel = _safe_license_path(relative_name)
        lines.append(f"License-File: {rel.as_posix()}")

    for label, url in spec.project_urls:
        lines.append(
            "Project-URL: "
            f"{_single_line(label, 'project URL label')}, "
            f"{_single_line(url, 'project URL')}"
        )

    return "\n".join(lines) + "\n"


def _dist_info_name(spec: PackageSpec) -> str:
    """Helps keep the generated directory name a single, predictable path component."""
    name = _single_line(spec.name, "name")
    version = _single_line(spec.version, "version")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ValueError(
            "name contains characters unsuitable for a fixture directory"
        )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.!+_-]*", version):
        raise ValueError(
            "version contains characters unsuitable for a fixture directory"
        )
    return f"{name.replace('-', '_')}-{version}.dist-info"


def create_distribution_fixture(
    site_packages: Path, spec: PackageSpec
) -> Path:
    """Create a local, non-installed distribution fixture; return its dist-info path."""
    site_packages.mkdir(parents=True, exist_ok=True)

    info_dir = site_packages / _dist_info_name(spec)
    info_dir.mkdir()  # Fail rather than overwrite an existing fixture.

    # This module is inert and is written only as fixture data.
    (site_packages / "license.py").write_text(
        '"""Harmless test fixture module."""\n',
        encoding="utf-8",
    )

    metadata = spec.raw_metadata
    if metadata is None:
        metadata = _metadata_text(spec)
    (info_dir / "METADATA").write_text(metadata, encoding="utf-8")

    record_entries = ["license.py", f"{info_dir.name}/METADATA"]

    for relative_name, contents in spec.license_files:
        rel = _safe_license_path(relative_name)
        target = info_dir / "licenses"
        for part in rel.parts:
            target = target / part
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents, encoding="utf-8")
        record_entries.append(f"{info_dir.name}/licenses/{rel.as_posix()}")

    record_path = info_dir / "RECORD"
    if spec.raw_record is not None:
        record_path.write_text(spec.raw_record, encoding="utf-8")
    else:
        rows = []
        for relative_name in record_entries:
            data = (site_packages / relative_name).read_bytes()
            digest = (
                base64.urlsafe_b64encode(hashlib.sha256(data).digest())
                .rstrip(b"=")
                .decode("ascii")
            )
            rows.append((relative_name, f"sha256={digest}", str(len(data))))
        rows.append((f"{info_dir.name}/RECORD", "", ""))

        buffer = io.StringIO(newline="")
        csv.writer(buffer, lineterminator="\n").writerows(rows)
        record_path.write_text(buffer.getvalue(), encoding="utf-8")

    return info_dir


class DistributionFixtureTestCase(unittest.TestCase):  # skipcq
    """Genralized package distribution fixture based `unittest.TestCase` template."""

    package_spec = PackageSpec()

    def setUp(self) -> None:
        super().setUp()
        self._temp_dir = tempfile.TemporaryDirectory(prefix="dist-fixture-")
        self.addCleanup(self._temp_dir.cleanup)

        self.site_packages = Path(self._temp_dir.name) / "site-packages"
        self.site_packages.mkdir()

        self.pkg_dist_path = create_distribution_fixture(
            self.site_packages, self.package_spec
        )
        self.pkg_dist = Distribution.at(self.pkg_dist_path)


class BasicDistributionTests(DistributionFixtureTestCase):
    """Specialized package distribution fixture based `unittest.TestCase`."""

    package_spec = PackageSpec(
        name="sample",
        version="1.0",
        author="Fixture Author",
        license="MIT",
        license_files=(
            ("LICENSE", "Fixture license text.\n"),
            ("notices/NOTICE.txt", "Fixture notice.\n"),
        ),
        project_urls=(
            ("Homepage", "https://example.invalid/sample"),
            ("Source", "https://example.invalid/source"),
        ),
    )

    def test_metadata_is_readable(self) -> None:
        self.assertEqual(self.pkg_dist.metadata["Name"], "sample")
        self.assertEqual(self.pkg_dist.metadata["Version"], "1.0")
        self.assertEqual(self.pkg_dist.metadata["Author"], "Fixture Author")
        self.assertEqual(self.pkg_dist.read_text("RECORD") is not None, True)

    def test_fixture_files_are_listed(self) -> None:
        files = {str(path) for path in (self.pkg_dist.files or [])}
        self.assertIn("license.py", files)
        self.assertIn(
            f"{self.pkg_dist_path.name}/METADATA",
            files,
        )


class MalformedRecordTests(DistributionFixtureTestCase):
    """Chaos (malformed) package distribution fixture based `unittest.TestCase`."""

    package_spec = PackageSpec(
        raw_record="not,a,normal,record\n",
    )

    def test_malformed_record_is_available_to_the_test(self) -> None:
        self.assertEqual(
            self.pkg_dist.read_text("RECORD"),
            "not,a,normal,record\n",
        )
