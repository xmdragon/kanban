import json
import unittest
from unittest.mock import patch

from checks import check


class BalanceTests(unittest.TestCase):
    def test_currency_selection(self):
        cny = {"currency": "CNY", "total_balance": "18.23"}
        usd = {"currency": "USD", "total_balance": "4"}
        row = {"url": "https://api.deepseek.com/user/balance", "path": "balance_infos.CNY.total_balance"}
        with patch("checks.fetch") as fetch:
            for items in [[usd, cny], [cny, usd]]:
                fetch.return_value = json.dumps({"balance_infos": items})
                self.assertEqual(check(row)["remaining"], "18.23")
            for items in [[], [usd], [cny, cny]]:
                fetch.return_value = json.dumps({"balance_infos": items})
                self.assertEqual(check(row)["status"], "异常")
            fetch.return_value = '{"data":{"instant":0}}'
            self.assertEqual(check(dict(row, path="data.instant"))["remaining"], "0.0")
            self.assertEqual(check(dict(row, path="data.next_day"))["status"], "异常")
