# tests.test_distribution_name_policy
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


"""Fixture tests for package names and license policies (GHI-527).

Real temporary ``.dist-info`` fixtures use the chaos-test search-path patch; the
fallback test pins the rejected-name contract at the PR #518 head in ``next``.
"""

import json
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from importlib.metadata import Distribution
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from piplicenses import normalize_pkg_name
from piplicenses.__main__ import main
from piplicenses.cli import create_parser
from piplicenses.core import get_packages

from . import unittest
from ._distribution_fixture import (
    PackageSpec,
    create_distribution_fixture,
)

_SEARCH_PATH = "piplicenses.core._check_python_arg_for_search_path"


def _metadata(name: str, version: str, license_name: str) -> str:
    return (
        "Metadata-Version: 2.4\n"
        f"Name: {name}\n"
        f"Version: {version}\n"
        f"License: {license_name}\n"
        "\n"
    )


def _collect(site: Path, *options: str) -> tuple[list[dict], str]:
    args = create_parser().parse_args(["--from=mixed", *options])
    stderr = StringIO()
    with patch(_SEARCH_PATH, return_value=[str(site)]):  # noqa: SIM117
        with redirect_stderr(stderr):
            packages = list(get_packages(args))
    return packages, stderr.getvalue()


def _collect_until_exit(
    site: Path, *options: str
) -> tuple[list[dict], str, tuple[object, ...]]:
    args = create_parser().parse_args(["--from=mixed", *options])
    stderr = StringIO()
    packages: list[dict] = []
    failure: tuple[object, ...] = ()
    with patch(_SEARCH_PATH, return_value=[str(site)]):  # noqa: SIM117
        with redirect_stderr(stderr):
            try:
                packages.extend(get_packages(args))
            except SystemExit as caught:
                failure = caught.args
    return packages, stderr.getvalue(), failure


