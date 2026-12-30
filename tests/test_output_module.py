# tests.test_output_module
#
# MIT License
#
# Copyright (c) 2026 Mr. Walls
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


"""Test harness for output modules.

This module tests the internal output components and their helpers.

1. Tests the field helpers of create_licenses_table (output.tables).
2. Tests the column order of create_summary_table (output.tables).
3. Tests some (possibly output reaching?) chaos resilience (output._sanitize). (WIP)

"""

from . import unittest
from ._test_distribution_core_chaos import (
    DistributionCoreChaosTests,  # noqa: F401 -- Import as part of test API
)

# MARK: Test Classes
from ._test_output_tables import (
    CreateLicensesTableHelperTests,  # noqa: F401 -- Import as part of test API
    CreateSummaryTableTests,  # noqa: F401 -- Import as part of test API
)


class CSVSheetFormatTests(unittest.TestCase):
    """Tests for the spreadsheet-oriented CSV variant (see GHI #490)."""

    @staticmethod
    def _table() -> "CSVSheetPrettyTable":  # noqa: F821
        from piplicenses.output._sheet import CSVSheetPrettyTable

        return CSVSheetPrettyTable(["Name", "Author"])

    def test_ascii_formula_prefixes_get_an_apostrophe(self) -> None:
        table = self._table()
        table.add_row(["pkg", '=HYPERLINK("http://evil", "x")'])
        table.add_row(["pkg2", "+cmd|'/c calc'!A0"])
        table.add_row(["pkg3", "-2+3+cmd|'/c calc'!A0"])
        table.add_row(["pkg4", "@SUM(1+1)"])
        result = table.get_string()
        self.assertIn("'=HYPERLINK", result)
        self.assertIn("'+cmd", result)
        self.assertIn("'-2+3", result)
        self.assertIn("'@SUM", result)

    def test_control_prefixes_get_an_apostrophe(self) -> None:
        # Run through get_string(): the guard has to see the raw value
        # before prettytable expands tabs into spaces. Tab expansion is
        # checked against plain CSV in test_tab_expansion_matches_plain_csv.
        table = self._table()
        table.add_row(["cr", chr(13) + "WEBSERVICE(x)"])
        table.add_row(["lf", chr(10) + "WEBSERVICE(x)"])
        result = table.get_string()
        self.assertIn("'" + chr(13) + "WEBSERVICE(x)", result)
        self.assertIn("'" + chr(10) + "WEBSERVICE(x)", result)

    def test_tab_expansion_matches_plain_csv(self) -> None:
        # Adding the apostrophe after formatting keeps the tab stop the
        # same as --format=csv (prettytable 3.16 keeps the tab, newer
        # releases expand it to spaces).
        from piplicenses.output._csv import CSVPrettyTable

        plain = CSVPrettyTable(["Name", "Author"])
        sheet = self._table()
        row = ["tab", chr(9) + "WEBSERVICE(x)"]
        plain.add_row(row)
        sheet.add_row(row)
        plain_line = plain.get_string().splitlines()[1]
        sheet_line = sheet.get_string().splitlines()[1]
        prefix = '"tab","'
        expected = prefix + "'" + plain_line[len(prefix):]
        self.assertEqual(sheet_line, expected)

    def test_full_width_prefixes_are_normalised(self) -> None:
        table = self._table()
        table.add_row(["fw1", "\uff1d1+1"])
        table.add_row(["fw2", "\uff0b1+1"])
        table.add_row(["fw3", "\uff0d1+1"])
        table.add_row(["fw4", "\uff201+1"])
        result = table.get_string()
        for marker in ("\uff1d1+1", "\uff0b1+1", "\uff0d1+1", "\uff201+1"):
            self.assertIn("'" + marker, result)

    def test_compatibility_variants_are_guarded(self) -> None:
        # Small and superscript forms normalise to the ASCII prefixes.
        from piplicenses.output._sheet import _sanitize_cell_value

        for value in (
            "\ufe66x",
            "\ufe62x",
            "\ufe63x",
            "\ufe6bx",
            "\u207ax",
        ):
            self.assertTrue(
                _sanitize_cell_value(value).startswith("'"),
                msg="not guarded: " + repr(value),
            )

    def test_normal_cells_are_unchanged(self) -> None:
        table = self._table()
        table.add_row(["example", "MIT"])
        table.add_row(["dash-middle", "Apache-2.0"])
        table.add_row(["plus-in-middle", "a+b"])
        table.add_row(["empty", ""])
        table.add_row(["space-first", " =not-a-prefix"])
        result = table.get_string()
        self.assertIn('"MIT"', result)
        self.assertIn('"Apache-2.0"', result)
        self.assertIn('"a+b"', result)
        self.assertIn('" =not-a-prefix"', result)

    def test_quotes_are_still_escaped_after_the_guard(self) -> None:
        table = self._table()
        table.add_row(["pkg", '=HYPERLINK("http://evil","say ""hi""")'])
        result = table.get_string()
        self.assertIn("'=HYPERLINK", result)
        self.assertIn('""hi""', result)

    def test_header_is_guarded_too(self) -> None:
        from piplicenses.output._sheet import CSVSheetPrettyTable

        table = CSVSheetPrettyTable(["Name", "=Header"])
        table.add_row(["pkg", "MIT"])
        self.assertIn('"\'=Header"', table.get_string())

    def test_raw_csv_format_is_untouched(self) -> None:
        from piplicenses.output._csv import CSVPrettyTable

        table = CSVPrettyTable(["Name", "Author"])
        table.add_row(["pkg", "=HYPERLINK(1)"])
        table.add_row(["pkg2", chr(9) + "WEBSERVICE(x)"])
        result = table.get_string()
        self.assertNotIn("'", result)
        self.assertIn('"=HYPERLINK(1)"', result)

    def test_csv_sheet_is_selectable_from_the_cli(self) -> None:
        from piplicenses.cli import FormatArg
        from piplicenses.cli.pseudo_choices import choices_from_enum

        self.assertIn("csv-sheet", choices_from_enum(FormatArg))
        self.assertEqual(FormatArg.CSV_SHEET.name, "CSV_SHEET")


if __name__ == "__main__":
    # Run tests with unittest
    unittest.main(verbosity=2)
