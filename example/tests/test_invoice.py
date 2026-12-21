import unittest
from main import gross


class TaxTest(unittest.TestCase):
    def test_gross(self):
        self.assertEqual(gross(10000), 11800)

    def test_zero(self):
        self.assertEqual(gross(0), 0)
