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

    def test_timeout_fallback_only(self):
        from oss_monitor import bucket_stats, ReadError
        from alibabacloud_oss_v2.exceptions import ServiceError, OperationError

        cfg = dict(bucket="test-example", ak="dummy", sk="dummy", accelerate=True)
        with patch("alibabacloud_oss_v2.Client") as client:
            get = client.return_value.get_bucket_stat
            get.side_effect = [
                OperationError(name="GetBucketStat", error=TimeoutError()),
                "ok",
            ]
            self.assertEqual(bucket_stats(cfg), ("ok", "传输加速"))
            self.assertEqual(
                [x.args[0].use_accelerate_endpoint for x in client.call_args_list],
                [False, True],
            )
            get.reset_mock()
            get.side_effect = OperationError(
                name="GetBucketStat",
                error=ServiceError(
                    status_code=403,
                    request_id="",
                    ec="",
                    timestamp="",
                    request_target="",
                    code="AccessDenied",
                    message="private",
                ),
            )
            with self.assertRaisesRegex(ReadError, "权限不足") as err:
                bucket_stats(cfg)
            self.assertNotIn("private", str(err.exception))
            self.assertEqual(get.call_count, 1)
            get.reset_mock()
            get.side_effect = TimeoutError()
            with self.assertRaisesRegex(ReadError, "网络超时"):
                bucket_stats(dict(cfg, accelerate=False))
            self.assertEqual(get.call_count, 1)

    def test_mainland_billing_identifiers(self):
        from oss_monitor import package_kind, timestamp, CST
        from datetime import datetime

        item = SimpleNamespace(
            region="china-common", package_type=None, remark="下行流量包(中国内地)"
        )
        self.assertEqual(package_kind(item), "traffic")
        item.remark = "标准存储包（中国内地）"
        self.assertEqual(package_kind(item), "storage")
        item.remark = None
        item.package_type = "FPT_ossbag_periodMonthlyAcc_NetworkOut_china_common"
        self.assertEqual(package_kind(item), "traffic")
        item.package_type = "FPT_ossbag_absolute_Storage_china_common"
        self.assertEqual(package_kind(item), "storage")
        item.package_type = "FPT_ossbag_absolute_Storage_sh"
        item.region = "cn-shanghai"
        self.assertIsNone(package_kind(item))
        self.assertEqual(
            datetime.fromtimestamp(timestamp("2027-01-29T23:00:00Z"), CST).strftime(
                "%Y-%m-%d %H:%M"
            ),
            "2027-01-30 07:00",
        )
