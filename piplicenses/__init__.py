#!/usr/bin/env python
# vim:fenc=utf-8 ff=unix ft=python ts=4 sw=4 sts=4 si et
"""
pip-licenses

MIT License

Copyright (c) 2018-2025 raimon
Copyright (c) 2025-2027 Mr. Walls

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import re
from collections.abc import (
    Generator,
    Iterable,
    Sequence,  # noqa: F401 -- Re-export as part of internal typing API
)
from io import open as _real_io_open
from pathlib import Path  # noqa: F401  -- used by load_config_from_file

from prettytable import (
    PrettyTable,  # noqa: F401 -- Re-export as part of internal typing API
)

# see GHI-360
# PEP 649 does not support annotations that are conditionally defined in the body of a module
from ._static_types_bridge import (
    # TYPE_CHECKING,  # -- DEPRECIATED in v6.0+ -- see PEP 749
    SetLike,  # noqa: F401 -- Re-export as part of our internal typing API
    Union,
    cast,  # noqa: F401 -- Re-export as part of internal typing API?
)

# From our own stuff (pip-licenses)
# start with "bridges" (e.g., shims)
from .tomli_bridge import tomllib  # noqa: F401  -- used by load_config_from_file

# Must declare this ASAP as most other component will re-import it
__pkgname__ = "pip-licenses"  # expose package name with a dash (but canonicalized will ignore dash)
__version__ = "6.0.3"  # (PEP-440 version)
# Rationale: Try to declare these early too,
#   as most other component will also re-import this from the package scope
#   this keeps the .constants package internal and somewhat hidden for now
from .constants import (
    DEFAULT_OUTPUT_FIELDS,  # noqa: F401 -- (used by piplicenses.output)
    DOCUMENT_LICENSE_EXPRESSION_REF_PATTERN,  # noqa: F401 -- (used by piplicenses._license_expressions)
    DYNAMIC_FIELD_NAMES,  # noqa: F401 -- (used by piplicenses.output.tables)
    FALLBACK_URL_KEY,  # noqa: F401 -- (used by piplicenses.core)
    FIELD_NAMES,  # noqa: F401 -- Re-export as part of API
    FIELDS_TO_METADATA_KEYS,  # noqa: F401 -- (used by piplicenses.output)
    FILE_MISSING,  # noqa: F401 -- Re-export as part of API
    INDIRECT_LICENSE_EXPRESSION_REF_PATTERN,  # noqa: F401 -- (used by piplicenses._license_expressions)
    KNOWN_URL_SUB_KEYS,  # noqa: F401 -- (used by piplicenses.core)
    LEGACY_AUTHORS_BY_FILE_PATTERN,  # noqa: F401 -- (used by piplicenses.core)
    LEGACY_LICENSE_BY_FILE_PATTERN,  # noqa: F401 -- (used by piplicenses.core)
    LEGACY_NOTICE_BY_FILE_PATTERN,  # noqa: F401 -- (used by piplicenses.core)
    LEGACY_TOKEN,  # noqa: F401 -- (used by piplicenses.core, piplicenses.cli.config, & piplicenses.output)
    LICENSE_BY_OTHER_FILE_PATTERN,  # noqa: F401 -- (used by piplicenses.core)
    LICENSE_EXPRESSION_IDENTIFIER_PATTERN,  # noqa: F401 -- (used by piplicenses._license_expressions)
    LICENSE_EXPRESSION_TOKEN_PATTERN,  # noqa: F401 -- (used by piplicenses._license_expressions)
    LICENSE_UNKNOWN,  # noqa: F401 -- Re-export as part of API
    PATTERN_DELIMITER,
    PEP508_NAME_PATTERN,  # Re-export as part of API
    PEP735_URL_KEY,  # noqa: F401 -- Re-export as part of API
    # placeholder for future PEP constants
    SUMMARY_FIELD_NAMES,  # noqa: F401 -- (used by piplicenses.output.tables)
    SUMMARY_OUTPUT_FIELDS,  # noqa: F401 -- (used by piplicenses.output)
    VERSION_PATTERN,
    __summary__,  # noqa: F401 -- Re-export as part of API
)

# Now import lightweight modules that don't need other stuff
# DEPRECATED from public API as of v6.0.0
# from .sorting import (
#    case_insensitive_partial_match_set_diff,
#    case_insensitive_partial_match_set_intersect,
#    case_insensitive_set_diff,
#    case_insensitive_set_intersect,
# )
# DEPRECATED from public API as of v6.0.3
# from .sorting import (
#     SetLike,
# )


def _approximate_normal_pkg_name(non_pep_name: str) -> str:
    """Lossy approximation of non-PEP-508 pkg names.

    PEP-503 normalized.  May be removed after v6.1+
    """
    if not non_pep_name:  # pragma: no cover
        raise ValueError("This is a CWE-248.")  # invalid name reached us
    import unicodedata

    normalized = unicodedata.normalize("NFKD", non_pep_name)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    aprox_name = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-")
    return PATTERN_DELIMITER.sub("-", aprox_name).lower().strip()


def normalize_pkg_name(pkg_name: str) -> str:
    """Return normalized name according to PEP specification

    See here: https://peps.python.org/pep-0508/#names
    See here: https://peps.python.org/pep-0503/#normalized-names

    Args:
        pkg_name: Package name it is extracted from the package metadata
                  or specified in the CLI

    Returns:
        normalized package name

    Raises:
        ValueError: when name cannot be normalized in a useful way.
        TypeError: when given abnormal junk input.

    """
    _match = PEP508_NAME_PATTERN.match(pkg_name) if pkg_name else None
    if not _match:
        _fallback_stub = _approximate_normal_pkg_name(pkg_name or "")
        if not _fallback_stub:
            _last_resort_stem: str = f"{pkg_name!r}"  # can raise type errors
            # should avoid both collisions and valid matches
            return f"_NON_PEP_508_NAME_{hash(_last_resort_stem)}"
        _match = PEP508_NAME_PATTERN.match(_fallback_stub) or None
        # and re-check boundary state:
        if not _match:  # pragma: no cover
            # See [CWE-248](https://cwe.mitre.org/data/definitions/248.html)
            # raise the alarm the caller may have a BUG (this is a boundary)
            raise ValueError(
                "[CWE-248] {pkg_name!r} could not be "
                "normalized as PEP-508 compliant.",
            )  # invalid name reached us
    # matches should be reasonably ASCII alphanumeric here...
    # caveat: non-falsey match, with fasley `name` group is same as empty match
    norm_pkg_name: str = _match.group("name") or ""
    return PATTERN_DELIMITER.sub("-", norm_pkg_name).lower().strip()


def normalize_version(version_string: Union[str, None]) -> str:
    """
    Normalize a version string to a PEP 440 compliant format.

    Args:
        version_string (str): The version string to normalize.

    Returns:
        str: A normalized version string in PEP 440 format or empty if invalid.
    """
    _regex = re.compile(
        rf"^\s*{VERSION_PATTERN}\s*$",
        re.VERBOSE | re.IGNORECASE,
    )
    match = _regex.match(version_string) if version_string else None
    if not match:
        return ""
    epoch = match.group("epoch") or "0"
    release = match.group("release") or "0.0"
    pre = (
        f"{match.group('pre_l')}{int(match.group('pre_n') or 0)}"
        if match.group("pre")
        else None
    )
    post = (
        f"{match.group('post_l') or 'post'}"
        f"{int(match.group('post_n1') or match.group('post_n2') or 0)}"
        if match.group("post")
        else None
    )
    dev = (
        f"{match.group('dev_l')}{int(match.group('dev_n') or 0)}"
        if match.group("dev")
        else None
    )
    # Building the normalized version string
    normalized_version = f"{epoch}!{release}" if epoch != "0" else release
    if pre:
        normalized_version += f"{pre}"
    if post:
        normalized_version += f"{post}"
    if dev:
        normalized_version += f"{dev}"
    if match.group("local"):
        normalized_version += f"+{match.group('local')}"
    return normalized_version


def normalize_pkg_name_and_version(
    pkg_name_version: str,
    *,
    relaxed: bool = bool(
        "6.0." in __version__,
    ),  # WILL become strict default in 6.1+
) -> str:
    """Return normalized name according to PEP specification

    Prior to version v6.0.3 this only normalized according to PEP-503.
    This now also normalizes according to PEP-508.

    Args:
        pkg_name_version: Package name optionally include version
        relaxed: (optional, keyword-only) Relaxes the PEP-508 to ignore surrounding spaces.

    Returns:
        normalized package name and version
    """
    pkg_name, sep, version = pkg_name_version.partition(":")
    return (
        normalize_pkg_name(pkg_name.strip(" ") if relaxed else pkg_name)
        + sep
        + normalize_version(version)
    )


def deduplicate_and_normalize(
    packages: Iterable[str],
) -> Generator[str, None, None]:
    """Normalize and deduplicate a list of package names.

    This generator function takes an iterable of package names,
    normalizes each package name, and yields only unique normalized
    names, preserving the order of their first occurrence.

    Args:
        packages (Iterable[str]): An iterable containing package names
                                  that need to be normalized. The input
                                  can be a list, tuple, or any other
                                  iterable of strings.

    Yields:
        str: A unique normalized package name each time this
             function is called. The normalization is performed
             by the `normalize_pkg_name` function.

    """
    seen: set[str] = set()
    for pkg in packages:
        norm_pkg: str = normalize_pkg_name(pkg)
        if norm_pkg not in seen:
            seen.add(norm_pkg)
            yield norm_pkg


# Next is the core functionality, needed by rest of package
from .cli import (
    Configuration,  # noqa: F401 -- Re-export as part of API
    # if not for regressions in testing,
    # perhaps, this should go in sorting (only used by piplicenses.output.create_output_string())
    get_sortby,  # noqa: F401  # DEPRECIATED in v6.0+
    load_config_from_file,  # noqa: F401 -- Re-export as part of API
)
from .core import (
    SYSTEM_PACKAGES,  # noqa: F401 -- Re-export as part of API? (for v6.0.x; deprecate in 6.1.x)
    find_license_from_classifier,  # noqa: F401 -- Re-export as part of API
    get_packages,  # noqa: F401 -- Re-export as part of API
    select_license_by_source,  # noqa: F401 -- Re-export as part of API
)

open = _real_io_open  # set to _real_io_open (before monkey patching)


# Output/Tables API should be close to the end, logically
from .output import (
    CSVPrettyTable,  # noqa: F401 -- Re-export as part of API
    JsonLicenseFinderTable,  # noqa: F401 -- Re-export as part of API
    JsonPrettyTable,  # noqa: F401 -- Re-export as part of API
    PlainVerticalTable,  # noqa: F401 -- Re-export as part of API
    create_licenses_table,  # noqa: F401 -- Re-export as part of API
    create_output_string,  # noqa: F401 -- Re-export as part of API
    create_summary_table,  # noqa: F401 -- Re-export as part of API
    create_warn_string,  # noqa: F401 -- Re-export as part of API
    # if not for regressions in testing,
    # perhaps, this should be hidden (not really intended for API)
    factory_styled_table_with_args,  # noqa: F401 -- Re-export as part of API
    get_output_fields,  # noqa: F401 -- Re-export as part of API
    output_colored,  # noqa: F401 -- Re-export as part of API
    save_if_needs,  # noqa: F401 -- only exposed for monkey patching in tests
)

if "6.0." in __version__:
    # DEPRECIATED in v6.0+ (but part of legacy API)
    # the following are ONLY imported (and/or re-exported) as part
    # of the pip licenses module to ensure no regressions when
    # migrating to version 6.0 (and SUBJECT TO REMOVAL in v6.1+)
    from .cli import (
        CompatibleArgumentParser,  # noqa: F401 -- DEPRECIATED in v6.0+
        FromArg,  # noqa: F401 -- DEPRECIATED in v6.0+
        create_parser,  # noqa: F401 -- DEPRECIATED in v6.0+
        enum_key_to_value,  # noqa: F401 -- DEPRECIATED in v6.0+
        value_to_enum_key,  # noqa: F401 -- DEPRECIATED in v6.0+
    )
    from .core import (
        extract_homepage,  # noqa: F401 -- DEPRECIATED in v6.0+
        extract_urls,  # noqa: F401 -- DEPRECIATED in v6.0+
        importlib_metadata,  # noqa: F401 -- DEPRECIATED in v6.0+
    )
