# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et

# pip-licenses._static_types_bridge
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

"""SCA hinting.

Ironically imported, so is it really still static? :shrug: Either-way we are here now.

"""

from typing import (
    # See https://github.com/poetry-in-the-code/pip-licenses/issues/360
    Any,  # -- Re-export as part of our internal typing API
    # NullableStr = Union[str, None]
    Literal,  # noqa: F401 -- Re-export as part of our internal typing API
    # after python 3.11 see LiteralString too
    # strs = Union[str, list[str]]
    # _oneOrMoreStrs = Union[str, list[str]]
    # _zeroOrMoreStrs = Union[str, list[NullableStr], None]
    Optional,
    TypedDict,
    TypeVar,
    Union,
    cast,  # noqa: F401 -- Re-export as part of our internal typing API
)

# placeholder for something like
# Value: TypeAlias = Union[str, list[str], dict[str, Union[str, list[str], None]], None]
# E.g., Value: TypeAlias = Union[strs, dict[str, Union[strs, None]], None]
# E.g., Value: TypeAlias = Optional[Union[strs, dict[str, Optional[strs]]]]
# See https://github.com/poetry-in-the-code/pip-licenses/issues/360


T = TypeVar("T")
SetLike = Union[set[T], list[T], tuple[T, ...], frozenset[T]]
"""Collections that need to behave conceptually set-like but handle more than just set."""

NullableInt = Union[int, None]

# See https://github.com/poetry-in-the-code/pip-licenses/issues/360
# NullableStrList = Union[list[Union[str, None]], None]
# GHI-360 hint -- might be used by piplicenses.core for nullable lists of
# strings when not a Setlike.

# aka Optional[bool],
FalseDichotomy = Union[bool, None]

# aka Pythonic
ForceDynamic = Optional[Any]
"""Zero, one or a single collection of many input parameters with no type constraints."""


# See https://github.com/poetry-in-the-code/pip-licenses/issues/360
class ToggleFlagMap(TypedDict):
    """Internal Type hint."""

    enable: str
    disable: str
    initial: FalseDichotomy
    config_dest: str


__all__ = [
    """FalseDichotomy""",
    """ForceDynamic""",
    """NullableInt""",
    """SetLike""",
    """ToggleFlagMap""",
]
