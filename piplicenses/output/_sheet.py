# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et

# pip-licenses.output._sheet
#
# MIT License
#
# Copyright (c) 2018-2025 raimon
# Copyright (c) 2025-2027 Mr. Walls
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


"""Spreadsheet-oriented CSV variant (see GHI-490).

A cell whose text starts with a character a spreadsheet may read as the
start of a formula gets a leading apostrophe, which consumers like
Excel/Calc/Sheets strip on open and keep the value as text. This is a
formatting convention of those applications, not a guarantee: other
CSV readers keep the apostrophe as part of the value, and Excel can
drop it again when the file is saved and reopened (see OWASP CSV Injection).

`--format=csv` is deliberately left untouched; this module only adds
`--format=csv-sheet`.

Special thanks to Rahul Ranjan (aka rahul05ranjan), for their initial
contributions on this format variant.

"""

import unicodedata

# See https://github.com/poetry-in-the-code/pip-licenses/issues/360
# should just bridge this type import
from . import strs
from ._csv import (
    COMMA,
    CSVPrettyTable,
    _esc_quotes,
    encodeable,
)

_FORMULA_CHARS: tuple = ("=", "+", "-", "@")
"""First characters that can make a spreadsheet treat a cell as a formula.

E.g.,

    >>> formula_test = "Apache-2.0"
    >>> for _magic in _FORMULA_CHARS:
    ...     _test_case_str = f"{_magic}{formula_text}"
    ...     if _test_case_str.startswith(_magic):
    ...         print(f"{_test_case_str} can look like a formula.")
    ...
    '=Apache-2.0 can look like a formula.'
    '+Apache-2.0 can look like a formula.'
    '-Apache-2.0 can look like a formula.'
    '@Apache-2.0 can look like a formula.'
    >>>

"""

_FORMULA_CONTROLS: tuple = ("\t", "\r", "\n")
"""Leading control characters a spreadsheet may strip, exposing what follows.

Tab, carriage return and line feed are listed next to the formula
characters on OWASP's CSV injection page. They are matched literally
because NFKC leaves them alone.
"""


def _sanitize_cell_value(val: encodeable) -> str:
    """Prefix a formula-shaped cell value with an apostrophe.

    The first character is normalised with NFKC before the comparison, so
    full-width forms (U+FF1D, U+FF0B, U+FF0D, U+FF20) and the
    small or superscript variants are caught by the same check as their
    ASCII counterparts. Tab, CR and LF are checked as-is.

    Not part of the public API.
    """
    text = str(val or "")
    if not text:
        return text
    first = text[0]
    if first in _FORMULA_CONTROLS:
        return "'" + text
    if unicodedata.normalize("NFKC", first) in _FORMULA_CHARS:
        return "'" + text
    return text


class CSVSheetPrettyTable(CSVPrettyTable):
    """CSV table whose cells are guarded for opening in a spreadsheet."""

    @staticmethod
    def _prepare_cell(val: encodeable) -> str:
        """Guard the raw cell value (before prettytable formats the row)."""
        if not isinstance(val, (bytes, str, type(None))):
            if val:
                return _sanitize_cell_value(val)
            else:
                return ""
        else:
            raise TypeError(
                "Expected some kind of text like cell-contents!"
                f"Got {type(val)} instead.",
            ) from NotImplementedError(
                "Multiple value fields are not implemented"
                "for CSVSheetPrettyTable/CSVPrettyTable yet.",
            )

    def get_string(self, **kwargs: strs) -> str:
        options = self._get_options(kwargs)
        rows = self._get_rows(options)
        # NOTE: applied to the raw rows, before prettytable formats them
        # (it expands tabs into spaces, so a tab prefix would be lost).
        prepared_rows = [
            [self._prepare_cell(val) for val in row] for row in rows
        ]
        formatted_rows = self._format_rows(prepared_rows)

        lines: list[str] = []
        formatted_header = COMMA.join(
            [
                f'"{_esc_quotes(self._prepare_cell(val))}"'
                for val in self._field_names
            ]
        )
        lines.append(formatted_header)
        lines.extend(
            [
                COMMA.join([f'"{_esc_quotes(val)}"' for val in row])
                for row in formatted_rows
            ]
        )

        return "\n".join(lines)


__all__ = [
    """CSVSheetPrettyTable""",
]
