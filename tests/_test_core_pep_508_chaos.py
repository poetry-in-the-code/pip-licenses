# tests.test_core_pep_508_chaos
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


import csv
import json
from html.parser import HTMLParser
from io import StringIO
from unittest.mock import patch

from piplicenses import normalize_pkg_name
from piplicenses.cli import create_parser
from piplicenses.output import create_output_string

from . import unittest


def _package(name: str) -> dict:
    return {
        "name": normalize_pkg_name(
            name,
        ),  # e.g., actual expected pep-508 (and pep-503) normalization
        "version": "1.2.3-rc4",
        "license_classifier": ["MIT License"],
        "license_metadata": "MIT",
        "license_expression": "MIT",
        "license": ["MIT"],
    }


def _render(format_name: str, package: dict) -> str:
    args = create_parser().parse_args([f"--format={format_name}"])
    with patch(
        "piplicenses.output.tables.get_packages",
        return_value=[package],
    ):
        return create_output_string(args)


def _unescaped_pipe_count(line: str) -> int:
    count = 0
    escaped = False
    for char in line:
        if char == "|" and not escaped:
            count += 1
        # filp-flop escape state
        escaped = bool(char == "\\" and not escaped)
    return count


class _RowCounter(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows = 0

    # Caution: This nasty thing violates the Liskov substitution principle (because python does allow it)
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str]]) -> None:  # type: ignore[override]
        if tag.lower() == "tr":
            self.rows += 1


class DistributionPEP508ChaosTests(unittest.TestCase):
    """Tests of basic hardening of how non-pep508 names are handled."""

    def test_json_and_csv_round_trip_cell_delimiters_and_newlines(
        self,
    ) -> None:
        payload = 'demo,"quoted",\nsecond line'
        package = _package(payload)

        json_rows = json.loads(_render("json", package))
        self.assertNotEqual(
            json_rows[0]["Name"],
            payload,
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
            # also possibly a CWE-116 (... if it can reach output unescaped)
        )

        csv_rows = list(csv.reader(StringIO(_render("csv", package))))
        self.assertNotEqual(
            csv_rows[1][0],
            payload,
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)"
            "& this probably be a path to a [CWE-116]"
            "(https://cwe.mitre.org/data/definitions/116.html)",
        )

    # PoC input names reach if pep-508 or pep-503 were bypassed
    def test_license_finder_json_preserves_the_name_as_data(self) -> None:
        payload = 'demo, "quoted"\nsecond line'
        rows = json.loads(_render("json-license-finder", _package(payload)))

        self.assertNotEqual(
            rows[0]["name"],
            payload,
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
        )
        self.assertEqual(
            rows[0]["name"],
            normalize_pkg_name(payload),
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
        )
        self.assertEqual(rows[0]["licenses"], ["MIT"])

    def test_html_escapes_markup_and_keeps_one_data_row(self) -> None:
        payload = "<script>alert(1)</script> | injected"
        rendered = _render("html", _package(payload))
        self.assertNotEqual(
            rendered,
            payload,
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
        )
        self.assertNotIn(
            "<script>",
            rendered.lower(),
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
        )
        self.assertNotIn(
            "&lt;script&gt;",  # this is still a problem
            rendered.lower(),
            "PEP-508 bypassed, this is a [CWE-228]"
            "(https://cwe.mitre.org/data/definitions/228.html)!",
        )
        parser = _RowCounter()
        parser.feed(rendered)
        self.assertEqual(parser.rows, 2)  # header plus one package

    def test_markup_tables_can_not_see_invalid_pkg_name(
        self,
    ) -> None:
        payload = "SAFE | INJECT\n| FORGED | 9.9 | MIT |"
        package = _package(payload)

        # These are acceptance tests for the table-cell boundary: keep a
        # malicious multiline value in one physical package row, with only
        # the three configured columns.
        for format_name in ("markdown", "rst", "confluence"):
            with self.subTest(format=format_name):
                rendered = _render(format_name, package)
                payload_lines = [
                    line
                    for line in rendered.splitlines()
                    if "SAFE" in line or "FORGED" in line
                ]
                self.assertLess(
                    len(payload_lines),
                    1,
                    "PEP-508 bypassed, this is a [CWE-228]"
                    "(https://cwe.mitre.org/data/definitions/228.html)!\n"
                    "Some input row value does appear to reached output:\n"
                    f"{rendered}",
                )
                # see next test (it typically skips when this test also passes)

    def test_markup_tables_do_not_turn_cell_text_into_extra_columns_or_rows(
        self,
    ) -> None:
        payload = "SAFE | INJECT\n| FORGED | 9.9 | MIT |"
        package = _package(payload)

        # These are acceptance tests for the table-cell boundary: keep a
        # malicious multiline value in one physical package row (not line), with only
        # the three configured columns (which may depending on format be 1 or more lines).
        # we fail the single line test as the rendered.splitline either expands the `\n`
        # or truncated the cell somewhere between SAFE and FORGED
        for format_name in ("markdown", "rst", "confluence"):
            with self.subTest(format=format_name):
                rendered = _render(format_name, package)
                payload_lines = [
                    line
                    for line in rendered.splitlines()
                    if "SAFE" in line or "FORGED" in line
                ]
                if len(payload_lines) >= 1:
                    self.assertNotEqual(
                        len(payload_lines),
                        1,
                        "Input row value reached output "
                        f"apparently unescaped:\n{rendered}",
                    )
                    self.assertEqual(
                        _unescaped_pipe_count(payload_lines[0]),
                        4,
                        "Input row value reached output "
                        f"apparently unescaped:\n{rendered}",
                    )
                else:  # just skip if output not reached
                    raise unittest.SkipTest(
                        "Chaos test inputs can't seem to reach output at all. This is good."
                    ) from None

    def test_large_value_survives_json_serialization(self) -> None:
        payload = "Z" * (64 * 1024)
        rows = json.loads(_render("json", _package(payload)))
        # check it was NOT passed raw
        self.assertNotEqual(
            rows[0]["Name"],
            payload,
            "Large names are not being normalized at all",
        )
        # check it was dropped to lowercase
        self.assertEqual(
            rows[0]["Name"],
            payload.lower(),
            "Large names are seemingly not being handled at all",
        )

    def test_plain_formats_render_adversarial_text_without_crashing(
        self,
    ) -> None:
        payload = "name | value\nsecond line\tend"
        for format_name in ("plain", "plain-vertical"):
            with self.subTest(format=format_name):
                rendered = _render(format_name, _package(payload))
                self.assertTrue(
                    rendered,
                    f"Nothing rendered, even in {format_name}",
                )
                self.assertIn(
                    "name",
                    rendered,
                    f"Nothing expected rendered, even name-like in {format_name}",
                )


__all__ = [
    """DistributionPEP508ChaosTests""",
]
