# tests.test_compliance_details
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


"""Test harness for compliance with some key specs.

This module tests the internal components related to compliance.

1. Test compliance with PEP-508.

"""

from . import unittest

# MARK: Test Classes
from ._test_core_pep_508_basics import (
    ApproximatePkgNameTests,
    NormalizePkgNameTests,
)
from ._test_core_pep_508_chaos import (
    DistributionPEP508ChaosTests,
)
from ._test_import_used_in_test import check_imported_cases

# TODO: move version normalization tests into a module and import here


class TestComplianceImports(unittest.TestCase):
    test_imported_cases = check_imported_cases(
        ApproximatePkgNameTests,
        NormalizePkgNameTests,
        DistributionPEP508ChaosTests,
    )


if __name__ == "__main__":
    # Run tests with unittest
    unittest.main(verbosity=2)
