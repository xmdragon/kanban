"""Single-account mainland China OSS package and Shanghai bucket metrics."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

CST = timezone(timedelta(hours=8))


def timestamp(iso):
    value = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if not value.tzinfo:
        raise ValueError("missing timezone")
    return int(value.timestamp())


def gb(amount, unit):
    n = Decimal(str(amount))
    if not n.is_finite() or n < 0:
        raise ValueError("invalid amount")
    if not n:
        return 0.0
    power = {"byte": -3, "b": -3, "kb": -2, "mb": -1, "gb": 0, "tb": 1, "pb": 2}[
        unit.strip().lower()
    ]
    return float(n * Decimal(1024) ** power)


def packages(client):
    from alibabacloud_bssopenapi20171214.models import (
        QueryResourcePackageInstancesRequest,
    )

    seen = set()
    result = []
    for page in range(1, 101):
        body = client.query_resource_package_instances(
            QueryResourcePackageInstancesRequest(
                page_num=page, page_size=100, include_partner=False
            )
        ).body
        if not body.success or body.data is None:
            raise ValueError("BSS")
        data = body.data
        items = data.instances.instance or [] if data.instances else []
        for item in items:
            if not item.instance_id:
                raise ValueError("missing identifier")
            if item.instance_id in seen:
                continue
            seen.add(item.instance_id)
            if item.status != "Available" or not item.instance_id.upper().startswith(
                "OSSBAG-"
            ):
                continue
            name = (
                (item.remark or "")
                .replace(" ", "")
                .replace("（", "(")
                .replace("）", ")")
            )
            if "中国大陆" not in name:
                continue
            if name.startswith("下行流量包"):
                kind = "traffic"
            elif name.startswith("标准存储包"):
                kind = "storage"
            else:
                continue
            result.append(
                dict(
                    id=item.instance_id,
                    kind=kind,
                    start=timestamp(item.effective_time),
                    end=timestamp(item.expiry_time),
                    total=gb(item.total_amount, item.total_amount_unit),
                    left=(
                        gb(item.remaining_amount, item.remaining_amount_unit)
                        if kind == "traffic"
                        else None
                    ),
                )
            )
        count = data.total_count if data.total_count is not None else body.total
        if count is not None and len(seen) >= int(count):
            break
        if count is None and len(items) < 100:
            break
        if not items:
            raise ValueError("incomplete page")
    else:
        raise ValueError("pagination limit")
    return result


def fetch(cfg):
    import alibabacloud_oss_v2 as oss
    from alibabacloud_bssopenapi20171214.client import Client
    from alibabacloud_tea_openapi.utils_models import Config

    options = oss.config.load_default()
    options.credentials_provider = oss.credentials.StaticCredentialsProvider(
        cfg["ak"], cfg["sk"]
    )
    options.region = "cn-shanghai"
    options.connect_timeout = 5
    options.readwrite_timeout = 10
    options.retry_max_attempts = 2
    try:
        stat = oss.Client(options).get_bucket_stat(
            oss.models.GetBucketStatRequest(bucket=cfg["bucket"])
        )
        standard = gb(stat.standard_storage, "byte")
        used = gb(stat.storage, "byte")
    except Exception:
        raise ValueError(
            "无法读取 Bucket 统计，请检查上海地域、凭据和 oss:GetBucketStat 授权"
        ) from None
    try:
        client = Client(
            Config(
                access_key_id=cfg["ak"],
                access_key_secret=cfg["sk"],
                endpoint="business.aliyuncs.com",
                region_id="cn-hangzhou",
                connect_timeout=5000,
                read_timeout=10000,
            )
        )
        packs = packages(client)
    except Exception:
        raise ValueError(
            "资源包查询失败，请核对 bss:DescribeInstances 权限和计量单位"
        ) from None
    return dict(
        packs=packs,
        used=used,
        standard=standard,
        objects=stat.object_count,
        statTime=stat.last_modified_time,
    )


def summary(cfg, now):
    if not cfg:
        return None
    view = {
        k: cfg.get(k)
        for k in (
            "bucket",
            "account",
            "checked",
            "error",
            "standard",
            "used",
            "objects",
            "statTime",
            "trafficLimit",
            "storageLimit",
            "source",
        )
    }
    view["linked"] = bool(cfg.get("ak"))
    view["packs"] = []
    for pack in sorted(cfg["packs"], key=lambda x: x["end"]):
        active = pack["start"] <= now < pack["end"]
        view["packs"].append(
            dict(
                pack,
                active=active,
                expiry=datetime.fromtimestamp(pack["end"], CST).strftime(
                    "%Y-%m-%d %H:%M"
                ),
            )
        )
    for kind in ["traffic", "storage"]:
        group = [p for p in view["packs"] if p["active"] and p["kind"] == kind]
        total = round(sum(p["total"] for p in group), 6)
        left = (
            sum(p["left"] for p in group)
            if kind == "traffic"
            else max(0, total - cfg["standard"])
        )
        view[kind] = dict(total=total, left=round(left, 6), count=len(group))
    return view
