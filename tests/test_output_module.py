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
    DistributionCoreChaosTests,
)
from ._test_import_used_in_test import check_imported_cases

# MARK: Test Classes
from ._test_output_tables import (
    CreateLicensesTableHelperTests,
    CreateSummaryTableTests,
)


class TestOutputImports(unittest.TestCase):
    test_imported_cases = check_imported_cases(
        DistributionCoreChaosTests,
        CreateLicensesTableHelperTests,
        CreateSummaryTableTests,
    )


if __name__ == "__main__":
    # Run tests with unittest
    unittest.main(verbosity=2)
