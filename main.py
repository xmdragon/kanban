import oss_monitor
from volc_balance import check_balance
import os, time, json, hashlib, secrets, base64, io, datetime as dt, threading
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from cryptography.fernet import Fernet
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import pyotp, qrcode
from apscheduler.schedulers.background import BackgroundScheduler
from checks import check, send
from contextlib import asynccontextmanager

db = create_engine(os.getenv("DATABASE", "sqlite:///kanban.db"), pool_pre_ping=True)
cipher = Fernet(base64.urlsafe_b64encode(bytes.fromhex(os.environ["APP_KEY"])))
lock = threading.RLock()
ph = PasswordHasher(memory_cost=32768)
now = lambda: int(time.time())
today = lambda: dt.date.today().isoformat()
digest = lambda v: hashlib.sha256(v.encode()).hexdigest()


def require(cond, msg="操作失败", status=400):
    if not cond:
        raise HTTPException(status, msg)


def save(k, v):
    with db.begin() as c:
        c.execute(
            text(
                "INSERT INTO items(k,v) VALUES(:k,:v) ON CONFLICT(k) DO UPDATE SET v=excluded.v"
            ),
            dict(k=k, v=cipher.encrypt(json.dumps(v).encode()).decode()),
        )


def read(k, default=None):
    with db.connect() as c:
        v = c.scalar(text("SELECT v FROM items WHERE k=:k"), dict(k=k))
    return json.loads(cipher.decrypt(v.encode())) if v else default


def log(msg):
    with lock:
        save("log", [[now(), msg]] + read("log", [])[:99])


def verify(h, p):
    try:
        return ph.verify(h, p)
    except VerifyMismatchError:
        return False


def confirm(a, p, code):
    require(verify(a["hash"], p), "账号或密码错误", 401)
    if a.get("otp"):
        if digest(code) in a.get("recovery", []):
            a["recovery"].remove(digest(code))
            save("admin", a)
            return
        step = now() // 30
        require(
            step > a.get("last", 0) and pyotp.TOTP(a["otp"]).verify(code),
            "动态码无效或已使用，请等待下一组",
            401,
        )
        a["last"] = step
        save("admin", a)


def init():
    with db.begin() as c:
        c.execute(
            text("CREATE TABLE IF NOT EXISTS items(k TEXT PRIMARY KEY,v TEXT NOT NULL)")
        )
    if not read("admin"):
        if len(os.environ.get("INITIAL_PASSWORD", "")) < 12:
            raise RuntimeError("Missing bootstrap password")
        save(
            "admin", {"hash": ph.hash(os.environ["INITIAL_PASSWORD"]), "initial": True}
        )


sessions = {}
failures = []
keys = {}


def new_session(res):
    token = secrets.token_urlsafe(32)
    sessions.clear()
    keys.clear()
    sessions[token] = now() + 43200
    res.set_cookie(
        "kb", token, httponly=True, secure=True, samesite="strict", max_age=43200
    )


def auth(req):
    t = req.cookies.get("kb", "")
    require(sessions.get(t, 0) > now(), "请登录", 401)
    return t


