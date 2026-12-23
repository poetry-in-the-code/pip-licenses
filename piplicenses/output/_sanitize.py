# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et

# pip-licenses.output._sanitize
#
# MIT License
#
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


"""
## Sanitizer util
Context-specific encoders for displaying third-party values in table cells.

This module provides helpers for rendering values as literal-looking content
for three specific output contexts: reStructuredText (ReST) grid-table cells,
Markdown pipe-table cells, and Confluence wiki-markup table cells.
It also provides a plain pass-through option.

These functions are **not general-purpose sanitizers** and do not make
arbitrary input safe for every document format or insertion context. Use the
function that matches the exact downstream parser and the exact position where
its output will be inserted.

### Input

Accepted inputs are a string, bytes, `None`, a list of those values, or a
set of those values. Strings and bytes are single values, not iterables.
Bytes are decoded as UTF-8, with invalid byte sequences represented using
backslash escapes. `None` becomes the text `"None"`. Lists retain their
order; sets are sorted for stable output where their sort keys distinguish
their values. Unsupported input types raise `TypeError`.

### Output contexts

`sanitize_rest_table_cell(value)`
    Returns ReST inline-literal markup for use as content in a ReST grid-table
    cell. It encodes pipes, backticks, whitespace, and selected control
    characters so that values remain on one source line and do not act as
    table delimiters. It returns cell content, not a complete table.

`sanitize_markdown_table_cell(value)`
    Returns Markdown inline-code markup intended for a pipe-table cell. It
    chooses a backtick fence based on the input and encodes pipes and line
    breaks. Markdown flavors differ in table parsing and character-reference
    handling, so verify both source parsing and rendered output with the exact
    Markdown implementation used by the application.

`sanitize_confluence_table_cell(value)`
    Returns XHTML storage-format cell content: each value is HTML-escaped and
    wrapped in a `<code>` element. Insert this output as element content
    inside a Confluence storage-format `<td>`. A pipe character is ordinary
    text in this XHTML context; it is not a table-cell separator. This output
    is not for Confluence's legacy wiki-markup input format.

`sanitize_for_format(value, *, format_=...)`
    Dispatches to one of the format-specific functions. `format_` must be
    a _supported_ `piplicense.cli.pseudo_choices.FormatArg`.
    `PLAIN` returns a string input unchanged; other supported input shapes
    are normalized and joined with comma-space. Plain output is not encoded
    and is not safe to pass to a markup renderer as untrusted content.

## Secure integration

* Use the format-specific encoder only for the context it documents. Do not
  reuse its result in an HTML attribute, URL, script, CSS, another markup
  language, or a different document position.
* Keep table structure under the control of trusted code or a table-generation
  library (e.g., prettytable). Insert encoded output only as
  cell content; do not let input control row or cell boundaries, directives,
  element names, or attributes.
* Do not use `format="plain"` for untrusted input that will later be
  rendered or interpreted as markup. You still must validate it first.
* Avoid double-escaping or re-encoding the result. In particular, Confluence
  output contains trusted `<code>` tags and must be inserted as XHTML
  element content rather than escaped as ordinary text.
* Test the complete pipeline using the actual table generator, parser, and
  renderer. Include values containing pipes, backticks, markup-looking text,
  newlines, empty strings, Unicode, and control characters.
* Apply limits to input size, collection length, and individual value length
  before processing. This module does not impose resource limits.
* Consider a separate display policy for bidirectional controls, confusable
  Unicode, and unusual whitespace when values are shown in security-sensitive
  interfaces. Literal formatting does not prevent visually misleading text.

## Known limitations

Markdown dialects and ReST/Confluence processing pipelines differ. In
particular, a character reference inside a Markdown code span may be rendered
as its literal spelling rather than as the referenced character. Confirm the
desired display and table behavior in the target renderer.

HTML escaping does not validate every character permitted by an XHTML/XML
consumer. Some control characters or lone surrogate code points may still
cause invalid output or downstream errors.

The current Markdown helper does not correctly represent an empty value as a
valid inline code span.

TODO: Its doctests for some backtick-containing values may
also need correction. Resolve these issues and run the doctest suite before
relying on Markdown output in production.

## Security boundary

These functions are contextual output encoders, not validators, filters, or
guarantees that arbitrary third-party content is safe in every renderer.
Their security depends on correct use at the intended output boundary and on
the behavior of the downstream parser and renderer.

Not part of any public API.

These are internal utils; not general purpose sanitizers.
"""

