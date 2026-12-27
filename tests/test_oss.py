import unittest
from unittest.mock import Mock, patch
from alibabacloud_bssopenapi20171214 import models
from oss_monitor import summary, packages, gb, fetch
from types import SimpleNamespace


class TestOss(unittest.TestCase):
    def test_active(self):
        def p(start, end, kind="traffic", left=0):
            return dict(
                id=str(start), kind=kind, start=start, end=end, left=left, total=100
            )

        cfg = dict(
            packs=[
                p(0, 10, left=32),
                p(1, 13, left=3.1),
                p(2, 17, left=10.2),
                p(3, 18, "storage"),
                p(4, 19),
                p(11, 20, left=2),
            ],
            ak="dummy",
            sk="secret",
            standard=67.4,
        )
        out = summary(cfg, 10)
        self.assertEqual(out["traffic"], dict(total=300, count=3, left=13.3))
        self.assertEqual(out["storage"]["left"], 32.6)
        self.assertNotIn("ak", out)
        self.assertNotIn("sk", out)
        self.assertEqual(gb(0, "Byte"), 0)
        self.assertEqual(gb(2048, "MB"), 2)
        self.assertEqual(summary(cfg, 21)["traffic"]["count"], 0)

    def test_api(self):
        def response(n, remark):
            row = dict(
                InstanceId="OSSBAG-cn-" + str(n),
                Status="Available",
                Remark=remark,
                TotalAmount="100",
                TotalAmountUnit="GB",
                RemainingAmount="1024",
                RemainingAmountUnit="MB",
                EffectiveTime="2026-01-01T00:00:00Z",
                ExpiryTime="2027-01-01T00:00:00Z",
            )
            body = models.QueryResourcePackageInstancesResponseBody().from_map(
                dict(
                    Success=True,
                    Data=dict(TotalCount="3", Instances=dict(Instance=[row])),
                )
            )
            return SimpleNamespace(body=body)

        pages = [
            response(1, "下行流量包（中国大陆）"),
            response(2, "标准存储包(中国大陆)"),
            response(3, "下行流量包(中国香港)"),
        ]
        with patch(
            "alibabacloud_oss_v2.Client.get_bucket_stat",
            return_value=SimpleNamespace(
                storage=2**30,
                standard_storage=2**30,
                object_count=5,
                last_modified_time=1,
            ),
        ), patch(
            "alibabacloud_bssopenapi20171214.client.Client.query_resource_package_instances",
            side_effect=pages,
        ):
            state = fetch(dict(bucket="test-example", ak="dummy", sk="dummy"))
            self.assertEqual(state["used"], 1)
            self.assertEqual(len(state["packs"]), 2)
            self.assertEqual(state["packs"][0]["left"], 1)
            self.assertIsNone(state["packs"][1]["left"])
