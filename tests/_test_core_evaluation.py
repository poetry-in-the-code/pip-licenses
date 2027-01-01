# tests._test_core_evaluation
#
# MIT License
#
# Copyright (c) 2026 Mariano Rama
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


"""Unit tests for the evaluation helpers of `get_packages` (GHI #511, #417).

These are the helpers that collect the licenses of a package and decide if
the `--warn-on`, `--fail-on` and `--allow-only` policies apply. They are
internal (not part of `__all__`), and are imported here explicitly only for
unit testing. As they are part of `piplicenses.core`, they are tested with a
`Configuration` (not with parsed CLI arguments).

Only the decision is verified here: which licenses warn, and whether the
checks exit (and with which exit code). The text of the messages and the
output to stderr belong to the trigger helpers (the next part of the
series), so stderr is only captured to keep the test output clean.

Order-independent assertions are used for the sets of values, as the helpers
do not promise an order for them.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stderr
from importlib.metadata import Distribution
from io import StringIO
from pathlib import Path
from typing import Any, Union

from piplicenses import LICENSE_UNKNOWN
from piplicenses.cli import Configuration
from piplicenses.cli.pseudo_choices import FromArg
from piplicenses.core import (
    _check_allow_only,
    _check_fail_on,
    _collect_package_licenses,
    _should_warn_on,
)

from . import unittest

_PKG_INFO: dict[str, Any] = {"name": "example", "version": "1.0.0"}


class _LicensedDistribution(Distribution):
    """A Distribution made only of METADATA, with license metadata."""

    def __init__(
        self,
        classifiers: Union[list[str], None] = None,
        license_meta: Union[str, None] = None,
        license_expression: Union[str, None] = None,
    ) -> None:
        lines = ["Metadata-Version: 2.4", "Name: example", "Version: 1.0.0"]
        if license_meta is not None:
            lines.append(f"License: {license_meta}")
        if license_expression is not None:
            lines.append(f"License-Expression: {license_expression}")
        lines.extend(f"Classifier: {value}" for value in classifiers or [])
        self._metadata_text = "\n".join(lines) + "\n"

    def read_text(self, filename: str) -> Union[str, None]:
        """Only the METADATA file exists."""
        if filename == "METADATA":
            return self._metadata_text
        return None

    def locate_file(self, path: Union[str, os.PathLike[str]]) -> Path:
        """There are no files on disk."""
        raise FileNotFoundError(path)


@contextmanager
def _captured_stderr() -> Iterator[StringIO]:
    """Capture stderr so the messages of the checks do not clutter it."""
    buffer = StringIO()
    with redirect_stderr(buffer):
        yield buffer


class CollectPackageLicensesTests(unittest.TestCase):
    """Unit tests for `_collect_package_licenses`."""

    _MIT_CLASSIFIERS = [
        "License :: OSI Approved",  # the bare declaration is dropped
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",  # not a license
    ]

    def _collect(
        self, pkg: Distribution, from_: FromArg
    ) -> tuple[dict[str, Any], set[str]]:
        """Collect the licenses of `pkg` with the given `--from`."""
        return _collect_package_licenses(pkg, Configuration(from_=from_))  # type: ignore[return-value]

    def test_selects_licenses_by_source_with_all_sources(self) -> None:
        """Each `--from` selects its sources (the expression wins in most)."""
        pkg = _LicensedDistribution(
            classifiers=self._MIT_CLASSIFIERS,
            license_meta="BSD-3-Clause",
            license_expression="Apache-2.0",
        )
        cases = [
            (FromArg.EXPRESSION, {"Apache-2.0"}),
            (FromArg.CLASSIFIER, {"MIT License"}),
            # expression takes precedence over classifier and metadata
            (FromArg.META, {"Apache-2.0"}),
            (FromArg.MIXED, {"Apache-2.0"}),
            (FromArg.ALL, {"Apache-2.0", "MIT License", "BSD-3-Clause"}),
        ]
        for from_, expected in cases:
            with self.subTest(from_=from_):
                _, license_names = self._collect(pkg, from_)
                self.assertEqual(license_names, expected)

    def test_selects_licenses_by_source_without_expression(self) -> None:
        """Without an expression, classifiers and metadata are selected."""
        pkg = _LicensedDistribution(
            classifiers=self._MIT_CLASSIFIERS,
            license_meta="BSD-3-Clause",
        )
        cases = [
            (FromArg.EXPRESSION, {LICENSE_UNKNOWN}),
            (FromArg.CLASSIFIER, {"MIT License"}),
            (FromArg.META, {"BSD-3-Clause"}),
            (FromArg.MIXED, {"MIT License", "BSD-3-Clause"}),
            (FromArg.ALL, {"MIT License", "BSD-3-Clause"}),
        ]
        for from_, expected in cases:
            with self.subTest(from_=from_):
                _, license_names = self._collect(pkg, from_)
                self.assertEqual(license_names, expected)

    def test_package_without_licenses_is_unknown(self) -> None:
        """No license in any source gives `LICENSE_UNKNOWN` for every `--from`."""
        pkg = _LicensedDistribution()
        for from_ in FromArg:
            with self.subTest(from_=from_):
                _, license_names = self._collect(pkg, from_)
                self.assertEqual(license_names, {LICENSE_UNKNOWN})

    def test_package_info_has_the_sources_and_the_sorted_licenses(
        self,
    ) -> None:
        """`pkg_info` keeps the raw sources and caches `license` sorted."""
        pkg = _LicensedDistribution(
            classifiers=[
                "License :: OSI Approved :: MIT License",
                "License :: OSI Approved :: Apache Software License",
            ],
            license_meta="BSD-3-Clause",
        )
        pkg_info, license_names = self._collect(pkg, FromArg.MIXED)
        self.assertEqual(pkg_info["name"], "example")
        self.assertEqual(pkg_info["version"], "1.0.0")
        self.assertEqual(
            sorted(pkg_info["license_classifier"]),
            ["Apache Software License", "MIT License"],
        )
        self.assertEqual(pkg_info["license_metadata"], "BSD-3-Clause")
        self.assertFalse(pkg_info["license_expression"])
        self.assertEqual(
            pkg_info["license"],
            ["Apache Software License", "BSD-3-Clause", "MIT License"],
        )
        self.assertEqual(set(pkg_info["license"]), license_names)

    def test_falsey_arguments_are_rejected(self) -> None:
        """A falsey `pkg` or `conf` raises `ValueError` (CWE-1287)."""
        pkg = _LicensedDistribution()
        conf = Configuration()
        falsey_values: list[Any] = [None, "", 0, [], {}]
        for value in falsey_values:
            with self.subTest(arg="pkg", value=value):
                self.assertRaises(
                    ValueError, _collect_package_licenses, value, conf
                )
            with self.subTest(arg="conf", value=value):
                self.assertRaises(
                    ValueError, _collect_package_licenses, pkg, value
                )


class ShouldWarnOnTests(unittest.TestCase):
    """Unit tests for `_should_warn_on`."""

    def test_no_warn_on_licenses_never_warns(self) -> None:
        """An empty `--warn-on` means no check, in both match modes."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertEqual(
                    _should_warn_on({"MIT", "GPL-3.0"}, set(), partial_match),
                    set(),
                )

    def test_exact_match_returns_the_package_licenses(self) -> None:
        """An exact match returns the matching license of the package."""
        result = _should_warn_on({"MIT", "GPL-3.0"}, {"GPL-3.0"}, False)
        self.assertEqual(result, {"GPL-3.0"})

    def test_exact_match_is_case_insensitive(self) -> None:
        """The case is ignored, and the package spelling is returned."""
        result = _should_warn_on({"GPL-3.0", "MIT"}, {"gpl-3.0"}, False)
        self.assertEqual(result, {"GPL-3.0"})

    def test_exact_match_does_not_match_a_part_of_a_license(self) -> None:
        """Without `--partial-match`, a part of a license is not a match."""
        self.assertEqual(
            _should_warn_on({"GNU General Public License"}, {"GPL"}, False),
            set(),
        )

    def test_exact_match_without_coincidence_is_empty(self) -> None:
        """No license in common gives an empty set."""
        self.assertEqual(_should_warn_on({"MIT"}, {"GPL-3.0"}, False), set())

    def test_partial_match_matches_a_part_of_a_license(self) -> None:
        """With `--partial-match`, the value only needs to be contained."""
        result = _should_warn_on(
            {"GNU General Public License v3", "MIT License"},
            {"general public"},
            True,
        )
        self.assertEqual(result, {"GNU General Public License v3"})

    def test_partial_match_is_case_insensitive(self) -> None:
        """The case is ignored in a partial match too."""
        result = _should_warn_on({"MIT License"}, {"MIT LICENSE"}, True)
        self.assertEqual(result, {"MIT License"})

    def test_partial_match_returns_each_matching_license_once(self) -> None:
        """Several values matching one license return it only once."""
        result = _should_warn_on(
            {"Apache Software License", "MIT License"},
            {"apache", "software"},
            True,
        )
        self.assertEqual(result, {"Apache Software License"})

    def test_partial_match_without_coincidence_is_empty(self) -> None:
        """Nothing contained gives an empty set."""
        self.assertEqual(
            _should_warn_on({"MIT License"}, {"GPL"}, True), set()
        )

    def test_package_without_licenses_never_warns(self) -> None:
        """An empty set of package licenses has nothing to warn about."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertEqual(
                    _should_warn_on(set(), {"GPL"}, partial_match), set()
                )


class CheckFailOnTests(unittest.TestCase):
    """Unit tests for the decision of `_check_fail_on`."""

    def _exits(
        self,
        license_names: set[str],
        fail_on_licenses: set[str],
        partial_match: bool,
    ) -> bool:
        """Return True if the check exits (and then with exit code 1)."""
        with _captured_stderr():
            try:
                _check_fail_on(
                    license_names,
                    fail_on_licenses,
                    partial_match,
                    _PKG_INFO,  # type: ignore[arg-type]
                )
            except SystemExit as exc:
                self.assertEqual(exc.args[1], 1)
                return True
        return False

    def test_no_fail_on_licenses_never_exits(self) -> None:
        """An empty `--fail-on` means no check, in both match modes."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertFalse(
                    self._exits({"GPL-3.0"}, set(), partial_match)
                )

    def test_exact_match_exits(self) -> None:
        """A `--fail-on` license of the package exits."""
        self.assertTrue(self._exits({"MIT", "GPL-3.0"}, {"GPL-3.0"}, False))

    def test_exact_match_is_case_insensitive(self) -> None:
        """The case is ignored."""
        self.assertTrue(self._exits({"GPL-3.0"}, {"gpl-3.0"}, False))

    def test_exact_match_does_not_match_a_part_of_a_license(self) -> None:
        """Without `--partial-match`, a part of a license does not exit."""
        self.assertFalse(
            self._exits({"GNU General Public License"}, {"GPL"}, False)
        )

    def test_without_coincidence_does_not_exit(self) -> None:
        """No license in common does not exit, in both match modes."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertFalse(
                    self._exits({"MIT"}, {"GPL-3.0"}, partial_match)
                )

    def test_partial_match_exits(self) -> None:
        """With `--partial-match`, a contained value exits."""
        self.assertTrue(
            self._exits({"GNU General Public License v3"}, {"general"}, True)
        )

    def test_partial_match_is_case_insensitive(self) -> None:
        """The case is ignored in a partial match too."""
        self.assertTrue(self._exits({"MIT License"}, {"MIT LICENSE"}, True))

    def test_package_without_licenses_does_not_exit(self) -> None:
        """An empty set of package licenses has nothing to fail on."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertFalse(self._exits(set(), {"GPL"}, partial_match))


