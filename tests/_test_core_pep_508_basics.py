# tests.test_core_pep_508_basics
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


from unittest.mock import patch

from piplicenses import (
    _approximate_normal_pkg_name,
    normalize_pkg_name,
)

from . import unittest


class ApproximatePkgNameTests(unittest.TestCase):
    """Test PEP508 fallback units"""

    def test_decomposes_and_normalizes_unicode_name(self) -> None:
        self.assertEqual(
            _approximate_normal_pkg_name("Café Package!"),
            "cafe-package",
        )

    def test_replaces_runs_of_non_alphanumeric_characters(self) -> None:
        self.assertEqual(
            _approximate_normal_pkg_name("Foo...Bar___Baz"),
            "foo-bar-baz",
        )

    def test_nonempty_input_can_approximate_to_empty_string(self) -> None:
        self.assertEqual(_approximate_normal_pkg_name("☃"), "")

    def test_empty_input_raises_value_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "This is a CWE-248"):
            _approximate_normal_pkg_name("")


class NormalizePkgNameTests(unittest.TestCase):
    """Test Package name PEP-508 & PEP-503 normalization stuff."""

    def test_valid_name_is_lowercased_and_delimiters_are_normalized(
        self,
    ) -> None:
        self.assertEqual(
            normalize_pkg_name("My_Package...Name"),
            "my-package-name",
        )

    def test_single_character_name(self) -> None:
        # hint GHI-418 - for subtest k for all k where k is and ASCII letter
        # should self.assertEqual(normalize_pkg_name(k.upper()), k.lower()) etc.
        # for now:
        self.assertEqual(normalize_pkg_name("P"), "p")
        self.assertEqual(normalize_pkg_name("I"), "i")
        self.assertEqual(normalize_pkg_name("p"), "p")
        self.assertEqual(normalize_pkg_name("L"), "l")
        self.assertEqual(normalize_pkg_name("i"), "i")
        self.assertEqual(normalize_pkg_name("C"), "c")
        self.assertEqual(normalize_pkg_name("E"), "e")
        self.assertEqual(normalize_pkg_name("N"), "n")
        self.assertEqual(normalize_pkg_name("S"), "s")
        self.assertEqual(normalize_pkg_name("e"), "e")
        self.assertEqual(normalize_pkg_name("s"), "s")

    def test_valid_name_does_not_call_approximation(self) -> None:
        import piplicenses as _test_module

        with patch.object(
            _test_module,
            "_approximate_normal_pkg_name",
            side_effect=AssertionError("approximation should not be called"),
        ):
            self.assertEqual(
                _test_module.normalize_pkg_name("valid-name"), "valid-name"
            )

    def test_invalid_name_uses_approximation(self) -> None:
        self.assertEqual(
            normalize_pkg_name("Café Package!"),
            "cafe-package",
        )

    def test_empty_input_raises_from_approximation(self) -> None:
        # hint GHI-418 - for subtest n for all n where n is between 1 and INTMAX
        # should raise for normalize_pkg_name(X * n) where X is a single non-ASCII character
        with self.assertRaisesRegex(ValueError, "This is a CWE-248"):
            normalize_pkg_name("")

    def test_name_that_approximates_to_empty_uses_last_resort_name(
        self,
    ) -> None:
        original = "☃"
        result = normalize_pkg_name(original)

        self.assertEqual(
            result,
            f"_NON_PEP_508_NAME_{hash(repr(original))}",
        )

    def test_invalid_approximation_triggers_boundary_value_error(self) -> None:
        # This defensive branch is probably not reachable with the helper
        # for ordinary string input, but patching lets the test exercise it.
        import piplicenses as _test_module

        with (
            patch.object(
                _test_module,
                "_approximate_normal_pkg_name",
                return_value="not a valid name",
            ),
            self.assertRaises(ValueError),
        ):
            _test_module.normalize_pkg_name("also invalid")

    def test_truthy_non_string_input_raises_type_error(self) -> None:
        with self.assertRaises(TypeError):
            # test type violation at runtime
            normalize_pkg_name(7)  # type: ignore[arg-type]


__all__ = [
    """ApproximatePkgNameTests""",
    """NormalizePkgNameTests""",
]
