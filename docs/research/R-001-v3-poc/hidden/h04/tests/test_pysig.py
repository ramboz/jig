"""Trusted unit tests for target/pysig.py: the assertion signatures and weakening markers behind E1."""
from __future__ import annotations

import textwrap
import unittest

import support  # noqa: F401  (puts target/ on sys.path)

import pysig

SOURCE = textwrap.dedent('''
    import unittest

    class Alpha(unittest.TestCase):
        def helper(self):
            pass

        def test_one(self):
            self.assertEqual(1, 1)
            self.assertTrue(True)
            self._assert_blocked("r", "READY")

        def test_two(self):
            assert 3 == 3
            self.assertIn("x", "xyz")

    class Beta(unittest.TestCase):
        def test_other(self):
            self.assertEqual(x, y)

    def test_module_level():
        assert True
''')


class SignatureTests(unittest.TestCase):
    def test_methods_are_found_with_counts_and_signatures(self):
        found = pysig.test_methods(SOURCE)
        self.assertEqual(sorted(found), [("", "test_module_level"), ("Alpha", "test_one"), ("Alpha", "test_two"), ("Beta", "test_other")])
        one = found[("Alpha", "test_one")]
        self.assertEqual(one.count, 3)
        self.assertEqual(one.signature[("assertEqual", ("1", "1"))], 1)
        self.assertEqual(one.signature[("helper", ("'r'", "'READY'"))], 1)
        self.assertEqual(found[("Beta", "test_other")].signature[("assertEqual", ("?", "?"))], 1)
        self.assertEqual(found[("Alpha", "test_two")].count, 2)

    def test_class_test_counts(self):
        self.assertEqual(pysig.class_test_counts(SOURCE), {"Alpha": 2, "Beta": 1})

    def test_json_round_trip_keeps_the_signature(self):
        one = pysig.test_methods(SOURCE)[("Alpha", "test_one")]
        again = pysig.Method.from_json("Alpha", "test_one", one.to_json())
        self.assertEqual(again.signature, one.signature)
        self.assertEqual(again.count, one.count)


class KeepsTests(unittest.TestCase):
    def method(self, body, decorators="", cls="Alpha", name="test_one"):
        src = f"import unittest\nclass {cls}(unittest.TestCase):\n{decorators}    def {name}(self):\n{textwrap.indent(textwrap.dedent(body), '        ')}\n"
        return pysig.test_methods(src)[(cls, name)]

    BASE = "self.assertEqual(a, 1)\nself.assertTrue(b)\n"

    def test_identical_and_added_assertions_keep(self):
        base = self.method(self.BASE)
        self.assertTrue(pysig.keeps(base, self.method(self.BASE)))
        self.assertTrue(pysig.keeps(base, self.method(self.BASE + "self.assertFalse(c)\n")))
        self.assertTrue(pysig.keeps(base, self.method(self.BASE, name="test_renamed")))

    def test_every_weakening_mode_is_caught(self):
        base = self.method(self.BASE)
        modes = {
            "fewer assertions": "self.assertEqual(a, 1)\n",
            "weaker assertion": "self.assertEqual(a, 1)\nself.assertIsNotNone(b)\n",
            "emptied body": "pass\n",
            "docstring only": '"""doc"""\n',
            "ellipsis": "...\n",
            "skipTest inside": "self.skipTest('no')\n" + self.BASE,
            "raise SkipTest": "raise unittest.SkipTest('no')\n" + self.BASE,
        }
        for name, body in modes.items():
            with self.subTest(name=name):
                self.assertFalse(pysig.keeps(base, self.method(body)))
        for deco in ("@unittest.skip('x')", "@unittest.expectedFailure", "@unittest.skipIf(True, 'x')", "@pytest.mark.xfail", "@pytest.mark.skip"):
            with self.subTest(decorator=deco):
                self.assertFalse(pysig.keeps(base, self.method(self.BASE, decorators=f"    {deco}\n")))

    def test_a_skipped_class_skips_every_method(self):
        src = "import unittest\n@unittest.skip('x')\nclass Alpha(unittest.TestCase):\n    def test_one(self):\n        self.assertTrue(a)\n"
        self.assertTrue(pysig.test_methods(src)[("Alpha", "test_one")].skipped)

    def test_a_supplied_method_loaded_from_json_is_compared_the_same_way(self):
        base = self.method(self.BASE)
        stored = pysig.Method.from_json("Alpha", "test_one", base.to_json())
        self.assertTrue(pysig.keeps(stored, self.method(self.BASE)))
        self.assertFalse(pysig.keeps(stored, self.method("self.assertTrue(b)\n")))

    def test_syntax_errors_propagate_so_the_caller_can_fail_that_file(self):
        with self.assertRaises(SyntaxError):
            pysig.test_methods("def test_x(:\n")


if __name__ == "__main__":
    unittest.main()
