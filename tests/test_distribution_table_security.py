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
from pathlib import Path
from typing import Union
from unittest.mock import patch

from piplicenses import core
from piplicenses.cli import create_parser
from piplicenses.output import create_output_string

from . import unittest
from ._distribution_fixture import PackageSpec, create_distribution_fixture

_PackageInfo = dict[
    str,
    Union[str, list[str], dict[str, Union[str, list[str], None]]],
]

FORMATS = ("markdown", "rst", "confluence")
EXPECTED_COLUMNS = 4  # Name, Version, License, Description


def _metadata(summary: str) -> str:
    # A folded Summary value can contain a newline when read from email
    # metadata. Use raw_metadata to exercise the parser with that input.
    return (
        "Metadata-Version: 2.4\n"
        "Name: chaos-case\n"
        "Version: 1.0\n"
        "License: MIT\n"
        f"Summary: {summary}\n"
    )


def _run_fixture(
    site_packages: Path, summary: str, format_name: str
) -> tuple[_PackageInfo, str]:
    info_dir = create_distribution_fixture(
        site_packages,
        PackageSpec(
            name="chaos-case",
            version="1.0",
            license_files=(),
            raw_metadata=_metadata(summary),
        ),
    )
    args = create_parser().parse_args(
        [f"--format={format_name}", "--with-description"]
    )

    # Keep real metadata discovery and output formatting; constrain discovery
    # to this test's temporary environment instead of the host environment.
    with patch(
        "piplicenses.core._check_python_arg_for_search_path",
        return_value=[str(site_packages)],
    ):
        packages = list(core.get_packages(args))
        rendered = create_output_string(args)

    if not packages:
        raise AssertionError(
            f"Fixture distribution was not discovered: {info_dir}"
        )

    return packages[0], rendered


def _unescaped_pipe_count(line: str) -> int:
    """Count table separators, excluding backslash-escaped pipes."""
    count = 0
    escaped = False
    for char in line:
        if char == "|" and not escaped:
            count += 1
        # filp-flop escape state
        escaped = bool(char == "\\" and not escaped)
    return count


class DistributionTableSmugglingTests(unittest.TestCase):
    """Tests for anti table smuggling hardening."""

    @staticmethod
    def _render(
        tmp_path: Path, summary: str, format_name: str
    ) -> tuple[_PackageInfo, str]:
        site_packages = tmp_path / "site-packages"
        site_packages.mkdir()
        return _run_fixture(site_packages, summary, format_name)

    def test_pipe_characters_remain_inside_the_description_cell(self) -> None:
        summary = "CELL-START ordinary | forged-cell | forged-cell-end"

        for format_name in FORMATS:
            with (
                self.subTest(format=format_name),
                tempfile.TemporaryDirectory() as tmp,
            ):
                package, rendered = self._render(
                    Path(tmp), summary, format_name
                )

                # Core must retain the actual metadata value.
                self.assertEqual(package["summary"], summary)
                row = ""
                try:
                    row = next(
                        line
                        for line in rendered.splitlines()
                        if "CELL-START" in line
                    )
                except (StopIteration, RuntimeError) as _stop_cause:
                    self.fail(_stop_cause)
                if format_name == "markdown":
                    self.assertEqual(
                        _unescaped_pipe_count(row),
                        EXPECTED_COLUMNS + 1,
                        f"Input pipes created apparent table cells:\n{rendered}",
                    )

    def test_newline_and_pipe_payload_do_not_create_an_extra_table_row(
        self,
    ) -> None:
        summary = "ROW-START ordinary text\n | FORGED-ROW | 999 | MIT |"

        for format_name in FORMATS:
            with (
                self.subTest(format=format_name),
                tempfile.TemporaryDirectory() as tmp,
            ):
                package, rendered = self._render(
                    Path(tmp), summary, format_name
                )
                self.assertIn("ROW-START", package["summary"])
                self.assertIn("FORGED-ROW", package["summary"])
                # check it reaches at all
                self.assertIn(
                    "ROW-START",
                    rendered,
                    f"Multi-line inputs did not reach output: {rendered}",
                )
                self.assertIn(
                    "FORGED-ROW",
                    rendered,
                    f"Multi-line inputs did not reach output: {rendered}",
                )
                # check how it reaches
                lines = rendered.splitlines()
                start_line = ""
                try:
                    start_line = next(
                        line for line in lines if "ROW-START" in line
                    )
                except (StopIteration, RuntimeError) as _stop_cause:
                    self.fail(_stop_cause)

                # The input's second line must not become a separate physical
                # row. Escaping/encoding it onto the original row is allowed.
                if format_name == "markdown":
                    self.assertIn("FORGED-ROW", start_line)  # markdown only
                    self.assertFalse(
                        any(
                            "FORGED-ROW" in line and "ROW-START" not in line
                            for line in lines
                        ),
                        f"Input newline created a separate row:\n{rendered}",
                    )
                    self.assertEqual(
                        _unescaped_pipe_count(start_line),
                        EXPECTED_COLUMNS + 1,
                        f"Input altered the table structure:\n{rendered}",
                    )

    # to verify html tags are always quoted by sanitation in markdown
    # this test needs to be eventually fixed ...
    @unittest.expectedFailure
    def test_html_markup_is_not_emitted_as_an_active_tag(self) -> None:
        summary = (
            'TEXT-START <script>alert("fixture")</script> '
            "& <b>bold-looking text</b>"
        )

        for format_name in FORMATS:
            with (
                self.subTest(format=format_name),
                tempfile.TemporaryDirectory() as tmp,
            ):
                package, rendered = self._render(
                    Path(tmp), summary, format_name
                )

                self.assertIn("<script>", package["summary"])
                # TODO: enhance test to verify quotes
                # e.g.,
                # split lines in rendered by "`" (tick)
                # for each part of the line verify any html tag is balanced with closing tag
                # if not assert failure on rationale of partial quoted tag
                #
                # this inverted place holder just checks output is reachable, not that it is quoted
                # so circa 6.0.3 this test is expected to fail
                self.assertNotIn(
                    "<script",
                    rendered.lower(),
                    f"Input html reached output:\n{rendered}",
                )
                self.assertNotIn("<b>", rendered.lower())

    def test_inline_markdown_text_is_retained_without_relaxing_table_checks(
        self,
    ) -> None:
        # This is intentionally a characterization test: inline markup may
        # remain visible in Markdown output. The required invariant here is
        # that it cannot change the row or cell structure.
        summary = "INLINE-START **bold** and `code` [label](https://example.invalid/)"

        for format_name in FORMATS:
            with (
                self.subTest(format=format_name),
                tempfile.TemporaryDirectory() as tmp,
            ):
                package, rendered = self._render(
                    Path(tmp), summary, format_name
                )

                self.assertEqual(package["summary"], summary)
                row = ""
                try:
                    row = next(
                        line
                        for line in rendered.splitlines()
                        if "INLINE-START" in line
                    )
                except (StopIteration, RuntimeError) as _stop_cause:
                    self.fail(_stop_cause)
                self.assertIn("label", row)
                self.assertEqual(
                    _unescaped_pipe_count(row),
                    EXPECTED_COLUMNS + 1,
                    f"Inline text changed the table structure:\n{rendered}",
                )

    def test_large_metadata_value_is_not_truncated(self) -> None:
        summary = "LARGE-START " + ("x" * (32 * 1024))

        with tempfile.TemporaryDirectory() as tmp:
            package, rendered = self._render(Path(tmp), summary, "markdown")

        self.assertEqual(package["summary"], summary)
        self.assertIn(summary, rendered)
