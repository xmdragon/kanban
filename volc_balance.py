"""火山引擎费用中心，只读取人民币可用余额。"""
from decimal import Decimal
import volcenginesdkbilling as billing
import volcenginesdkcore as core


def fetch_balance(secret):
    config = core.Configuration()
    config.ak, config.sk = secret["ak"], secret["sk"]
    config.region = "cn-beijing"
    config.auto_retry = False
    config.connect_timeout = 4
    config.read_timeout = 8
    api = billing.BILLINGApi(core.ApiClient(config))
    result = api.query_balance_acct(billing.QueryBalanceAcctRequest())
    amount = Decimal(str(result.available_balance))
    if not amount.is_finite() or result.currency not in (None, "", "CNY"):
        raise ValueError("无效的人民币余额")
    return format(amount, "f")


def check_balance(secret):
    try:
        return dict(status="正常", remaining=fetch_balance(secret))
    except Exception:
        return dict(status="异常")