from html import escape
from typing import Union

from ..cli.pseudo_choices import (
    FormatArg,
)

# see [GHI-360](https://github.com/poetry-in-the-code/pip-licenses/issues/360)
# eventually these probably go elsewhere and should just be imported here
Value = Union[str, bytes, None]  # e.g., GHI-360 -- should this be strLike
Input = Union[
    str, bytes, set[Value], list[Value], None
]  # GHI-360 -- setLike of strings


def _to_text(value: Value) -> str:
    """Convert one accepted value to text.

    ``None`` becomes the literal string ``"None"``. Bytes are decoded as UTF-8;
    invalid byte sequences are represented using backslash escapes.

    >>> _to_text("café")
    'café'
    >>> _to_text(b"hello")
    'hello'
    >>> _to_text(b"\\xff")
    '\\\\xff'
    >>> _to_text(None)
    'None'
    >>> _to_text(42)
    '42'
    >>> _to_text([42])
    Traceback (most recent call last):
    ...
    TypeError: Unsupported value type: list
    """
    if value is None:
        return "None"  # literally text representing Empty/None value (rather than Unknown)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="backslashreplace")
    if isinstance(value, str):
        return value
    if isinstance(value, (int, bool, float)):
        return str(value)
    raise TypeError(
        f"Unsupported value type: {type(value).__name__}"
    )  # fail closed


def _values(value: Input) -> list[str]:
    """Normalize a supported input shape to a list of strings.

    Strings and bytes are treated as single values, not iterables. Sets are
    sorted for deterministic output; lists retain their original order.

    >>> _values("one")
    ['one']
    >>> _values(b"two")
    ['two']
    >>> _values(None)
    ['None']
    >>> _values(["first", None, b"third"])
    ['first', 'None', 'third']
    >>> _values({"z", "a"})
    ['a', 'z']
    >>> _values([])
    []
    >>> _values([1])
    ['1']
    >>> _values(['before', ['injected breaks'], 'after'])
    Traceback (most recent call last):
    ...
    TypeError: Unsupported value type: list
    """
    if value is None or isinstance(value, (str, bytes)):
        items: list[Value] = [value]
    elif isinstance(value, (set, frozenset)):
        try:
            items = sorted(
                value, key=lambda item: (type(item).__name__, _to_text(item))
            )
        except TypeError as _cause:  # pragma: no cover
            raise TypeError(
                f"Unsupported input type: {type(value).__name__}"
            ) from _cause
    elif isinstance(value, list):
        items = value
    else:
        raise TypeError(
            f"Unsupported input type: {type(value).__name__}"
        )  # pragma: no cover

    return [_to_text(item) for item in items]


def _encode_rest_literal(text: str) -> str:
    """Encode text for safe inclusion inside a ReST inline literal.

    Backticks, pipes, whitespace, and control characters are represented with
    visible escape sequences. This keeps values on one line and prevents pipes
    from acting as grid-table cell separators.

    >>> _encode_rest_literal("plain café")
    'plain\\\\x20café'
    >>> _encode_rest_literal(r"\\`|")
    '\\\\x5c\\\\x60\\\\x7c'
    >>> _encode_rest_literal("a\\nb\\rc\\td")
    'a\\\\nb\\\\rc\\\\td'
    >>> _encode_rest_literal("\\x01\\x7f")
    '\\\\x01\\\\x7f'
    """
    out: list[str] = []
    for char in text:
        codepoint = ord(char)
        if char == "\\":
            out.append(r"\x5c")  # e.g., backslash
        elif char == "`":
            out.append(r"\x60")
        elif char == "|":
            out.append(r"\x7c")
        elif char == "\n":
            out.append(r"\n")
        elif char == "\r":
            out.append(r"\r")
        elif char == "\t":
            out.append(r"\t")
        elif char == " ":
            out.append(r"\x20")
        elif codepoint < 0x20 or codepoint == 0x7F:
            out.append(f"\\x{codepoint:02x}")
            # including r"\v" == r"\x0b"
        else:
            # TODO: add whitelist by codepoint ranges for internationally valid ranges here?
            # ...caveat: once we have an actual tests for both positive and negative inputs
            out.append(char)  # literals still pass through
    return "".join(out)  # reassemble


