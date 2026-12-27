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


# Billing API codes do not depend on the localized names shown by the OSS console.
PACKAGE_KINDS = {
    "fpt_ossbag_periodmonthlyacc_networkout_china_common": "traffic",
    "fpt_ossbag_absolute_storage_china_common": "storage",
}


def package_kind(item):
    code = (item.package_type or "").strip().lower()
    if code in PACKAGE_KINDS:
        return PACKAGE_KINDS[code]
    # Never fold regional or overseas packages into the mainland quota.
    region = (item.region or "").lower().replace("_", "-")
    if region and region != "china-common":
        return None
    name = (
        (item.remark or "")
        .replace(" ", "")
        .replace("（", "(")
        .replace("）", ")")
        .replace("中国内地", "中国大陆")
    )
    return {"下行流量包(中国大陆)": "traffic", "标准存储包(中国大陆)": "storage"}.get(
        name
    )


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
            kind = package_kind(item)
            if kind is None:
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


class ReadError(ValueError):
    """Safe, user-visible message. Never include SDK request details."""


def failure(exc):
    for _ in range(10):
        if not exc:
            break
        code = getattr(exc, "code", None)
        if code:
            if code in (
                "InvalidAccessKeyId",
                "InvalidAccessKeyId.NotFound",
                "InvalidAccessKeyId.Inactive",
            ):
                return "AccessKey ID 无效或已停用"
            if code in ("SignatureDoesNotMatch", "InvalidAccessKeySecret"):
                return "签名不匹配，请检查 AccessKey Secret"
            if code in (
                "AccessDenied",
                "Forbidden",
                "Unauthorized",
                "Forbidden.RAM",
            ) or str(code).startswith(("Forbidden.", "NoPermission")):
                return "权限不足"
            if code == "NoSuchBucket":
                return "Bucket 不存在"
            if code == "RequestTimeTooSkewed":
                return "服务器时钟偏差"
            if code == "InvalidBucketName":
                return "Bucket 名称无效"
            return "云端拒绝请求"
        if isinstance(exc, TimeoutError) or type(exc).__name__ in (
            "ConnectTimeoutError",
            "ReadTimeoutError",
            "ConnectTimeout",
            "ReadTimeout",
        ):
            return "网络超时"
        exc = getattr(exc, "_error", None) or exc.__cause__ or exc.__context__
    return "网络或返回数据异常"


def bucket_stats(cfg):
    import alibabacloud_oss_v2 as oss

    for accelerated in (False, True):
        options = oss.config.load_default()
        options.credentials_provider = oss.credentials.StaticCredentialsProvider(
            cfg["ak"], cfg["sk"]
        )
        options.region = "cn-shanghai"
        options.connect_timeout = 4
        options.readwrite_timeout = 8
        options.retry_max_attempts = 1
        options.use_accelerate_endpoint = accelerated
        try:
            stat = oss.Client(options).get_bucket_stat(
                oss.models.GetBucketStatRequest(bucket=cfg["bucket"])
            )
            return stat, ("传输加速" if accelerated else "上海直连")
        except Exception as exc:
            why = failure(exc)
            if not accelerated and why == "网络超时" and cfg.get("accelerate"):
                continue
            route = "上海直连超时，加速端点" if accelerated else "上海直连"
            hint = "，请核对 oss:GetBucketStat" if why == "权限不足" else ""
            raise ReadError(f"Bucket 统计 · {route}{why}{hint}") from None


def fetch(cfg):
    from alibabacloud_bssopenapi20171214.client import Client
    from alibabacloud_tea_openapi.utils_models import Config

    stat, route = bucket_stats(cfg)
    try:
        standard = gb(stat.standard_storage, "byte")
        used = gb(stat.storage, "byte")
    except Exception:
        raise ReadError("Bucket 统计缺少有效的标准存储容量") from None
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
    except Exception as exc:
        why = failure(exc)
        hint = "，请检查 bss:DescribeInstances" if why == "权限不足" else ""
        raise ReadError(f"Bucket 统计成功（{route}），资源包查询{why}{hint}") from None
    return dict(
        route=route,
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
            "route",
            "accelerate",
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
