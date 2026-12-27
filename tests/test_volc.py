import unittest
from unittest.mock import patch
from fastapi import HTTPException
import main
import volc_balance as volc


class VolcTests(unittest.TestCase):
    @patch("volc_balance.billing.BILLINGApi.query_balance_acct")
    def test_balance(self, query):
        secret = dict(ak="test", sk="example")
        for amount in ["0", "-3.90", "19.01"]:
            query.return_value = volc.billing.QueryBalanceAcctResponse(
                available_balance=amount, cash_balance="100", currency="CNY"
            )
            self.assertEqual(volc.fetch_balance(secret), amount)
        query.return_value = volc.billing.QueryBalanceAcctResponse(
            available_balance="1"
        )
        self.assertEqual(volc.fetch_balance(secret), "1")
        for amount, currency in [("NaN", "CNY"), ("1", "USD"), (None, "CNY")]:
            query.return_value = volc.billing.QueryBalanceAcctResponse(
                available_balance=amount, currency=currency
            )
            self.assertEqual(volc.check_balance(secret), {"status": "异常"})

    def test_monitor(self):
        store = {}
        with patch.object(main, "read", store.get), patch.object(
            main, "save", store.__setitem__
        ), patch.object(main, "check_balance") as check, patch.object(
            main, "send"
        ), patch.object(main, "poll_oss"):
            check.return_value = dict(status="正常", remaining="19.01")
            main.configure_volc(dict(ak="key", sk="private"))
            row = store["rows"][0]
            self.assertNotIn("secret", main.public(row))
            self.assertIn("额度不足", list(main.warnings(row, {})))
            main.tick()
            self.assertEqual(check.call_count, 1)
            check.return_value = dict(status="异常")
            with self.assertRaises(HTTPException):
                main.configure_volc(dict(ak="new", sk="invalid"))
            main.tick(True)
            self.assertEqual(row["remaining"], "19.01")
            self.assertEqual(row["secret"]["ak"], "key")
            self.assertIn("检测或同步异常", row["active"])
