from decimal import Decimal
from django.test import SimpleTestCase
from intake.moneyparse import parse_money


class MoneyTests(SimpleTestCase):
    def test_formats(self):
        for raw in ["2.000.000", "2,000,000", "2000000", "Rp 2.000.000", "Rp2.000.000,00",
                    "2,000,000.00", "Rp 2.000.000,-", "  2 000 000 ".replace(" ", "")]:
            self.assertEqual(parse_money(raw), Decimal(2000000), raw)

    def test_small_and_empty(self):
        self.assertEqual(parse_money("2.000"), Decimal(2000))
        self.assertEqual(parse_money("1500000.50"), Decimal(1500000))
        self.assertEqual(parse_money(""), Decimal(0))
        self.assertEqual(parse_money("-"), Decimal(0))