class FixtureNamePolicyTestCase(unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        self._fixture_count = 0

    def _site(self) -> Path:
        temp_dir = tempfile.TemporaryDirectory(prefix="name-policy-")
        self.addCleanup(temp_dir.cleanup)
        site = Path(temp_dir.name) / "site-packages"
        site.mkdir()
        return site

    def _add_fixture(
        self, site: Path, name: str, license_name: str, *, version: str = "1.0"
    ) -> Path:
        self._fixture_count += 1
        info_dir = create_distribution_fixture(
            site,
            PackageSpec(
                name=f"fixture-{self._fixture_count:02d}",
                version=version,
                license=license_name,
                license_files=(),
                raw_metadata=_metadata(name, version, license_name),
            ),
        )
        metadata = Distribution.at(info_dir).metadata
        self.assertEqual(metadata["Name"], name)
        self.assertEqual(metadata["Version"], version)
        self.assertEqual(metadata["License"], license_name)
        return info_dir

    def _selected(self, site: Path, *options: str) -> set[str]:
        packages, stderr = _collect(site, *options)
        self.assertEqual(stderr, "")
        return {package["name"] for package in packages}


class DistributionCountMatrixTests(FixtureNamePolicyTestCase):
    def test_one_to_fifteen_fixtures_are_discovered_and_selectable(
        self,
    ) -> None:
        for count in range(1, 16):
            with self.subTest(fixture_count=count):
                site = self._site()
                names = [f"pkg-{index:02d}" for index in range(count)]
                licenses = {
                    name: f"L-{index:02d}" for index, name in enumerate(names)
                }
                for name in names:
                    self._add_fixture(site, name, licenses[name])
                discovered, stderr = _collect(site)
                self.assertEqual(stderr, "")
                self.assertEqual(
                    sorted(
                        (p["name"], tuple(p["license"])) for p in discovered
                    ),
                    sorted((name, (licenses[name],)) for name in names),
                )
                selected = {names[i] for i in {0, count // 2, count - 1}}
                self.assertEqual(
                    self._selected(site, "--packages", *sorted(selected)),
                    selected,
                )
                if count == 15:
                    ignored = {names[0], names[7], names[14]}
                    self.assertEqual(
                        self._selected(
                            site, "--ignore-packages", *sorted(ignored)
                        ),
                        set(names) - ignored,
                    )


class ValidNameSelectionTests(FixtureNamePolicyTestCase):
    def test_single_character_case_variants_and_equivalent_forms(
        self,
    ) -> None:
        site = self._site()
        licenses = {
            "A": "L-Single",
            "Mixed.Case_Name": "L-Mixed",
            "equiv.one": "L-Dot",
            "equiv_one": "L-Underscore",
            "equiv-one": "L-Hyphen",
            "control": "L-Control",
        }
        for name, license_name in licenses.items():
            self._add_fixture(site, name, license_name)
        cases = (
            (("--packages", "a"), {"A"}),
            (("--packages=MIXED.CASE_NAME",), {"Mixed.Case_Name"}),
            (
                ("--packages=EQUIV.ONE",),
                {"equiv.one", "equiv_one", "equiv-one"},
            ),
            (
                ("--ignore-packages", "equiv_one"),
                set(licenses) - {"equiv.one", "equiv_one", "equiv-one"},
            ),
        )
        for options, expected in cases:
            with self.subTest(options=options):
                packages, stderr = _collect(site, *options)
                self.assertEqual(stderr, "")
                self.assertEqual({p["name"] for p in packages}, expected)
                self.assertEqual(
                    {p["name"]: p["license"] for p in packages},
                    {name: [licenses[name]] for name in expected},
                )


class InvalidNameSelectionTests(FixtureNamePolicyTestCase):
    def test_invalid_selectors_and_metadata_are_normalized_separately(
        self,
    ) -> None:
        site = self._site()
        cases = (
            ("café pkg", "L-Accent"),
            ("space name", "L-Space"),
            ("-boundary", "L-Lead"),
            ("trailing-", "L-Trail"),
            ("double..dot", "L-Dot"),
            ("valid-target", "L-Valid"),
            ("control", "L-Control"),
        )
        for name, license_name in cases:
            self._add_fixture(site, name, license_name)
        self.assertEqual(self._selected(site), {name for name, _ in cases})
        pairs = (
            ("café pkg", "cafe-pkg", "café pkg"),
            ("space name", "space-name", "space name"),
            ("-boundary", "boundary", "-boundary"),
            ("trailing-", "trailing", "trailing-"),
            ("double..dot", "double-dot", "double..dot"),
            ("valid-target", "valid-target", "valid target"),
        )
        for name, valid, invalid in pairs:
            for selector in (valid, invalid):
                with self.subTest(name=name, selector=selector):
                    self.assertEqual(
                        self._selected(site, f"--packages={selector}"), {name}
                    )
        self.assertEqual(
            self._selected(site, "--ignore-packages=café pkg"),
            {name for name, _ in cases} - {"café pkg"},
        )


class AmbiguousNameSelectionTests(FixtureNamePolicyTestCase):
    def test_distinct_spellings_that_share_a_normalized_name(self) -> None:
        site = self._site()
        names = ("col a", "col_a", "col--a", "col-a", "col-b")
        for index, name in enumerate(names):
            self._add_fixture(site, name, f"L-{index}")
        expected = set(names) - {"col-b"}
        for selector in ("col-a", "col a"):
            with self.subTest(selector=selector):
                self.assertEqual(
                    self._selected(site, f"--packages={selector}"), expected
                )
        self.assertEqual(
            self._selected(site, "--ignore-packages=col-a"), {"col-b"}
        )

    def test_names_without_ascii_alphanumerics_keep_distinct_fallbacks(
        self,
    ) -> None:
        """Earlier PR #518 sent rejected names to ""; they are now approximated.
        Names without ASCII alphanumerics use distinct non-empty sentinels; an
        empty-sentinel contract remains a maintainer decision."""
        site = self._site()
        names = ("☃", "❄", "plain")
        for index, name in enumerate(names):
            self._add_fixture(site, name, f"L-{index}")
        for name in names[:2]:
            normalized = normalize_pkg_name(name)
            self.assertTrue(normalized.startswith("_NON_PEP_508_NAME_"))
        self.assertNotEqual(normalize_pkg_name("☃"), normalize_pkg_name("❄"))
        for name in names[:2]:
            self.assertEqual(
                self._selected(site, f"--packages={name}"), {name}
            )
        self.assertEqual(
            self._selected(site, "--packages", *names[:2]), set(names[:2])
        )
        # At #518 head, "--ignore-packages=☃" does not exclude the fixture because
        # get_packages lowercases the package name but not the ignore entry. This
        # unresolved inconsistency is intentionally not asserted as desired.


class PackageSelectorCombinationTests(FixtureNamePolicyTestCase):
    def test_packages_and_ignore_packages_combinations(self) -> None:
        site = self._site()
        licenses = {"alpha": "A", "beta": "B", "gamma": "C", "delta": "D"}
        for name, license_name in licenses.items():
            self._add_fixture(site, name, license_name)
        all_names = set(licenses)
        cases: tuple[tuple[tuple[str, ...], set[str]], ...] = (
            (("--packages", "alpha"), {"alpha"}),
            (("--packages", "ALPHA", "gamma"), {"alpha", "gamma"}),
            (("--ignore-packages", "beta"), all_names - {"beta"}),
            (
                ("--ignore-packages", "beta", "delta"),
                all_names - {"beta", "delta"},
            ),
            (
                ("--packages", "alpha", "beta", "--ignore-packages", "beta"),
                {"alpha"},
            ),
            (("--packages", "alpha", "--ignore-packages", "alpha"), set()),
            (("--packages", "missing"), set()),
            (
                ("--packages", "alpha", "--ignore-packages", "missing"),
                {"alpha"},
            ),
        )
        for options, expected in cases:
            with self.subTest(options=options):
                packages, stderr = _collect(site, *options)
                self.assertEqual({p["name"] for p in packages}, expected)
                self.assertEqual(
                    {p["name"]: p["license"] for p in packages},
                    {name: [licenses[name]] for name in expected},
                )
                if expected:
                    self.assertEqual(stderr, "")
                else:
                    self.assertIn("no packages found", stderr)


class VersionQualifiedIgnoreTests(FixtureNamePolicyTestCase):
    def test_version_qualified_ignore_selectors_remove_only_that_version(
        self,
    ) -> None:
        site = self._site()
        self._add_fixture(site, "versioned", "Old", version="1.0")
        self._add_fixture(site, "versioned", "New", version="2.0")
        self._add_fixture(site, "other", "Other")
        cases = (
            (
                ("--ignore-packages=versioned:1.0",),
                {"versioned:2.0", "other:1.0"},
            ),
            (
                ("--ignore-packages=versioned:2.0",),
                {"versioned:1.0", "other:1.0"},
            ),
            (
                ("--packages", "versioned", "--ignore-packages=versioned:1.0"),
                {"versioned:2.0"},
            ),
            (
                ("--ignore-packages=versioned:9.9",),
                {"versioned:1.0", "versioned:2.0", "other:1.0"},
            ),
        )
        for options, expected in cases:
            with self.subTest(options=options):
                packages, stderr = _collect(site, *options)
                self.assertEqual(stderr, "")
                self.assertEqual(
                    {
                        f"{package['name']}:{package['version']}"
                        for package in packages
                    },
                    expected,
                )


class LicensePolicyFixtureTests(FixtureNamePolicyTestCase):
    def test_warn_on_checks_selected_packages_only(self) -> None:
        site = self._site()
        self._add_fixture(site, "warn", "License-Warn")
        self._add_fixture(site, "warn-skip", "License-Warn")
        self._add_fixture(site, "safe", "License-Safe")
        packages, stderr = _collect(
            site, "--packages", "warn", "safe", "--warn-on=License-Warn"
        )
        self.assertEqual({p["name"] for p in packages}, {"warn", "safe"})
        self.assertEqual(
            stderr,
            "warn-on license License-Warn was found for package warn:1.0\n",
        )
        for value in ("warn", "License-Absent"):
            with self.subTest(warn_on=value):
                packages, stderr = _collect(
                    site, "--packages", "warn", "safe", f"--warn-on={value}"
                )
                self.assertEqual(
                    {p["name"] for p in packages}, {"warn", "safe"}
                )
                self.assertEqual(stderr, "")

    def test_fail_on_stops_at_first_selected_failure(self) -> None:
        site = self._site()
        self._add_fixture(site, "bad-a", "License-Bad")
        self._add_fixture(site, "bad-b", "License-Bad")
        self._add_fixture(site, "safe", "License-Safe")
        packages, stderr, failure = _collect_until_exit(
            site, "--packages", "bad-a", "bad-b", "--fail-on=License-Bad"
        )
        self.assertEqual(packages, [])
        failed = {
            name
            for name in ("bad-a", "bad-b")
            if f"package {name}:1.0" in stderr
        }
        self.assertEqual(len(failed), 1)
        failed_name = failed.pop()
        self.assertEqual(
            stderr,
            "fail-on license License-Bad was found for package "
            f"{failed_name}:1.0\n",
        )
        self.assertEqual(failure[1], 1)
        self.assertIn("fail-on license License-Bad", str(failure[0]))
        packages, stderr = _collect(
            site, "--packages", "safe", "--fail-on=License-Bad"
        )
        self.assertEqual([p["name"] for p in packages], ["safe"])
        self.assertEqual(stderr, "")
        self.assertEqual(
            self._selected(
                site, "--packages", "bad-a", "safe", "--fail-on=bad-a"
            ),
            {"bad-a", "safe"},
        )
        self.assertEqual(
            self._selected(
                site,
                "--packages",
                "bad-a",
                "safe",
                "--ignore-packages",
                "bad-a",
                "--fail-on=License-Bad",
            ),
            {"safe"},
        )

    def test_allow_only_checks_selected_licenses_and_reports_failure(
        self,
    ) -> None:
        site = self._site()
        self._add_fixture(site, "good", "License-Good")
        self._add_fixture(site, "bad", "License-Bad")
        self._add_fixture(site, "bad-skip", "License-Bad")
        self._add_fixture(site, "named", "named")
        self.assertEqual(
            self._selected(
                site, "--packages", "good", "--allow-only=License-Good"
            ),
            {"good"},
        )
        packages, stderr, failure = _collect_until_exit(
            site, "--packages", "good", "bad", "--allow-only=License-Good"
        )
        self.assertTrue({p["name"] for p in packages}.issubset({"good"}))
        message = (
            "license License-Bad not in allow-only licenses was found"
            " for package bad:1.0\n"
            "Allowed licenses must be one of:\n\tLicense-Good\n\n"
        )
        self.assertEqual(stderr, message)
        self.assertEqual(failure, (message, 1))
        self.assertEqual(
            self._selected(
                site,
                "--packages",
                "good",
                "bad-skip",
                "--ignore-packages",
                "bad-skip",
                "--allow-only=License-Good",
            ),
            {"good"},
        )
        self.assertEqual(
            self._selected(site, "--packages", "named", "--allow-only=named"),
            {"named"},
        )
        packages, stderr, failure = _collect_until_exit(
            site, "--packages", "named", "--allow-only=good"
        )
        self.assertEqual(packages, [])
        self.assertIn("license named not in allow-only licenses", stderr)
        self.assertEqual(failure[1], 1)

    def test_json_warning_output_and_exit_code(self) -> None:
        site = self._site()
        self._add_fixture(site, "warn", "License-Warn")
        stdout, stderr = StringIO(), StringIO()
        argv = [
            "--format=json",
            "--packages",
            "warn",
            "--warn-on=License-Warn",
        ]
        with patch(_SEARCH_PATH, return_value=[str(site)]):  # noqa: SIM117
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main(argv=argv)
        self.assertEqual(code, 0)
        self.assertEqual(
            [row["Name"] for row in json.loads(stdout.getvalue())], ["warn"]
        )
        self.assertEqual(
            stderr.getvalue(),
            "warn-on license License-Warn was found for package warn:1.0\n",
        )
