import unittest
from unittest.mock import patch
from types import SimpleNamespace

from fastapi import HTTPException
import main


class KickTests(unittest.TestCase):
    def test_scoped_updates(self):
        rows = [dict(kind="云服务", kick="instant"), dict(kind="云服务", kick="next_day", remaining="10"), dict(kind="云服务")]
        req = SimpleNamespace(headers={})
        with patch.object(main, "read", side_effect=lambda k,*a: main.digest("test") if k=="kick_digest" else rows), patch.object(main, "save"):
            with self.assertRaises(HTTPException):
                main.kick_report(req, {"instant": 0})
            req.headers["authorization"] = "Bearer test"
            for invalid in [{"instant": True}, {"instant": -1}, {"name": 1}]:
                with self.assertRaises(HTTPException):
                    main.kick_report(req, invalid)
            main.kick_report(req, {"instant": 0})
            self.assertEqual(rows[0]["remaining"], "0")
            self.assertEqual(rows[1]["remaining"], "10")
            self.assertEqual(rows[1]["status"], "异常")
            self.assertNotIn("remaining", rows[2])
            rows[0]["checked"] = 1
            self.assertIn("踢跟卖点数上报超时", list(main.warnings(rows[0], {})))
