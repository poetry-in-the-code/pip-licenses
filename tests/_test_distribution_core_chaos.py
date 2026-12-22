# tests.test_output_module
#
# MIT License
#
# Copyright (c) 2026-2027 Mr. Walls
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#


import tempfile
from importlib.metadata import Distribution
from pathlib import Path
from unittest.mock import patch

from piplicenses import (
    LICENSE_UNKNOWN,
    __version__,
)
from piplicenses.cli import create_parser
from piplicenses.core import _get_pkg_included_file, get_packages

from . import unittest
from ._distribution_fixture import PackageSpec, create_distribution_fixture


class DistributionCoreChaosTests(unittest.TestCase):
    """New v6.0.4 chaos testing prototype."""

    @staticmethod
    def _packages(site_packages: Path, *options: str) -> list[dict]:
        args = create_parser().parse_args(["--from=mixed", *options])
        with patch(
            "piplicenses.core._check_python_arg_for_search_path",
            return_value=[str(site_packages)],
        ):
            return list(get_packages(args))

    def test_baseline_reads_only_the_temporary_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            site_packages = Path(temp_dir) / "site-packages"
            create_distribution_fixture(
                site_packages, PackageSpec(name="baseline")
            )

            packages = self._packages(site_packages)

        self.assertEqual(len(packages), 1)
        self.assertEqual(packages[0]["name"], "baseline")
        self.assertEqual(packages[0]["version"], "1.0")
        self.assertEqual(packages[0]["license_metadata"], "MIT")
        self.assertIn("MIT", packages[0]["license"])

    def test_large_license_metadata_is_not_truncated(self) -> None:
        large_license = "L" * (64 * 1024)
        with tempfile.TemporaryDirectory() as temp_dir:
            site_packages = Path(temp_dir) / "site-packages"
            create_distribution_fixture(
                site_packages,
                PackageSpec(license=large_license, license_files=()),
            )

            packages = self._packages(site_packages)

        self.assertEqual(packages[0]["license_metadata"], large_license)

    # WILL change to expected failure in v6.1+
    @unittest.skipUnless("6.0." in __version__, "legacy v6.0 only")
    def test_malformed_record_does_not_break_metadata_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            site_packages = Path(temp_dir) / "site-packages"
            create_distribution_fixture(
                site_packages,
                PackageSpec(raw_record="not,a,normal,record\n"),
            )

            packages = self._packages(site_packages)

        self.assertEqual(len(packages), 1)
        self.assertEqual(packages[0]["name"], "sample")

    def test_record_path_cannot_read_outside_the_install_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            site_packages = temp_root / "site-packages"
            outside = temp_root / "outside" / "LICENSE"
            outside.parent.mkdir()
            outside.write_text("outside secret", encoding="utf-8")

            info_dir = create_distribution_fixture(
                site_packages,
                PackageSpec(
                    license_files=(),
                    raw_record="../outside/LICENSE,,\n",
                ),
            )
            distribution = Distribution.at(info_dir)

            included_file, contents = _get_pkg_included_file(
                distribution, r"LICENSE"
            )

        self.assertIsNone(included_file)
        self.assertNotEqual(contents, "outside secret")

    def test_missing_optional_metadata_uses_safe_defaults(self) -> None:
        raw_metadata = "Metadata-Version: 2.4\nName: minimal\nVersion: 1.0\n\n"
        with tempfile.TemporaryDirectory() as temp_dir:
            site_packages = Path(temp_dir) / "site-packages"
            create_distribution_fixture(
                site_packages,
                PackageSpec(raw_metadata=raw_metadata, license_files=()),
            )

            packages = self._packages(site_packages)

        self.assertEqual(len(packages), 1)
        self.assertEqual(packages[0]["name"], "minimal")
        self.assertIn(LICENSE_UNKNOWN, packages[0]["license"])


__all__ = [
    """DistributionCoreChaosTests""",
]
