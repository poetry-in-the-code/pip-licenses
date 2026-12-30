# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et

# pip-licenses.output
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
start of a formula gets a leading apostrophe, which Excel/Calc/Sheets
strip on open and keep the value as text. This is a formatting
convention of those applications, not a guarantee: other CSV readers
keep the apostrophe as part of the value, and Excel can drop it again
when the file is saved and reopened (see OWASP CSV Injection).

`--format=csv` is deliberately left untouched; this module only adds
`--format=csv-sheet`.
"""

import unicodedata

from ._csv import (
    CSVPrettyTable,
    encodeable,
)

_FORMULA_CHARS: tuple = ("=", "+", "-", "@")
"""First characters that make a spreadsheet treat a cell as a formula."""

_FORMULA_CONTROLS: tuple = ("\t", "\r", "\n")
"""Leading control characters a spreadsheet may strip, exposing what follows.

Tab, carriage return and line feed are listed next to the formula
characters on OWASP's CSV injection page. They are matched literally
because NFKC leaves them alone.
"""


def _needs_guard(val: encodeable) -> bool:
    """Whether a raw cell value starts with a spreadsheet-formula prefix.

    The first character is normalised with NFKC before the comparison, so
    full-width forms (U+FF1D, U+FF0B, U+FF0D, U+FF20) and the
    small or superscript variants are caught by the same check as their
    ASCII counterparts. Tab, CR and LF are checked as-is.

    Not part of the public API.
    """
    text = str(val)
    if not text:
        return False
    first = text[0]
    if first in _FORMULA_CONTROLS:
        return True
    return unicodedata.normalize("NFKC", first) in _FORMULA_CHARS


def _sanitize_cell_value(val: encodeable) -> str:
    """Prefix a formula-shaped cell value with an apostrophe.

    See `_needs_guard` for the prefixes that are recognised.

    Not part of the public API.
    """
    text = str(val)
    return "'" + text if _needs_guard(text) else text


class CSVSheetPrettyTable(CSVPrettyTable):
    """CSV table whose cells are guarded for opening in a spreadsheet."""

    @staticmethod
    def _prepare_cell(val: encodeable) -> encodeable:
        """Leave the raw value for prettytable to format."""
        return val

    @staticmethod
    def _post_format_cell(raw: encodeable, formatted: str) -> str:
        """Add the apostrophe after formatting.

        The prefix is detected on the raw value (a leading tab would be
        gone once prettytable expands it) but the apostrophe is added to
        the formatted text, so tab expansion stays identical to
        `--format=csv`.
        """
        return "'" + formatted if _needs_guard(raw) else formatted


__all__ = [
    """CSVSheetPrettyTable""",
]
