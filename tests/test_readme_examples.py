# tests.test_readme_examples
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


"""Test harness for README.md documentation examples.

This module tests the reproducibility and correctness of all examples
in docs/examples/ by:

1. Discovering all example scripts
2. Executing each one with proper environment setup
3. Capturing output
4. Verifying output exists in README.md (basic validation)
5. Reporting results

"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import _readme_utils, unittest

# MARK: Test Classes
from ._test_documentation_status import (
    TestDocumentationStatus,  # noqa: F401 -- Import as part of test API
)
from ._test_example_execution import (
    TestExampleExecution,  # noqa: F401 -- Import as part of test API
)
from ._test_example_reproducibility import (
    TestExampleReproducibility,  # noqa: F401 -- Import as part of test API
)
from ._test_example_script_discovery import (
    TestExampleScriptDiscovery,  # noqa: F401 -- Import as part of test API
)
from ._test_readme_loading import (
    TestReadmeLoading,  # noqa: F401 -- Import as part of test API
)
from ._test_validation_integration import (
    TestValidationIntegration,  # noqa: F401 -- Import as part of test API
)


class TestReadmePaths(unittest.TestCase):
    """Resolve paths at call time, even in a renamed checkout."""

    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "checkout"
        source = self.root / "tests" / "_readme_utils.py"
        location = patch.object(_readme_utils, "__file__", str(source))
        location.start()
        self.addCleanup(location.stop)

    def test_project_must_be_a_directory(self) -> None:
        with self.assertRaises(FileNotFoundError):
            _readme_utils.default_project_dir()
        self.root.touch()
        with self.assertRaises(FileNotFoundError):
            _readme_utils.default_project_dir()

    def test_readme_must_be_a_file(self) -> None:
        self.root.mkdir()
        with self.assertRaises(FileNotFoundError):
            _readme_utils.load_readme()
        (self.root / "README.md").mkdir()
        with self.assertRaises(FileNotFoundError):
            _readme_utils.default_project_readme_path()

    def test_examples_must_be_a_directory(self) -> None:
        (self.root / "docs").mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            _readme_utils.default_examples_dir()
        (self.root / "docs" / "examples").touch()
        with self.assertRaises(FileNotFoundError):
            _readme_utils.default_examples_dir()

    def test_explicit_readme_needs_no_checkout(self) -> None:
        readme = self.root.parent / "custom.md"
        readme.write_text("Custom README", encoding="utf-8")
        self.assertEqual(_readme_utils.load_readme(readme), "Custom README")
        with self.assertRaises(FileNotFoundError):
            _readme_utils.load_readme(readme.parent)

    def test_renamed_checkout(self) -> None:
        readme_text = "Checkout README"
        (self.root / "docs" / "examples").mkdir(parents=True)
        (self.root / "README.md").write_text(readme_text, encoding="utf-8")
        self.assertEqual(_readme_utils.default_project_dir(), self.root)

        renamed_root = self.root.rename(self.root.parent / "renamed checkout")
        _readme_utils.__file__ = str(
            renamed_root / "tests" / "_readme_utils.py"
        )

        self.assertEqual(_readme_utils.default_project_dir(), renamed_root)
        self.assertEqual(
            _readme_utils.default_project_readme_path(),
            renamed_root / "README.md",
        )
        self.assertEqual(
            _readme_utils.default_examples_dir(),
            renamed_root / "docs" / "examples",
        )
        self.assertEqual(_readme_utils.load_readme(), readme_text)


if __name__ == "__main__":
    # Run tests with unittest
    unittest.main(verbosity=2)