@asynccontextmanager
async def lifespan(app):
    init()
    scheduler = BackgroundScheduler()
    scheduler.add_job(tick, "interval", seconds=30, max_instances=1, coalesce=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def origin(req, call_next):
    if (
        req.method != "GET"
        and req.url.path not in ("/api/report", "/api/kick-report")
        and (
            req.headers.get("origin") != os.environ["ORIGIN"]
            or req.headers.get("x-kanban") != "1"
        )
    ):
        return JSONResponse({"detail": "来源不正确"}, 403)
    return await call_next(req)


@app.post("/api/login")
def login(d: dict, res: Response):
    with lock:
        failures[:] = [i for i in failures if i > now() - 300]
        require(len(failures) < 10, "尝试过多，5 分钟后重试", 429)
        failures.append(now())
        a = read("admin")
        require(d.get("name") == "admin", "账号或密码错误", 401)
        if a.get("otp") and not d.get("code") and verify(a["hash"], d["password"]):
            return {"otp": True}
        confirm(a, d["password"], d.get("code", ""))
        failures.clear()
        new_session(res)
        log("管理员登录")
        return {}


def unlocked():
    if keys.get("until", 0) <= now():
        keys.clear()
    return bool(keys)


def public(r):
    return {
        k: v for k, v in r.items() if k not in ("secret", "token", "password", "bot")
    }


@app.get("/api/state")
def state(req: Request):
    with lock:
        auth(req)
        a = read("admin")
        if a.get("initial"):
            return {"initial": True}
        return dict(
            oss=oss_monitor.summary(read("oss"), now()),
            rows=[public(r) for r in read("rows", [])],
            otp=bool(a.get("otp")),
            settings=public(read("settings", {})),
            alerts=read("alerts", []),
            logs=read("log", []),
            vault=bool(read("vault")),
            items=(
                json.loads(keys["cipher"].decrypt(read("vault")["data"]))
                if unlocked() and req.query_params.get("vault") == "1"
                else None
            ),
        )


@app.post("/api/action")
def action(req: Request, d: dict, res: Response):
    with lock:
        auth(req)
        a = read("admin")
        op = d["op"]
        if op == "logout":
            sessions.clear()
            keys.clear()
            res.delete_cookie("kb")
            return {}
        if op in ("password", "bind", "disable"):
            confirm(a, d["password"], d.get("code", ""))
            if op == "password":
                require(
                    len(d["next"]) >= 12 and d["next"] != d["password"],
                    "新密码至少 12 位且不能与旧密码相同",
                )
                a["hash"] = ph.hash(d["next"])
                a["initial"] = False
            elif op == "bind":
                s = a.get("pending")
                require(
                    s and not a.get("otp") and pyotp.TOTP(s).verify(d["code"]),
                    "动态码错误",
                )
                recovery = [secrets.token_hex(8) for _ in range(6)]
                a["recovery"] = [digest(c) for c in recovery]
                a["otp"] = a.pop("pending")
                a["last"] = now() // 30
            else:
                a.pop("otp", None)
                a.pop("recovery", None)
            save("admin", a)
            new_session(res)
            log("更新登录安全设置")
            if op == "bind":
                return {"recovery": "\n".join(recovery)}
            return {}
        require(not a.get("initial"), "请先修改密码")
        if op == "qr":
            require(not a.get("otp"))
            a["pending"] = pyotp.random_base32()
            save("admin", a)
            buf = io.BytesIO()
            qrcode.make(
                pyotp.TOTP(a["pending"]).provisioning_uri("admin", issuer_name="Kanban")
            ).save(buf, format="PNG")
            return {
                "qr": "data:image/png;base64,"
                + base64.b64encode(buf.getvalue()).decode(),
                "seed": a["pending"],
            }
        if op == "lock":
            keys.clear()
            return {}
        if op == "unlock":
            v = read("vault", {})
            salt = bytes.fromhex(v["salt"]) if v else secrets.token_bytes(16)
            require(len(d["password"]) >= 12, "保险箱主密码至少 12 位")
            f = Fernet(
                base64.urlsafe_b64encode(
                    hashlib.scrypt(
                        d["password"].encode(),
                        salt=salt,
                        n=32768,
                        r=8,
                        p=1,
                        maxmem=67108864,
                        dklen=32,
                    )
                )
            )
            if v:
                try:
                    f.decrypt(v["data"])
                except Exception:
                    raise HTTPException(400, "主密码错误")
            else:
                save("vault", {"salt": salt.hex(), "data": f.encrypt(b"[]").decode()})
            keys.update(cipher=f, until=now() + 300)
            log("解锁保险箱")
            return {}
        if op == "settings":
            cfg = read("settings", {})
            cfg.update(
                {
                    k: v
                    for k, v in d["row"].items()
                    if k in "host port mail to chat days bot password".split()
                    and (v or k not in ("password", "bot"))
                }
            )
            save("settings", cfg)
            log("更新提醒设置")
            return {}
        if op == "rotate":
            rows = read("rows", [])
            row = next(
                (x for x in rows if x["id"] == d["id"] and x["kind"] == "服务器"), None
            )
            require(row is not None)
            token = secrets.token_urlsafe(32)
            row["token"] = digest(token)
            save("rows", rows)
            log("轮换服务器令牌")
            return {"token": token}
        if op == "clear":
            save("alerts", [])
            return {}
        if op in ("save", "delete", "renew", "secret", "forget"):
            vault = op in ("secret", "forget")
            if vault:
                require(unlocked(), "请重新解锁")
            rows = (
                json.loads(keys["cipher"].decrypt(read("vault")["data"]))
                if vault
                else read("rows", [])
            )
            r = d["row"]
            i = r.get("id") or secrets.token_hex(10)
            old = next((x for x in rows if x["id"] == i), {})
            require(not old.get("volc") or op == "delete", "请使用火山引擎余额设置")
            rows = [x for x in rows if x["id"] != i]
            result = {}
            if op == "renew":
                require(old and d["date"] > old.get("expiry", ""), "请选择更晚的到期日")
                rows.insert(0, dict(old, expiry=d["date"]))
                r = dict(
                    kind="费用",
                    name=old["name"],
                    category="续费",
                    price=d["price"],
                    currency=old.get("currency", "CNY"),
                    date=today(),
                    asset=i,
                )
                i = secrets.token_hex(10)
                old = {}
            if op not in ("delete", "forget"):
                require(
                    r.get("name", "").strip() and len(r["name"]) <= 120, "请输入名称"
                )
                if r.get("expiry"):
                    dt.date.fromisoformat(r["expiry"])
                if not vault:
                    r = {
                        k: v
                        for k, v in r.items()
                        if k
                        in "kind name category account url price currency expiry date auto notes remaining total reset threshold path secret asset unit scale ip spec week weekReset".split()
                    }
                    if not r.get("secret"):
                        r.pop("secret", None)
                    if old.get("url") != r.get("url") and not r.get("secret"):
                        old.pop("secret", None)
                    if r["kind"] == "服务器" and not old:
                        result["token"] = secrets.token_urlsafe(32)
                        r["token"] = digest(result["token"])
                    import math

                    for k in (
                        "price",
                        "remaining",
                        "threshold",
                        "total",
                        "scale",
                        "week",
                    ):
                        if r.get(k):
                            try:
                                require(math.isfinite(float(r[k])), "数值不正确")
                            except ValueError:
                                raise HTTPException(400, "数值不正确")
                    if r["kind"] == "费用":
                        require(
                            r.get("date") and r.get("price") is not None,
                            "请填写日期和金额",
                        )
                rows.insert(0, dict(old | r, id=i))
            if vault:
                save(
                    "vault",
                    dict(
                        read("vault"),
                        data=keys["cipher"].encrypt(json.dumps(rows).encode()).decode(),
                    ),
                )
                keys["until"] = now() + 300
            else:
                save("rows", rows)
            log("更新保险箱" if vault else "更新记录 " + r.get("name", ""))
            return result
        require(op in ("test", "sync", "oss", "ossSync", "ossPause", "volc"))
    if op == "volc":
        return configure_volc(d)
    if op.startswith("oss"):
        return update_oss(d)
    if op == "test":
        return {"message": send(read("settings", {}), "Kanban 通知测试")}
    tick(True)
    return {}


def configure_volc(d):
    old = next((r for r in read("rows", []) if r.get("volc")), {})
    secret = {k: str(d.get(k, "")).strip() for k in ("ak", "sk")}
    if not any(secret.values()):
        secret = old.get("secret", {})
    require(
        secret.get("ak") and secret.get("sk"),
        "请同时填写 Access Key ID 和 Secret Access Key",
    )
    threshold = str(d.get("threshold", "20"))
    import math

    try:
        require(
            math.isfinite(float(threshold)) and float(threshold) >= 0, "预警阈值无效"
        )
    except ValueError:
        raise HTTPException(400, "预警阈值无效")
    patch = check_balance(secret)
    require("remaining" in patch, "余额查询失败，请核对密钥、余额查询权限与网络")
    with lock:
        rows = read("rows", [])
        current = next((r for r in rows if r.get("volc")), {})
        require(
            current.get("id") == old.get("id")
            and current.get("secret") == old.get("secret"),
            "配置已变更，请刷新",
        )
        if not current:
            current = dict(
                id=secrets.token_hex(10),
                kind="云服务",
                volc=True,
                name="火山引擎 · 可用余额",
                category="火山引擎",
                unit="元",
                currency="CNY",
            )
            rows.insert(0, current)
        if secret != old.get("secret"):
            current["samples"] = []
        current.update(patch, secret=secret, threshold=threshold, checked=now())
        current["samples"] = (
            current.get("samples", []) + [[now(), patch["remaining"]]]
        )[-672:]
        save("rows", rows)
        log("更新火山引擎余额监控")
    return {"message": "火山引擎余额已同步"}


@app.post("/api/report")
def report(req: Request, d: dict):
    with lock:
        token = digest(req.headers.get("authorization", "").removeprefix("Bearer "))
        rows = read("rows", [])
        r = next((r for r in rows if r.get("token") == token), None)
        require(r and r["kind"] == "服务器", "未授权", 403)
        require(now() - r.get("seen", 0) >= 10, "过于频繁", 429)
        stats = {
            k: round(float(d[k]), 2)
            for k in ("cpu", "ram", "disk", "rx", "tx", "uptime")
        }
        r.update(
            seen=now(),
            stats=stats,
            history=r.get("history", [])[-119:] + [stats],
            containers=[str(x)[:100] for x in d.get("containers", [])[:40]],
        )
        save("rows", rows)
        return {}


@app.post("/api/kick-report")
def kick_report(req: Request, d: dict):
    header = req.headers.get("authorization", "")
    expected = read("kick_digest")
    require(
        expected
        and header.startswith("Bearer ")
        and secrets.compare_digest(expected, digest(header[7:])),
        "未授权",
        403,
    )
    require(
        set(d) <= {"instant", "next_day"}
        and all(type(v) is int and 0 <= v < 2**63 for v in d.values()),
        "点数格式错误",
    )
    with lock:
        rows = read("rows", [])
        updated = []
        for r in rows:
            key = r.get("kick")
            if not key or r["kind"] != "云服务":
                continue
            if key not in d:
                r.update(status="异常")
                continue
            value = str(d[key])
            r.update(
                remaining=value,
                checked=now(),
                status="正常",
                samples=(r.get("samples", []) + [[now(), value]])[-672:],
            )
            updated.append(key)
        save("rows", rows)
    return {"updated": updated}


def warnings(r, cfg):
    if r.get("kick") and now() - r.get("checked", 0) > 2400:
        yield "踢跟卖点数上报超时"

    if r.get("expiry"):
        days = (dt.date.fromisoformat(r["expiry"]) - dt.date.today()).days
        if days in [
            int(x)
            for x in (cfg.get("days") or "30,15,7,3,1,0").split(",")
            if x.strip().isdigit()
        ]:
            yield f"{days} 天后到期" if days else "今天到期"
        if days < 0:
            yield "已过期"
    if (
        r.get("threshold")
        and r.get("remaining")
        and float(r["remaining"]) <= float(r["threshold"])
    ):
        yield "额度不足"
    if r.get("week") and float(r["week"]) <= 10:
        yield "每周额度不足"
    if r.get("status") == "异常":
        yield "检测或同步异常"
    if r.get("seen"):
        if now() - r["seen"] > 90:
            yield "服务器离线"
        else:
            for k, name in [("cpu", "CPU"), ("ram", "内存"), ("disk", "磁盘")]:
                if r["stats"][k] >= 90:
                    yield name + "使用率过高"


oss_job = threading.Lock()


def update_oss(d):
    import math, re

    op = d["op"]
    if not oss_job.acquire(False):
        raise HTTPException(409, "正在同步，请稍后再试")
    try:
        cfg = read("oss", {})
        if op == "ossPause":
            for k in ("ak", "sk", "error"):
                cfg.pop(k, None)
            save("oss", cfg)
            log("移除 OSS 同步凭据")
            return {"message": "同步已停止，保留最后快照"}
        if op == "oss":
            for k in ("trafficLimit", "storageLimit"):
                try:
                    n = float(d.get(k, ""))
                    require(math.isfinite(n) and n >= 0, "阈值不可为负")
                    cfg[k] = n
                except ValueError:
                    raise HTTPException(400, "请输入阈值")
            if d.get("ak") or d.get("sk"):
                require(
                    d.get("ak", "").strip() and d.get("sk", "").strip(),
                    "请填写完整的专用凭据",
                )
                cfg.update(ak=d["ak"].strip(), sk=d["sk"].strip())
            bucket = d.get("bucket", "").strip()
            require(
                re.fullmatch("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket),
                "Bucket 名称无效",
            )
            if bucket != cfg.get("bucket"):
                require(d.get("ak") and d.get("sk"), "更换 Bucket 请重新填写凭据")
                cfg.pop("account", None)
                cfg.pop("packs", None)
                cfg["accelerate"] = False
            if "accelerate" in d:
                cfg["accelerate"] = d["accelerate"] is True
            cfg["bucket"] = bucket
            if not cfg.get("ak"):
                require("packs" in cfg, "需要专用只读凭据")
                save("oss", cfg)
                return {"message": "已保存提醒阈值"}
        require(cfg.get("ak"), "请先填写只读凭据")
        try:
            fresh = oss_monitor.fetch(cfg)
            current = {x["id"] for x in fresh["packs"]}
            if any(
                x["end"] > now() and x["id"] not in current
                for x in cfg.get("packs", [])
            ):
                raise oss_monitor.ReadError(
                    "Bucket 统计成功，资源包列表未匹配已有有效包，请核对费用中心账号和包类型"
                )
        except Exception as e:
            message = (
                str(e) if isinstance(e, oss_monitor.ReadError) else "阿里云读取失败"
            )
            log("OSS 同步异常 · " + message)
            if op != "oss":
                cfg.update(error=message, attempt=now())
                save("oss", cfg)
            raise HTTPException(400, message)
        cfg.update(fresh, checked=now(), attempt=now(), source="API", error="")
        save("oss", cfg)
        if op == "oss":
            log("已验证 OSS 只读连接并保存")
        return {"message": "OSS 同步成功"}
    finally:
        oss_job.release()


def poll_oss(cfg, force):
    stored = read("oss")
    if not stored:
        return
    if stored.get("ak") and (force or now() - stored.get("attempt", 0) >= 900):
        try:
            update_oss({"op": "ossSync"})
        except HTTPException:
            pass
    data = oss_monitor.summary(read("oss"), now())
    active = []
    if data["error"]:
        active.append("同步失败，保留上次数据")
    for key, label in [("traffic", "下行流量"), ("storage", "标准存储预估")]:
        if data[key]["left"] <= data[key + "Limit"]:
            active.append(label + "总余量不足（≤ " + str(data[key + "Limit"]) + " GB）")
    for pack in data["packs"]:
        if pack["active"]:
            for warning in warnings(dict(expiry=pack["expiry"][:10]), cfg):
                active.append(pack["id"] + " " + warning)
    previous = read("ossAlerts", [])
    if previous != active:
        save("ossAlerts", active)
        for msg in active:
            if msg in previous:
                continue
            message = "阿里云 OSS · " + msg
            with lock:
                save("alerts", [[now(), message]] + read("alerts", [])[:199])
            log(send(cfg, message))


job = threading.Lock()


def tick(force=False):
    if not job.acquire(False):
        return
    try:
        cfg = read("settings", {})
        poll_oss(cfg, force)
        for original in read("rows", []):
            patch = {}
            if (
                original.get("volc")
                or (
                    original.get("url")
                    and (original["kind"] == "监控" or original.get("path"))
                )
            ) and (
                force
                or now() - original.get("checked", 0)
                >= (60 if original["kind"] == "监控" else 900)
            ):
                patch = (
                    check_balance(original["secret"])
                    if original.get("volc")
                    else check(original)
                )
                patch["checked"] = now()
                patch["checks"] = original.get("checks", [])[-47:] + [
                    patch["status"] == "正常"
                ]
            with lock:
                rows = read("rows", [])
                r = next((x for x in rows if x["id"] == original["id"]), None)
                if (
                    not r
                    or r.get("url") != original.get("url")
                    or r.get("secret") != original.get("secret")
                ):
                    continue
                if "remaining" in patch:
                    patch["samples"] = (
                        r.get("samples", []) + [[now(), patch["remaining"]]]
                    )[-672:]
                r.update(patch)
                active = list(warnings(r, cfg))
                previous = r.get("active", [])
                events = [w for w in active if w not in previous]
                if not active and previous and not any("到期" in x for x in previous):
                    events.append("提醒已解除")
                if patch or active != previous:
                    r["active"] = active
                    save("rows", rows)
                messages = [r["name"] + " · " + w for w in events]
                for msg in messages:
                    save("alerts", [[now(), msg]] + read("alerts", [])[:199])
            for msg in messages:
                log(send(cfg, msg))
        with lock:
            unlocked()
    finally:
        job.release()


app.mount("/", StaticFiles(directory="dist", html=True))
