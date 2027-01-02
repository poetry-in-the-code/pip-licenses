"""Exercise --warn-on against a local distribution set."""

from io import StringIO
from unittest.mock import patch

from piplicenses import create_licenses_table, create_parser
from piplicenses.cli.config import Configuration

from ._distribution_fixture import (
    DistributionFixtureTestCase,
    PackageSpec,
    create_distribution_fixture,
)


class WarnOnTests(DistributionFixtureTestCase):
    package_spec = PackageSpec(
        name="alpha", version="1.0", license="MIT License"
    )

    def assert_warnings(self, args: Configuration, *packages: str) -> None:
        with (
            patch(
                "piplicenses.core._check_python_arg_for_search_path",
                return_value=[str(self.site_packages)],
            ),
            patch("sys.stdout", new_callable=StringIO) as stdout,
            patch("sys.stderr", new_callable=StringIO) as stderr,
            patch("sys.exit") as exit_mock,
        ):
            create_licenses_table(args)

        exit_mock.assert_not_called()
        self.assertEqual(stdout.getvalue(), "")
        self.assertCountEqual(
            stderr.getvalue().splitlines(keepends=True),
            [
                f"warn-on license MIT License was found for package {package}\n"
                for package in packages
            ],
        )

    def test_warn_on(self) -> None:
        for argv in (
            ["--warn-on=MIT license"],
            ["--warn-on", "MIT license"],
            ["--warn-on=BSD; MIT License"],
            ["--warn-on", "BSD;MIT License"],
        ):
            with self.subTest(argv=argv):
                self.assert_warnings(
                    create_parser().parse_args(argv), "alpha:1.0"
                )

    def test_warn_on_does_not_stop_at_the_first_occurrence(self) -> None:
        create_distribution_fixture(
            self.site_packages,
            PackageSpec(name="beta", version="2.0", license="MIT License"),
        )
        create_distribution_fixture(
            self.site_packages, PackageSpec(name="other", license="ISC")
        )
        args = create_parser().parse_args(["--warn-on=MIT License"])
        self.assert_warnings(args, "alpha:1.0", "beta:2.0")

    def test_warn_on_partial_match(self) -> None:
        parser = create_parser()
        self.assert_warnings(parser.parse_args(["--warn-on=MIT"]))
        self.assert_warnings(
            parser.parse_args(["--partial-match", "--warn-on=MIT"]),
            "alpha:1.0",
        )

    def test_warn_on_with_empty_tokens(self) -> None:
        args = create_parser().parse_args(["--warn-on=;;  MIT license ;"])
        self.assertEqual(args.warn_on, {"MIT license"})
        self.assert_warnings(args, "alpha:1.0")

    def test_warn_on_non_string_item(self) -> None:
        class FakeItem:
            def __str__(self) -> str:
                return "MIT License"

        # Only the non-string entry can trigger a warning.
        args = create_parser().parse_args(["--warn-on=BSD"])
        args.warn_on.add(FakeItem())  # type: ignore[arg-type]
        self.assert_warnings(args, "alpha:1.0")
