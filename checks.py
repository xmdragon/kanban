import socket, ipaddress, ssl, http.client, json, time, smtplib
from urllib.parse import urlsplit, urlencode
from email.message import EmailMessage


def public_ip(host):
    ip = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    a = ipaddress.ip_address(ip)
    if not a.is_global or a.is_multicast:
        raise ValueError()
    return ip


def fetch(url, token="", data=None):
    u = urlsplit(url)
    if u.scheme != "https" or u.port not in (443, None) or u.username:
        raise ValueError()
    ip = public_ip(u.hostname)
    c = http.client.HTTPSConnection(u.hostname, timeout=6)
    c._create_connection = lambda addr, *a, **kw: socket.create_connection((ip, 443), 6)
    try:
        headers = {"User-Agent": "Kanban/1"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if data:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        c.request(
            "POST" if data else "GET",
            (u.path or "/") + ("?" + u.query if u.query else ""),
            body=data,
            headers=headers,
        )
        res = c.getresponse()
        if not 200 <= res.status < 400:
            raise ValueError()
        return res.read(524288)
    finally:
        c.close()


def check(r):
    start = time.monotonic()
    try:
        content = fetch(r["url"], r.get("secret", ""))
        result = dict(status="正常", ms=round((time.monotonic() - start) * 1000))
        if r.get("path"):
            v = json.loads(content)
            for k in r["path"].split("."):
                if isinstance(v, list) and k in ("CNY", "USD"):
                    # DeepSeek 的余额数组可能包含多个币种，不能依赖返回顺序。
                    (v,) = [item for item in v if item.get("currency") == k]
                else:
                    v = v[k]
            import math

            amount = float(v) * float(r.get("scale") or 1)
            if not math.isfinite(amount):
                raise ValueError()
            result["remaining"] = str(round(amount, 4))
        return result
    except Exception:
        return dict(status="异常", ms=None)


def send(cfg, msg):
    out = []
    if cfg.get("chat") and cfg.get("bot"):
        try:
            fetch(
                "https://api.telegram.org/bot" + cfg["bot"] + "/sendMessage",
                data=urlencode(dict(chat_id=cfg["chat"], text=msg)),
            )
            out.append("Telegram 已发送")
        except Exception:
            out.append("Telegram 失败")
    if cfg.get("host") and cfg.get("to"):
        try:
            host = cfg["host"]
            port = int(cfg.get("port") or 465)
            if port not in (465, 587):
                raise ValueError()
            ctx = ssl.create_default_context()
            server = (
                smtplib.SMTP_SSL(timeout=10, context=ctx)
                if port == 465
                else smtplib.SMTP(timeout=10)
            )
            server._host = host
            ip = public_ip(host)
            server._get_socket = lambda h, p, t: (
                ctx.wrap_socket(socket.create_connection((ip, p), t), server_hostname=h)
                if port == 465
                else socket.create_connection((ip, p), t)
            )
            server.connect(host, port)
            with server:
                if port == 587:
                    server.starttls(context=ctx)
                server.login(cfg["mail"], cfg["password"])
                m = EmailMessage()
                m["Subject"] = "Kanban 提醒"
                m["From"] = cfg["mail"]
                m["To"] = cfg["to"]
                m.set_content(msg)
                server.send_message(m)
            out.append("邮件已发送")
        except Exception:
            out.append("邮件失败")
    return " · ".join(out) or "仅站内提醒"
