"""Tests for check_class_layout.py. Run: python -m unittest discover -s .harness/scripts/tests"""

from __future__ import annotations

import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_class_layout as ccl  # noqa: E402


class LayoutTests(unittest.TestCase):
    def errors(self, relative: str, code: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(textwrap.dedent(code).lstrip("\n"), encoding="utf-8")
            return ccl.check_paths([path], Path(tmp)).errors

    def codes(self, relative: str, code: str) -> set[str]:
        return {word for error in self.errors(relative, code) for word in error.split() if word.startswith("CLS")}

    def test_valid_class(self) -> None:
        code = """
            class OrdersService:
                default_currency = "EUR"

                def __init__(self, repo) -> None: ...
                def __eq__(self, other) -> bool: ...
                def __repr__(self) -> str: ...

                @property
                def currency(self) -> str: ...
                @property
                def _key(self) -> str: ...

                def cancel(self) -> None: ...
                def place(self) -> None: ...
                def _audit(self) -> None: ...
                def __validate(self) -> None: ...
        """
        self.assertEqual(self.errors("application/orders_service.py", code), [])

    def test_one_type_per_file(self) -> None:
        self.assertIn("CLS001", self.codes("domain/errors/a_error.py", "class AError(Exception): ...\nclass BError(Exception): ...\n"))
        self.assertIn("CLS001", self.codes("domain/__init__.py", "class Thing: ...\n"))

    def test_group_and_member_order(self) -> None:
        self.assertIn("CLS002", self.codes("thing_service.py", "class ThingService:\n    def run(self) -> None: ...\n    def __init__(self) -> None: ...\n"))
        self.assertIn("CLS003", self.codes("thing_service.py", "class ThingService:\n    def b(self) -> None: ...\n    def a(self) -> None: ...\n"))
        self.assertIn("CLS003", self.codes("thing_service.py", "class ThingService:\n    def _a(self) -> None: ...\n    def b(self) -> None: ...\n"))

    def test_init_first(self) -> None:
        self.assertIn("CLS004", self.codes("thing_service.py", "class ThingService:\n    def __eq__(self, o) -> bool: ...\n    def __init__(self) -> None: ...\n"))

    def test_suffix_and_filename(self) -> None:
        self.assertIn("CLS005", self.codes("domain/entities/order.py", "class Order: ...\n"))
        self.assertEqual(self.errors("domain/entities/order_entity.py", "class OrderEntity: ...\n"), [])
        self.assertIn("CLS006", self.codes("domain/entities/wrong_name.py", "class OrderEntity: ...\n"))

    def test_nolayout_exception(self) -> None:
        code = "class Order:  # nolayout: CLS005 - name imposed by a standard\n    ...\n"
        self.assertNotIn("CLS005", self.codes("domain/entities/order.py", code))

    def test_setter_and_overload_accompany_their_implementation(self) -> None:
        code = """
            class ThingService:
                @property
                def value(self) -> int: ...
                @value.setter
                def value(self, new: int) -> None: ...

                def alpha(self) -> None: ...
        """
        self.assertEqual(self.errors("thing_service.py", code), [])


if __name__ == "__main__":
    unittest.main()