def sanitize_rest_table_cell(value: Input) -> str:
    """Return values as ReST inline literals for a grid-table cell.

    Values are separated by comma-space. This returns cell text only, not a
    complete table. It encodes line breaks as visible escapes so the output
    remains a single line.

    >>> sanitize_rest_table_cell("hello")
    '``hello``'
    >>> sanitize_rest_table_cell("a|b")
    '``a\\\\x7cb``'
    >>> sanitize_rest_table_cell(["two words", "line\\nbreak"])
    '``two\\\\x20words``, ``line\\\\nbreak``'
    >>> sanitize_rest_table_cell(None)
    '``None``'
    >>> sanitize_rest_table_cell([])
    ''
    >>> sanitize_rest_table_cell("")
    ''
    """
    return ", ".join(
        f"``{_encode_rest_literal(text)}``" for text in _values(value) if text
    )


def _encode_markdown_code_span(text: str) -> str:
    """Encode one value as a Markdown inline code span.

    The delimiter is longer than any run of backticks in the input. Pipes are
    written as character references so common pipe-table parsers do not treat
    them as cell separators. Line breaks and tabs become visible escapes.

    >>> _encode_markdown_code_span("plain")
    '`plain`'
    >>> _encode_markdown_code_span("a|b") == "`a\\|b`"
    True
    >>> _encode_markdown_code_span("a\\nb\\rc\\td")
    '`a\\\\nb\\\\rc\\\\td`'
    >>> _encode_markdown_code_span("has `tick`")
    '`` has `tick` ``'
    >>> _encode_markdown_code_span(" starts and ends ")
    '`  starts and ends  `'
    >>> _encode_markdown_code_span("")
    ''
    """
    content = (
        text.replace("|", r"\|")
        .replace("\r\n", r"\n")
        .replace("\r", r"\r")
        .replace("\n", r"\n")
        .replace("\t", r"\t")
        .replace("\v", r"\v")
    )

    longest_run = 0
    current_run = 0
    for char in content:
        if char == "`":
            current_run += 1
            longest_run = max(longest_run, current_run)
        else:
            current_run = 0

    fence = "`" * (longest_run + 1)

    # CommonMark trims certain edge spaces in code spans. Padding preserves
    # leading/trailing spaces and avoids edge backticks touching the fence.
    if content.startswith(("`", " ")) or content.endswith(("`", " ")):
        content = f" {content} "

    return f"{fence}{content}{fence}" if content else ""


def sanitize_markdown_table_cell(value: Input) -> str:
    """Return values as Markdown inline code spans for a pipe-table cell.

    Values are comma-space separated. The function handles backtick delimiters,
    table pipes, and line breaks; it returns cell content, not a whole table.

    The output of this function should be formatted raw markdown, representing
    the input in a cell-ready form. This does NOT, guarantee the content is safe;
    Rather the output is (and should continue to be considered), "AS IS", and not
    assumed safe for a particular use without further validation. Said another way,
    this function is concerned about markdown format, not value intent.

    >>> sanitize_markdown_table_cell("hello")
    '`hello`'
    >>> sanitize_markdown_table_cell(["a|b", "line\\nbreak"]) == '`a\\|b`, `line\\\\nbreak`'
    True
    >>> sanitize_markdown_table_cell("has `tick`")
    '`` has `tick` ``'
    >>> sanitize_markdown_table_cell(None)
    '`None`'
    >>> sanitize_markdown_table_cell([])
    ''
    >>> sanitize_markdown_table_cell("")
    ''
    """
    return ", ".join(
        _encode_markdown_code_span(text) for text in _values(value) if text
    )


