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


from typing import Union

from .. import (
    __pkgname__,  # noqa: F401 -- Re-export as part of data API
    __version__,  # noqa: F401 -- Re-export as part of data API
)

# Breaking change: version 6 will transition to support PEP-305 csv instead of pretty table (as csv is built-in)
from . import (
    cast,
    strs,
)
from ._prettytable_bridge import PrettyTable

encodeable = Union[bytes, str]


COMMA: str = ","
"""Just the comma in CSV."""


class CSVPrettyTable(PrettyTable):
    """PrettyTable-like class exporting to CSV"""

    @staticmethod
    def _prepare_cell(val: encodeable) -> encodeable:
        """Hook applied to a cell (or header) before it is quote-escaped.

        The plain CSV format writes every value exactly as it was given.
        Subclasses can override this to adjust values on the way out
        (see `piplicenses.output._sheet`).

        Not part of the public API.
        """
        return val

    @staticmethod
    def _post_format_cell(raw: encodeable, formatted: str) -> str:
        """Hook applied to a formatted cell (or header), with its raw value.

        Lets a subclass add a prefix after prettytable has done its
        formatting (see `piplicenses.output._sheet`), so the cell is
        formatted exactly as it is for `--format=csv`.

        Not part of the public API.
        """
        return formatted

    def get_string(self, **kwargs: strs) -> str:  # skipcq: PY-R1000 -- to be cleaned up before v6.2
        def _esc_quotes(val: encodeable) -> str:
            """
            Meta-escaping double quotes
            https://tools.ietf.org/html/rfc4180
            """
            try:
                return cast(str, val).replace('"', '""')
            except UnicodeDecodeError:  # pragma: no cover
                return cast(bytes, val).decode("utf-8").replace('"', '""')
            except UnicodeEncodeError:  # pragma: no cover
                return str(
                    cast(str, val).encode("unicode_escape").replace('"', '""')  # type: ignore[arg-type]
                )

        options = self._get_options(kwargs)
        rows = self._get_rows(options)
        # NOTE: `_prepare_cell` sees the raw value, before prettytable
        # formats the row (it expands tabs into spaces, so a tab prefix
        # would be lost). `_post_format_cell` then gets both the raw value
        # and the formatted text, so a guard can be added without moving
        # a tab stop.
        prepared_rows = [
            [self._prepare_cell(val) for val in row] for row in rows
        ]
        formatted_rows = [
            [
                self._post_format_cell(raw, formatted)
                for raw, formatted in zip(row, formatted_row)
            ]
            for row, formatted_row in zip(rows, self._format_rows(prepared_rows))
        ]

        lines: list[str] = []
        formatted_header = COMMA.join(
            [
                f'"{_esc_quotes(self._post_format_cell(val, self._prepare_cell(val)))}"'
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
    """COMMA""",
    """CSVPrettyTable""",
]