class CheckAllowOnlyTests(unittest.TestCase):
    """Unit tests for the decision of `_check_allow_only`."""

    def _exits(
        self,
        license_names: set[str],
        allow_only_licenses: set[str],
        partial_match: bool,
    ) -> bool:
        """Return True if the check exits (and then with exit code 1)."""
        with _captured_stderr():
            try:
                _check_allow_only(
                    license_names,
                    allow_only_licenses,
                    partial_match,
                    _PKG_INFO,  # type: ignore[arg-type]
                )
            except SystemExit as exc:
                self.assertEqual(exc.args[1], 1)
                return True
        return False

    def test_no_allow_only_licenses_never_exits(self) -> None:
        """An empty `--allow-only` means no check, in both match modes."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertFalse(
                    self._exits({"GPL-3.0"}, set(), partial_match)
                )

    def test_allowed_license_does_not_exit(self) -> None:
        """A license in `--allow-only` does not exit."""
        self.assertFalse(self._exits({"MIT"}, {"MIT", "Apache-2.0"}, False))

    def test_allowed_license_is_case_insensitive(self) -> None:
        """The case is ignored."""
        self.assertFalse(self._exits({"MIT"}, {"mit"}, False))

    def test_not_allowed_license_exits(self) -> None:
        """A license not in `--allow-only` exits."""
        self.assertTrue(self._exits({"GPL-3.0"}, {"MIT"}, False))

    def test_exact_match_does_not_allow_a_part_of_a_license(self) -> None:
        """Without `--partial-match`, a part of a license is not allowed."""
        self.assertTrue(self._exits({"MIT License"}, {"mit"}, False))

    def test_partial_match_allows_a_part_of_a_license(self) -> None:
        """With `--partial-match`, a contained value allows the license."""
        self.assertFalse(self._exits({"MIT License"}, {"mit"}, True))

    def test_partial_match_not_contained_exits(self) -> None:
        """With `--partial-match`, nothing contained still exits."""
        self.assertTrue(self._exits({"GPL-3.0"}, {"mit"}, True))

    def test_one_allowed_license_is_enough(self) -> None:
        """A package with several licenses passes if any of them is allowed."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertFalse(
                    self._exits({"MIT", "GPL-3.0"}, {"MIT"}, partial_match)
                )

    def test_every_license_not_allowed_exits(self) -> None:
        """A package with several licenses exits if none is allowed."""
        for partial_match in (False, True):
            with self.subTest(partial_match=partial_match):
                self.assertTrue(
                    self._exits(
                        {"GPL-3.0", "AGPL-3.0"}, {"MIT"}, partial_match
                    )
                )

    def test_partially_allowed_licenses_do_not_exit(self) -> None:
        """Fewer uncommon licenses than licenses means some are allowed."""
        self.assertFalse(
            self._exits(
                {"MIT License", "Apache Software License", "GPL-3.0"},
                {"mit", "apache"},
                True,
            )
        )