def _encode_confluence_text(text: str) -> str:
    """Make text safe as XHTML text content and keep it on one line.

    HTML metacharacters are escaped. Newlines and tabs are represented
    visibly; ordinary Unicode characters are preserved.

    >>> _encode_confluence_text("café")
    'café'
    >>> _encode_confluence_text("<tag> & \\"quote\\"")
    '&lt;tag&gt; &amp; &quot;quote&quot;'
    >>> _encode_confluence_text("a\\nb\\rc\\td")
    'a\\\\nb\\\\rc\\\\td'
    """
    text = (
        text.replace("\r\n", r"\n")
        .replace("\r", r"\r")
        .replace("\n", r"\n")
        .replace("\t", r"\t")
    )
    return escape(text, quote=True)


def sanitize_confluence_table_cell(value: Input) -> str:
    """Return escaped XHTML storage-format content for a Confluence table cell.

    Each value is wrapped in a ``<code>`` element and values are separated by
    comma-space. In storage-format XHTML, pipes are text, not table delimiters;
    the caller places this result inside a ``<td>`` element.

    This is for Confluence storage-format XHTML, not legacy wiki markup.

    >>> sanitize_confluence_table_cell("a|b")
    '<code>a|b</code>'
    >>> sanitize_confluence_table_cell("<macro> & text")
    '<code>&lt;macro&gt; &amp; text</code>'
    >>> sanitize_confluence_table_cell(["one", "two"])
    '<code>one</code>, <code>two</code>'
    >>> sanitize_confluence_table_cell(None)
    '<code>None</code>'
    >>> sanitize_confluence_table_cell([])
    ''
    >>> sanitize_confluence_table_cell("")
    ''
    """
    return ", ".join(
        f"<code>{_encode_confluence_text(text)}</code>"
        for text in _values(value)
        if text
    )


def sanitize_for_format(
    value: Input,
    *,
    format_: FormatArg = FormatArg.PLAIN,
) -> str:
    """Dispatch sanitization according to the requested output format.

    `FormatArg.PLAIN` passes a string through unchanged. Other supported shapes are
    normalized and comma-space joined in plain mode.

    >>> sanitize_for_format("raw | text", format_=FormatArg.PLAIN)
    'raw | text'
    >>> sanitize_for_format(["one", None], format_=FormatArg.PLAIN)
    'one, None'
    >>> sanitize_for_format("x|y", format_=FormatArg.MARKDOWN) == '`x\\|y`'
    True
    >>> sanitize_for_format("x|y", format_=FormatArg.RST)
    '``x\\\\x7cy``'
    >>> sanitize_for_format("x|y", format_=FormatArg.CONFLUENCE)
    '<code>x|y</code>'
    >>> sanitize_for_format("x", format_=None)
    Traceback (most recent call last):
    ...
    ValueError: format must be MARKDOWN, RST, CONFLUENCE, or PLAIN
    """
    if format_ == FormatArg.MARKDOWN:
        return sanitize_markdown_table_cell(value)
    if format_ == FormatArg.RST:
        return sanitize_rest_table_cell(value)
    if format_ == FormatArg.CONFLUENCE:
        return sanitize_confluence_table_cell(value)
    if format_ == FormatArg.PLAIN:  # MAY CHANGE IN v6.1+ to also accept None
        if isinstance(value, str):
            return value
        return ", ".join(_values(value))
    raise ValueError("format must be MARKDOWN, RST, CONFLUENCE, or PLAIN")


__all__ = [
    """sanitize_confluence_table_cell""",
    """sanitize_for_format""",
    """sanitize_markdown_table_cell""",
    """sanitize_rest_table_cell""",
]
