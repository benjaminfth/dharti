from decimal import Decimal

from django.test import SimpleTestCase

from ledger.pricing import work_quote
from shared.errors import Problem


class TariffTests(SimpleTestCase):
    def quote(self, service, rate, *, final="104", idle="1", acres="3"):
        return work_quote(service=service, rate=Decimal(rate), initial=Decimal("100"),
                          final=Decimal(final), idle=Decimal(idle), acres=Decimal(acres))

    def test_tariffs(self):
        examples = [
            ("rotavator", "1000.00", "hour", "3000.00"),
            ("drill", "900.00", "acre", "2700.00"),
            ("drill", "850.00", "acre", "2550.00"),
            ("combine", "2000.00", "acre", "6000.00"),
            ("reaper", "750.00", "acre", "2250.00"),
        ]
        for service, rate, unit, amount in examples:
            with self.subTest(service=service, rate=rate):
                self.assertEqual(self.quote(service, rate),
                                 {"quantity": "3.000000", "unit": unit,
                                  "rate": rate, "amount": amount})

    def test_rounding_and_bounds(self):
        result = self.quote("rotavator", "1000.00", final="101.234565", idle="0")
        self.assertEqual((result["quantity"], result["amount"]), ("1.234565", "1234.57"))
        for final, idle, rate in (("101", "1", "1000.00"), ("104", "1", "0.00"),
                                  ("104", "1", "99999999999999.99")):
            with self.subTest(final=final, idle=idle, rate=rate), self.assertRaises(Problem) as error:
                self.quote("rotavator", rate, final=final, idle=idle)
            self.assertEqual(error.exception.status, 422)
