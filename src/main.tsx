import { OssPanel } from "./Oss";
import React, { useState as S, useEffect as E } from "react";
import { createRoot } from "react-dom/client";
import {
  House,
  Layers,
  Sparkles,
  Activity,
  LockKeyhole,
  Wallet,
  CalendarDays,
  Bell,
  Settings,
  Search,
  Plus,
  User,
  Eye,
  EyeOff,
  ShieldCheck,
  Server,
  Cloud,
  Globe,
  ArrowRight,
  Menu,
  X,
  RefreshCw,
  Copy,
  KeyRound,
  TriangleAlert,
  Trash2,
  LogOut,
  CheckSquare,
  Clock,
  Sun,
  Moon,
  ChevronRight,
  Database,
} from "lucide-react";
import "./style.css";
const pages = [
  "概览",
  "资产管理",
  "AI 服务",
  "监控中心",
  "凭据保险箱",
  "费用统计",
  "续费日历",
  "提醒中心",
  "系统设置",
];
const icons = [
  House,
  Layers,
  Sparkles,
  Activity,
  LockKeyhole,
  Wallet,
  CalendarDays,
  Bell,
  Settings,
];
const types = [
  "服务器",
  "域名",
  "AI 服务",
  "云服务",
  "软件订阅",
  "网络服务",
  "SSL 证书",
  "其他",
];
const date = (d = new Date()) =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Shanghai" }).format(d);
const days = (r) =>
  r.expiry
    ? Math.round((Date.parse(r.expiry) - Date.parse(date())) / 86400000)
    : Infinity;
const due = (r) =>
  days(r) < 0
    ? "已过期"
    : days(r) === 0
      ? "今天到期"
      : days(r) === 1
        ? "明天到期"
        : days(r) === Infinity
          ? "长期"
          : days(r) + " 天后到期";
const membership = (r) => r.kind === "AI 服务" && r.category === "会员订阅";
const low = (r) =>
  !membership(r) &&
  r.threshold &&
  r.remaining !== "" &&
  +r.remaining <= +r.threshold;
const price = (r) =>
  (({ CNY: "¥", USD: "$", HKD: "HK$" })[r.currency] || "¥") +
  Number(r.price || 0).toLocaleString();
const stamp = (t) =>
  t ? new Date(t * 1000).toLocaleString("zh-CN") : "尚未同步";
const percent = (r) =>
  r.total > 0
    ? Math.min(100, Math.max(0, Math.round((r.remaining / r.total) * 100)))
    : 0;
function Logo() {
  return (
    <strong className="logo">
      <img src="/logo.svg" />
      Kanban
    </strong>
  );
}
function Empty({ children = "暂无记录" }) {
  return (
    <div className="empty">
      <Database />
      {children}
    </div>
  );
}
function Bar({ value, color = "var(--accent)" }) {
  return (
    <div className="bar">
      <i style={{ width: value + "%", background: color }} />
    </div>
  );
}
function Chart({ values, alt = [] }: { values: number[]; alt?: number[] }) {
  const max = Math.max(1, ...values, ...alt);
  const pts = (a) =>
    a
      .map(
        (v, i) =>
          (i * 500) / Math.max(a.length - 1, 1) + "," + (138 - (v / max) * 130),
      )
      .join(" ");
  return (
    <svg className="chart" viewBox="0 0 500 145" preserveAspectRatio="none">
      <defs>
        <linearGradient id="fill" x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="#8785ff" stopOpacity=".5" />
          <stop offset="1" stopColor="#8785ff" stopOpacity=".01" />
        </linearGradient>
      </defs>
      {[10, 42, 74, 106, 138].map((y) => (
        <path
          key={y}
          d={"M0 " + y + "H500"}
          stroke="var(--line)"
          strokeDasharray="4 3"
        />
      ))}
      <polygon points={"0,145 " + pts(values) + " 500,145"} fill="url(#fill)" />
      <polyline
        points={pts(values)}
        fill="none"
        stroke="var(--accent)"
        strokeWidth="3"
      />
      <polyline
        points={pts(alt)}
        fill="none"
        stroke="var(--green)"
        strokeWidth="3"
      />
    </svg>
  );
}
async function api(path = "state", d?: any) {
  const r = await fetch(
    "/api/" + path,
    d
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Kanban": "1" },
          body: JSON.stringify(d),
        }
      : {},
  );
  if (!r.ok)
    throw Error((await r.json().catch(() => ({}))).detail || "请求失败");
  return r.json();
}
function App() {
  const [calMonth, CM] = S(date().slice(0, 7));
  const [data, set] = S<any>(null),
    [p, page] = S(0),
    [tab, T] = S(""),
    [form, F] = S<any>(null),
    [q, Q] = S(""),
    [msg, M] = S(""),
    [sel, A] = S(""),
    [show, V] = S(false),
    [menu, U] = S(false),
    [theme, H] = S(localStorage.theme || "深色"),
    [busy, B] = S(false),
    [login, L] = S<any>({ name: "admin" }),
    [currency, C] = S("CNY");
  E(() => {
    const quota = location.hash.match(/^#quota=(\d{1,10}(?:\.\d{1,6})?)$/);
    if (data?.rows && quota) {
      history.replaceState(null, "", "/");
      F({ op: "import", remaining: quota[1] });
    }
  }, [data]);
  const refresh = () =>
    api(p === 4 ? "state?vault=1" : "state")
      .then((x) => {
        set(x);
        if (x.initial)
          F((old) => (old?.op === "password" ? old : { op: "password" }));
        else if (!x.items) F((old) => (old?.op === "secret" ? null : old));
      })
      .catch((e) => {
        if (e.message === "请登录") {
          set(false);
          F(null);
        } else M(e.message);
      });
  E(() => {
    refresh();
    let i = setInterval(refresh, 30000);
    return () => clearInterval(i);
  }, [p]);
  E(() => {
    if (msg) {
      let i = setTimeout(() => M(""), 4800);
      return () => clearTimeout(i);
    }
  }, [msg]);
  E(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.theme = theme;
  }, [theme]);
  E(() => {
    function handle(e) {
      if (e.key === "Escape") {
        if (!data?.initial) F(null);
        U(false);
        Q("");
      }
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        document.querySelector<HTMLInputElement>("#search")?.focus();
      }
    }
    window.addEventListener("keydown", handle);
    return () => window.removeEventListener("keydown", handle);
  }, [data]);
  const go = (i, t = "") => {
    if (p === 4 && i !== 4) {
      set({ ...data, items: null });
      api("action", { op: "lock" }).catch(() => {});
    }
    page(i);
    T(t);
    Q("");
    V(false);
    U(false);
    A("");
    window.scrollTo(0, 0);
  };
  async function run(d: any) {
    if (busy) return;
    B(true);
    try {
      if (d.op === "login") {
        let res = await api("login", login);
        if (res.otp) {
          L({ ...login, otp: true });
          return;
        }
        L({ name: "admin" });
      } else {
        let res = await api("action", d);
        if (res.qr) {
          F({ op: "bind", ...res });
          return;
        }
        if (res.message) M(res.message);
        if (d.op === "logout") {
          set(false);
          go(0);
          F(null);
          return;
        }
        F(
          res.token
            ? { op: "token", token: res.token }
            : res.recovery
              ? { op: "recovery", recovery: res.recovery }
              : null,
        );
        if (d.op === "save" && d.row.kind === "服务器" && !res.token)
          M("已保存");
        if (d.op === "sync") M("已完成检测与同步");
      }
      V(false);
      await refresh();
    } catch (e) {
      M(e.message);
      if (d.op === "oss")
        F((prev) => (prev ? { ...prev, feedback: e.message } : prev));
    } finally {
      B(false);
    }
  }
  const toast = msg && <div className="toast">{msg}</div>;
  if (data === null) return <div className="empty">{msg || "加载中…"}</div>;
  if (!data)
    return (
      <div className="login">
        {toast}
        <Logo />
        <div className="art">
          <i />
          <i />
          <i />
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            run({ op: "login" });
          }}
        >
          <h1>{login.otp ? "双因素验证" : "登录 Kanban"}</h1>
          {(login.otp ? ["code"] : ["name", "password"]).map((k) => (
            <label key={k}>
              {
                {
                  name: "用户名",
                  password: "密码",
                  code: "Authenticator 动态码",
                }[k]
              }
              <div className="input">
                {k === "name" ? <User /> : <LockKeyhole />}
                <input
                  required
                  autoFocus={k !== "name"}
                  autoComplete={
                    k === "password"
                      ? "current-password"
                      : k === "code"
                        ? "one-time-code"
                        : "username"
                  }
                  type={k === "password" && !show ? "password" : "text"}
                  value={login[k] || ""}
                  onChange={(e) => L({ ...login, [k]: e.target.value })}
                />
                {k === "password" && (
                  <button
                    type="button"
                    className="icon"
                    onClick={() => V(!show)}
                  >
                    {show ? <EyeOff /> : <Eye />}
                  </button>
                )}
              </div>
            </label>
          ))}
          <button className="primary" disabled={busy}>
            {busy ? "验证中…" : login.otp ? "验证并登录" : "下一步"}
          </button>
          <small>
            <ShieldCheck />
            {login.otp
              ? "输入 6 位动态码或一次性恢复码"
              : "已绑定的账号将继续验证 Authenticator 动态码"}
          </small>
          {login.otp && (
            <button type="button" onClick={() => L({ name: "admin" })}>
              返回
            </button>
          )}
        </form>
      </div>
    );
  const { rows = [], logs = [], settings = {}, alerts = [], items = [] } = data;
  const assets = rows.filter((r) => types.includes(r.kind)),
    ai = assets.filter((r) => r.kind === "AI 服务"),
    servers = assets.filter((r) => r.kind === "服务器"),
    mon = rows.filter((r) => r.kind === "监控"),
    fees = rows
      .filter((r) => r.kind === "费用")
      .sort((a, b) => b.date.localeCompare(a.date));
  const o = data.oss;
  const ossSetup = () =>
    F({
      op: "oss",
      bucket: o?.bucket || "",
      accelerate: !!o?.accelerate,
      trafficLimit: o?.trafficLimit ?? 10,
      storageLimit: o?.storageLimit ?? 50,
    });
  const ossPanel = (compact = false) => (
    <OssPanel
      compact={compact}
      info={o}
      configure={ossSetup}
      refresh={() => run({ op: "ossSync" })}
      busy={busy}
      open={() => go(1, "阿里云 OSS")}
    />
  );
  const packageDates = (o?.packs || [])
    .filter((x) => x.active)
    .map((x) => ({
      id: x.id,
      kind: "云服务",
      oss: true,
      name:
        "OSS " +
        (x.kind === "traffic" ? "下行流量包" : "标准存储包") +
        " · " +
        x.id.slice(-5),
      account: o.bucket,
      expiry: x.expiry.slice(0, 10),
    }));
  const exp = [...assets, ...packageDates]
      .filter((r) => r.expiry)
      .sort((a, b) => days(a) - days(b)),
    urgent = [...assets, ...packageDates]
      .filter((r) => days(r) <= 30 || low(r))
      .sort((a, b) => days(a) - days(b));
  const online = (r) => Date.now() / 1000 - r.seen <= 90;
  const month = date().slice(0, 7),
    total = fees.filter(
      (r) =>
        r.currency === currency &&
        r.date.startsWith(month) &&
        r.category !== "消耗",
    );
  const values = Array.from({ length: +date().slice(-2) }, (_, i) =>
    total.reduce((n, r) => n + (+r.date.slice(-2) <= i + 1 ? +r.price : 0), 0),
  );
  const amount = price({ currency, price: +values.at(-1).toFixed(2) });
  const volc = assets.find((r) => r.volc);
  const volcSetup = () =>
    F({ op: "volc", id: volc?.id, threshold: volc?.threshold ?? "20" });
  const edit = (r: any = {}) =>
    r.volc
      ? volcSetup()
      : r.oss
        ? go(1, "阿里云 OSS")
        : F({
            op: "save",
            kind: "服务器",
            currency: "CNY",
            unit: "%",
            date: date(),
            ...r,
          });
  const add = (kind = "服务器") => (
    <button className="primary" onClick={() => edit({ kind })}>
      <Plus />
      {kind === "监控"
        ? "新建监控"
        : kind === "费用"
          ? "记一笔"
          : kind === "AI 服务"
            ? "添加服务"
            : "添加资产"}
    </button>
  );
  const tabs = (a) => (
    <div className="tabs">
      {a.map((x, i) => (
        <button
          key={x}
          className={(tab || a[0]) === x ? "active" : ""}
          onClick={() => {
            T(x);
            A("");
            V(false);
          }}
        >
          {x}
        </button>
      ))}
    </div>
  );
  const entry = (r: any) => (
    <button key={r.id} className="entry" onClick={() => edit(r)}>
      <span className={"badge b" + types.indexOf(r.kind)}>
        {r.kind === "服务器" ? (
          <Cloud />
        ) : r.kind === "域名" ? (
          <Globe />
        ) : r.kind === "AI 服务" ? (
          <Sparkles />
        ) : (
          <Layers />
        )}
      </span>
      <span className="grow">
        <b>{r.name}</b>
        <small>{r.account || r.ip || r.category || r.kind}</small>
        {r.volc && (
          <small>
            同步{r.status} · {stamp(r.checked)}
          </small>
        )}
        {r.kick && (
          <small>
            上报{r.status} · {stamp(r.checked)}
          </small>
        )}
      </span>
      {!membership(r) && r.remaining !== undefined && r.remaining !== "" && (
        <span className={low(r) ? "red" : ""}>
          {r.remaining} {r.unit}
        </span>
      )}
      <span
        className={days(r) <= 1 ? "red" : days(r) <= 30 ? "amber" : "muted"}
      >
        {due(r)}
        <small>{r.expiry}</small>
      </span>
      <ChevronRight />
    </button>
  );
  const list = (a) =>
    a.length ? a.map(entry) : <Empty>暂无资产，可从右上角添加</Empty>;
  const trend = (
    <section>
      <h3>
        本月支出趋势
        <select value={currency} onChange={(e) => C(e.target.value)}>
          {["CNY", "USD", "HKD"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </h3>
      <Chart values={[0, ...values]} />
      <div className="between muted">
        <span>本月 1 日</span>
        <span>累计 {amount}</span>
        <span>今天</span>
      </div>
    </section>
  );
  const cards = (a, full = false) =>
    a.length ? (
      <div className="cards">
        {a.map((r) => (
          <button className="card" key={r.id} onClick={() => edit(r)}>
            <b>
              <Sparkles />
              {r.name}
            </b>
            <small>{r.category || r.account || "AI 服务"}</small>
            {membership(r) ? (
              <div className="between">
                <span>{r.auto === "开启" ? "自动续费" : "到期日"}</span>
                <strong>{r.expiry || "未设置"}</strong>
              </div>
            ) : (
              <>
                <div className="between">
                  剩余额度
                  <strong className={low(r) ? "red" : ""}>
                    {r.remaining || "—"} {r.unit}
                  </strong>
                </div>
                {r.total > 0 && <Bar value={percent(r)} />}
              </>
            )}
            <small>
              <Clock />
              {!membership(r) && r.reset
                ? r.reset.replace("T", " ") + " 重置"
                : due(r)}
            </small>
            {full && !membership(r) && quota(r)}
            {full && !membership(r) && (
              <small>
                {r.path
                  ? (r.status || "待同步") + " · " + stamp(r.checked)
                  : "手动维护"}
              </small>
            )}
          </button>
        ))}
      </div>
    ) : (
      <Empty>暂无 AI 服务</Empty>
    );
  const quota = (r: any) =>
    r.week !== undefined && r.week !== "" ? (
      <>
        <div className="between">
          本周剩余<strong>{r.week}%</strong>
        </div>
        <Bar value={+r.week} color="var(--green)" />
        <small>{r.weekReset?.replace("T", " ")}</small>
      </>
    ) : null;
  const active = (a) => a.find((r) => r.id === sel) || a[0];
  const s = active(servers),
    v = active(
      (items || []).filter((r) => !tab || tab === "全部" || r.category === tab),
    );
  const metrics = [
    ["全部资产", assets.length + (o ? 1 + packageDates.length : 0), Layers, 1],
    [
      "即将到期",
      exp.filter((r) => days(r) >= 0 && days(r) <= 30).length,
      CalendarDays,
      6,
    ],
    [
      "额度不足",
      assets.filter(low).length +
        (o
          ? ["storage", "traffic"].filter((k) => o[k].left <= o[k + "Limit"])
              .length
          : 0),
      TriangleAlert,
      o && ["storage", "traffic"].some((k) => o[k].left <= o[k + "Limit"])
        ? 1
        : 2,
    ],
    ["本月支出", amount, Wallet, 5],
  ] as any[];
  const copy = async (t) => {
    await navigator.clipboard.writeText(t);
    M("已复制");
  };
  const sync = (
    <button disabled={busy} onClick={() => run({ op: "sync" })}>
      <RefreshCw />
      {busy ? "同步中" : "同步全部"}
    </button>
  );
  const filter = (r) =>
    !tab || tab === "全部" || [r.kind, r.category].includes(tab);
  function consumption(r) {
    const history = r.samples || [];
    if (history.length < 2) return null;
    let cost = 0;
    for (let i = 1; i < history.length; i++)
      cost += Math.max(0, +history[i - 1][1] - history[i][1]);
    const span = (history.at(-1)[0] - history[0][0]) / 86400;
    return (
      <div key={r.id}>
        <h3>{r.name} · 余额走势</h3>
        <small>
          最近 {span.toFixed(1)} 天消耗 {cost.toFixed(2)} {r.unit}{" "}
          {cost > 0 && span >= 1
            ? " · 预计可用 " +
              Math.max(0, Math.floor((+r.remaining * span) / cost)) +
              " 天"
            : ""}
        </small>
        <Chart values={history.map((x) => +x[1])} />
      </div>
    );
  }
  const panel = () => {
    switch (p) {
      case 0:
        return (
          <>
            <section className="metrics">
              {metrics.map(([title, value, Icon, i]) => (
                <button key={title} onClick={() => go(i)}>
                  <Icon />
                  <span>
                    {title}
                    <strong>{value}</strong>
                  </span>
                </button>
              ))}
            </section>
            <div className="split">
              <section>
                <h3>
                  <CheckSquare />
                  待处理
                  <button className="link" onClick={() => go(6)}>
                    查看全部 <ArrowRight />
                  </button>
                </h3>
                {urgent.length ? (
                  urgent.slice(0, 3).map(entry)
                ) : (
                  <Empty>暂无到期或余额提醒</Empty>
                )}
              </section>
              {trend}
            </div>
            {o && ossPanel(true)}
            <section>
              <h3>
                AI 服务
                <button className="link" onClick={() => go(2)}>
                  管理 AI 服务 <ArrowRight />
                </button>
              </h3>
              {cards(ai.slice(0, 3))}
            </section>
            <section>
              <h3>运行状态</h3>
              <div className="row">
                <button onClick={() => go(3)}>
                  <Server />
                  服务器{" "}
                  <b className="green">
                    {servers.filter(online).length}/{servers.length} 在线
                  </b>
                </button>
                <button onClick={() => go(3, "服务可用性")}>
                  <ShieldCheck />
                  服务监控{" "}
                  <b>
                    {mon.filter((r) => r.status === "正常").length}/{mon.length}{" "}
                    正常
                  </b>
                </button>
              </div>
            </section>
          </>
        );
      case 1:
        return (
          <>
            {tabs(["全部", "阿里云 OSS", ...types])}
            {tab === "阿里云 OSS" ? (
              ossPanel()
            ) : (
              <>
                {o &&
                  (!tab || tab === "全部" || tab === "云服务") &&
                  ossPanel(true)}
                <section>{list(assets.filter(filter))}</section>
                {volc && filter(volc) && (
                  <section>
                    {consumption(volc) ?? (
                      <small>
                        火山引擎 ·
                        采集第二次余额后显示趋势，满一天后按消耗估算可用天数。
                      </small>
                    )}
                  </section>
                )}
              </>
            )}
          </>
        );
      case 2:
        return (
          <>
            {tabs(["全部", "会员订阅", "编程工具", "官方 API", "API 中转"])}
            <section>{cards(ai.filter(filter), true)}</section>
            <section>
              <h3>API 余额与同步</h3>
              {list(
                ai.filter(
                  (r) =>
                    !membership(r) && (r.path || r.category === "API 中转"),
                ),
              )}
              {ai.filter((r) => !membership(r)).map(consumption)}
            </section>
          </>
        );
      case 3:
        return (
          <>
            {tabs(["服务器", "服务可用性", "告警记录", "Agent 管理"])}
            {tab === "服务可用性" ? (
              <section>
                <h3>监控项 · 最近 48 次检测</h3>
                {mon.length ? (
                  mon.map((r) => (
                    <button
                      className="entry"
                      key={r.id}
                      onClick={() => edit(r)}
                    >
                      <Globe />
                      <b>{r.name}</b>
                      <span className="ticks">
                        {r.checks?.map((x, i) => (
                          <i
                            key={i}
                            style={{
                              background: x ? "var(--green)" : "var(--red)",
                            }}
                          />
                        ))}
                      </span>
                      <span>
                        {r.checks?.length
                          ? (
                              (r.checks.filter(Boolean).length /
                                r.checks.length) *
                              100
                            ).toFixed(1) + "%"
                          : "—"}
                      </span>
                      <span>{r.ms != null ? r.ms + " ms" : "—"}</span>
                      <span className={r.status === "正常" ? "green" : "red"}>
                        {r.status || "待检测"}
                      </span>
                    </button>
                  ))
                ) : (
                  <Empty>添加 HTTPS 地址开始检测</Empty>
                )}
              </section>
            ) : tab === "告警记录" ? (
              events(alerts)
            ) : tab === "Agent 管理" ? (
              <section>
                <h3>Linux Agent</h3>
                <p>
                  添加服务器时保存一次性显示的令牌，按仓库 README 安装 Agent。
                </p>
                {list(servers)}
              </section>
            ) : (
              <div className="detail">
                <section>
                  <h3>服务器列表</h3>
                  {servers.map((r) => (
                    <button
                      key={r.id}
                      className={"entry " + (s === r ? "active" : "")}
                      onClick={() => A(r.id)}
                    >
                      <span className={online(r) ? "green" : "muted"}>●</span>
                      {r.name}
                    </button>
                  ))}
                </section>
                <section>
                  {s ? (
                    <>
                      <h3>
                        <Cloud />
                        {s.name}
                        <button onClick={() => edit(s)}>编辑</button>
                      </h3>
                      <small>
                        {online(s) ? "在线" : "离线或未接入"} · {stamp(s.seen)}
                      </small>
                      {s.stats ? (
                        <>
                          <div className="cards">
                            {["cpu", "ram", "disk"].map((k, i) => (
                              <div className="card" key={k}>
                                {["CPU", "内存", "磁盘"][i]} {s.stats[k]}%
                                <Bar value={s.stats[k]} />
                              </div>
                            ))}
                          </div>
                          <h3>网络流量 · MB/s</h3>
                          <small>
                            上传 {s.stats.tx} · 下载 {s.stats.rx}
                          </small>
                          <Chart
                            values={s.history.map((x) => x.tx)}
                            alt={s.history.map((x) => x.rx)}
                          />
                          <h3>Docker 容器</h3>
                          {s.containers.map((x) => (
                            <p key={x}>{x}</p>
                          ))}
                        </>
                      ) : (
                        <Empty>等待 Agent 上报</Empty>
                      )}
                    </>
                  ) : (
                    <Empty>请先添加服务器</Empty>
                  )}
                </section>
              </div>
            )}
          </>
        );
      case 4:
        return !data.items ? (
          <section className="empty">
            <LockKeyhole />
            <h3>{data.vault ? "保险箱已锁定" : "创建独立保险箱"}</h3>
            <p>主密码无法找回。解锁后 5 分钟自动锁定。</p>
            <button className="primary" onClick={() => F({ op: "unlock" })}>
              {data.vault ? "解锁" : "创建主密码"}
            </button>
          </section>
        ) : (
          <>
            {tabs(["全部", "登录账号", "SSH 密钥", "API Key", "安全笔记"])}
            <div className="detail">
              <section>
                {(items || []).filter(filter).map((r) => (
                  <button
                    className={"entry " + (r === v ? "active" : "")}
                    key={r.id}
                    onClick={() => {
                      A(r.id);
                      V(false);
                    }}
                  >
                    <KeyRound />
                    {r.name}
                  </button>
                ))}
              </section>
              <section>
                {v ? (
                  <>
                    <h3>
                      {v.name}
                      <button onClick={() => F({ ...v, op: "secret" })}>
                        编辑
                      </button>
                    </h3>
                    <p>
                      {v.category} · {v.account}
                    </p>
                    <p>{v.url}</p>
                    <div className="row">
                      <code>{show ? v.secret : "••••••••••••"}</code>
                      <button onClick={() => V(!show)}>
                        <Eye />
                      </button>
                      <button onClick={() => copy(v.secret)}>
                        <Copy />
                      </button>
                    </div>
                    <p>{v.notes}</p>关联资产　
                    {assets.find((x) => x.id === v.asset)?.name || "—"}
                  </>
                ) : (
                  <Empty>还没有凭据</Empty>
                )}
              </section>
            </div>
          </>
        );
      case 5:
        return (
          <>
            {trend}
            <section>
              <h3>交易流水</h3>
              <small>充值计入支出，消耗单独记录。各币种分别统计。</small>
              {fees.length ? (
                fees.map((r) => (
                  <button className="entry" key={r.id} onClick={() => edit(r)}>
                    {r.date}
                    <b className="grow">{r.name}</b>
                    {r.category}　{price(r)}
                  </button>
                ))
              ) : (
                <Empty />
              )}
            </section>
          </>
        );
      case 6: {
        const [year, m] = calMonth.split("-").map(Number);
        const offset = (new Date(year, m - 1, 1).getDay() + 6) % 7;
        return (
          <>
            <section>
              <h3>
                续费日历
                <input
                  type="month"
                  value={calMonth}
                  onChange={(e) => e.target.value && CM(e.target.value)}
                />
              </h3>
              <div className="calendar">
                {Array.from("一二三四五六日").map((d) => (
                  <b key={d}>{d}</b>
                ))}
                {Array.from(
                  { length: offset + new Date(year, m, 0).getDate() },
                  (_, i) => {
                    const n = i + 1 - offset,
                      key = calMonth + "-" + String(n).padStart(2, "0");
                    return (
                      <div key={i} className={key === date() ? "active" : ""}>
                        {n > 0 ? n : ""}
                        {exp
                          .filter((r) => r.expiry === key)
                          .map((r) => (
                            <button key={r.id} onClick={() => edit(r)}>
                              {r.name}
                            </button>
                          ))}
                      </div>
                    );
                  },
                )}
              </div>
            </section>
            <section>
              <h3>全部到期计划</h3>
              {list(exp)}
            </section>
          </>
        );
      }
      case 7:
        return events(alerts);
      case 8:
        return (
          <>
            <section>
              <h3>登录与安全</h3>
              <div className="row">
                <button onClick={() => F({ op: "password" })}>修改密码</button>
                <button
                  onClick={() =>
                    data.otp ? F({ op: "disable" }) : run({ op: "qr" })
                  }
                >
                  {data.otp ? "解除" : "绑定"} Authenticator
                </button>
                <button onClick={() => run({ op: "logout" })}>
                  <LogOut />
                  退出登录
                </button>
              </div>
            </section>
            <section>
              <h3>通知与外观</h3>
              <button onClick={volcSetup}>火山引擎余额监控</button>{" "}
              <button onClick={ossSetup}>阿里云 OSS 只读同步</button>
              <br />
              <div className="row">
                <button onClick={() => F({ ...settings, op: "settings" })}>
                  Telegram 与邮件设置
                </button>
                <button onClick={() => run({ op: "test" })}>发送测试</button>
                <select value={theme} onChange={(e) => H(e.target.value)}>
                  {["跟随系统", "深色", "浅色"].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </div>
            </section>
            <h3>操作日志</h3>
            {events(logs)}
          </>
        );
    }
  };
  function events(a) {
    return (
      <section>
        {a.length ? (
          a.map(([t, m], i) => (
            <div className="entry" key={i}>
              <small>{stamp(t)}</small>
              {m}
            </div>
          ))
        ) : (
          <Empty />
        )}
      </section>
    );
  }
  const f = form || {},
    op = f.op;
  function field(
    k,
    label,
    type: any = "text",
    required = false,
    placeholder = "",
  ) {
    const props = {
      value: f[k] ?? "",
      required,
      placeholder,
      onChange: (e) => F({ ...f, [k]: e.target.value }),
    };
    return (
      <label>
        {label}
        {Array.isArray(type) ? (
          <select {...props}>
            <option value="">请选择</option>
            {type.map((x) => (
              <option key={x.id || x} value={x.id || x}>
                {x.name || x}
              </option>
            ))}
          </select>
        ) : type === "textarea" ? (
          <textarea {...props} />
        ) : (
          <input type={type} step="any" autoComplete="off" {...props} />
        )}
      </label>
    );
  }
  const title = {
    volc: "火山引擎余额监控",
    oss: "阿里云 OSS 只读同步",
    import: "导入剩余额度",
    recovery: "一次性恢复码",
    password: "修改登录密码",
    bind: "绑定 Authenticator",
    disable: "解除双因素认证",
    unlock: "保险箱主密码",
    token: "Agent 令牌 · 仅显示一次",
    settings: "提醒设置",
    secret: "凭据",
    save: f.id ? "编辑记录" : "添加记录",
    renew: "登记续费",
  }[op];
  const dialog = form && (
    <div className="shade">
      <form
        className="modal"
        onSubmit={(e) => {
          e.preventDefault();
          if (op === "import") {
            const row = ai.find((x) => x.id === f.asset);
            if (!row) return M("请先添加 AI 服务");
            run({ op: "save", row: { ...row, remaining: f.remaining } });
            return;
          }
          if (op === "token" || op === "recovery") {
            F(null);
            return;
          }
          if (op === "unlock" && !data.vault && f.password !== f.repeat)
            return M("两次输入不一致");
          run(["save", "settings", "secret"].includes(op) ? { op, row: f } : f);
        }}
      >
        <h3>
          {title}
          {!data.initial && (
            <button type="button" className="icon" onClick={() => F(null)}>
              <X />
            </button>
          )}
        </h3>
        {op === "volc" ? (
          <>
            <small>
              每 15 分钟查询人民币可用余额。专用 IAM 用户只需
              billing:QueryBalanceAcct 权限。凭据加密保存。
            </small>
            {volc && (
              <p>
                上次余额 ¥{volc.remaining} · 同步{volc.status} ·{" "}
                {stamp(volc.checked)}
              </p>
            )}
            {field(
              "ak",
              "Access Key ID",
              "password",
              !volc,
              "已配置时留空保留",
            )}
            {field(
              "sk",
              "Secret Access Key",
              "password",
              !volc,
              "已配置时留空保留",
            )}
            {field("threshold", "低于或等于时提醒（元）", "number", true)}
            <small>保存时立即验证。查询失败时保留上次余额。</small>
          </>
        ) : op === "oss" ? (
          <>
            <small>
              华东 2（上海） · 每 15 分钟更新。请使用仅授予下列权限的 RAM
              用户。凭据加密保存，留空保留原配置。
            </small>
            {field("bucket", "Bucket 名称", "text", true)}
            <details>
              <summary>查看只读 RAM 策略</summary>
              <pre style={{ whiteSpace: "pre-wrap" }}>
                {JSON.stringify(
                  {
                    Version: "1",
                    Statement: [
                      {
                        Effect: "Allow",
                        Action: ["bss:DescribeInstances"],
                        Resource: "*",
                      },
                      {
                        Effect: "Allow",
                        Action: ["oss:GetBucketStat"],
                        Resource: "acs:oss:*:*:" + f.bucket,
                      },
                    ],
                  },
                  null,
                  2,
                )}
              </pre>
            </details>
            <div className="row">
              <input
                id="oss-accelerate"
                type="checkbox"
                style={{ width: "auto" }}
                checked={!!f.accelerate}
                onChange={(e) => F({ ...f, accelerate: e.target.checked })}
              />
              <label htmlFor="oss-accelerate">
                直连超时后使用加速域名查询统计（可能计费）
              </label>
            </div>
            {field("ak", "AccessKey ID", "password", !o)}
            {field("sk", "AccessKey Secret", "password", !o)}
            {field("trafficLimit", "流量总余量提醒（GB）", "number", true)}
            {field("storageLimit", "存储预估余量提醒（GB）", "number", true)}
            {f.feedback && <p className="red">{f.feedback}</p>}
            <small>确认时先验证连接。验证失败保留原有数据。</small>
            {o?.linked && (
              <button
                type="button"
                onClick={() =>
                  confirm("断开同步并移除凭据？") && run({ op: "ossPause" })
                }
              >
                断开同步并移除凭据
              </button>
            )}
          </>
        ) : op === "import" ? (
          <>
            {field(
              "asset",
              "AI 服务",
              ai.filter((r) => !membership(r)),
              true,
            )}
            {field("remaining", "剩余额度", "number", true)}
          </>
        ) : op === "recovery" ? (
          <>
            <p>请离线保存。丢失验证器时可替代动态码使用一次。</p>
            <code>{f.recovery}</code>
          </>
        ) : op === "token" ? (
          <>
            <p>请保存在目标服务器，供 Agent 上报时使用。</p>
            <code>{f.token}</code>
            <button type="button" onClick={() => copy(f.token)}>
              复制
            </button>
          </>
        ) : op === "settings" ? (
          <>
            {field("days", "到期前提醒天数", "text", false, "30,15,7,3,1,0")}
            {field("bot", "Telegram Bot Token", "password", false, "留空保留")}
            {field("chat", "Chat ID")}
            {field("host", "SMTP 主机")}
            {field("port", "SMTP 端口", ["465", "587"])}
            {field("mail", "发件邮箱", "email")}
            {field("password", "SMTP 授权码", "password", false, "留空保留")}
            {field("to", "收件邮箱", "email")}
          </>
        ) : op === "renew" ? (
          <>
            {field("date", "新到期日", "date", true)}
            {field("price", "实付金额", "number", true)}
          </>
        ) : op === "save" || op === "secret" ? (
          <>
            {op === "save" &&
              !f.id &&
              field("kind", "类型", [...types, "监控", "费用"], true)}
            {field("name", "名称", "text", true)}
            {op === "secret" ? (
              <>
                {field(
                  "category",
                  "凭据类型",
                  ["登录账号", "SSH 密钥", "API Key", "安全笔记"],
                  true,
                )}
                {field("account", "账号")}
                {field("url", "主机或网址")}
                {field("secret", "密码或密钥", "textarea", true)}
                <button
                  type="button"
                  onClick={() =>
                    F({ ...f, secret: crypto.randomUUID().replaceAll("-", "") })
                  }
                >
                  生成随机密码
                </button>
                {field("asset", "关联资产", assets)}
              </>
            ) : f.kind === "监控" ? (
              field("url", "检测地址 · HTTPS", "url", true, "https://")
            ) : (
              <>
                {f.kind === "费用" ? (
                  <>
                    {field("date", "交易日期", "date", true)}
                    {field(
                      "category",
                      "类型",
                      ["购买", "充值", "续费", "消耗"],
                      true,
                    )}
                  </>
                ) : (
                  <>
                    {field(
                      "category",
                      "分类或服务商",
                      f.kind === "AI 服务"
                        ? ["会员订阅", "编程工具", "官方 API", "API 中转"]
                        : "text",
                    )}
                    {field("account", "所属账号")}
                    {field("expiry", "到期日", "date")}
                    {field("auto", "自动续费", ["开启", "关闭", "未知"])}
                    {membership(f) ? (
                      field("url", "管理地址", "url")
                    ) : (
                      <>
                        <div className="pair">
                          {field("remaining", "剩余额度", "number")}
                          {field("total", "总额度", "number")}
                          {field("unit", "单位")}
                          {field("threshold", "低于或等于时提醒", "number")}
                        </div>
                        {field("reset", "额度重置时间", "datetime-local")}
                        {f.kind === "AI 服务" && (
                          <details open={!!f.week}>
                            <summary>每周额度</summary>
                            {field("week", "本周剩余百分比", "number")}
                            {field(
                              "weekReset",
                              "本周重置时间",
                              "datetime-local",
                            )}
                          </details>
                        )}
                        {f.kind === "服务器" && (
                          <>
                            {field("ip", "IP 或主机名")}
                            {field("spec", "规格及地域")}
                          </>
                        )}
                        <details open={!!f.path}>
                          <summary>管理地址与自动同步</summary>
                          {field(
                            "url",
                            "控制台或查询地址",
                            "url",
                            !!f.path,
                            "https://",
                          )}
                          {field(
                            "path",
                            "JSON 数值路径 · 填写后每 15 分钟同步",
                            "text",
                            false,
                            "data.balance",
                          )}
                          {field("scale", "余额换算乘数", "number", false, "1")}
                          {field(
                            "secret",
                            "Bearer Token",
                            "password",
                            false,
                            "留空保留，换地址后需重填",
                          )}
                        </details>
                      </>
                    )}
                  </>
                )}
                <div className="pair">
                  {field(
                    "price",
                    f.kind === "费用" ? "实付金额" : "续费价格",
                    "number",
                    f.kind === "费用",
                  )}
                  {field("currency", "币种", ["CNY", "USD", "HKD"], true)}
                </div>
              </>
            )}
            {field("notes", "备注", "textarea")}
            {f.id && f.kind === "服务器" && (
              <button
                type="button"
                onClick={() =>
                  confirm("旧令牌将失效，确定轮换？") &&
                  run({ op: "rotate", id: f.id })
                }
              >
                轮换 Agent 令牌
              </button>
            )}
            {f.id && types.includes(f.kind) && (
              <button
                type="button"
                onClick={() => F({ op: "renew", row: f, price: f.price })}
              >
                登记续费并记账
              </button>
            )}
          </>
        ) : (
          <>
            {data.initial && <p>首次登录，请设置至少 12 位的新密码。</p>}
            {f.qr && (
              <>
                <img className="qr" src={f.qr} />
                <code>{f.seed}</code>
              </>
            )}
            {field(
              "password",
              op === "unlock" ? "独立主密码（至少 12 位）" : "当前登录密码",
              "password",
              true,
            )}
            {op === "unlock" &&
              !data.vault &&
              field("repeat", "再次输入主密码", "password", true)}
            {op === "password" && field("next", "新密码", "password", true)}
            {(op === "bind" || (data.otp && op !== "unlock")) &&
              field("code", "Authenticator 动态码", "text", true)}
          </>
        )}
        <footer>
          {f.id && (
            <button
              type="button"
              className="red"
              onClick={() =>
                confirm("确定永久删除这条记录？") &&
                run({ op: op === "secret" ? "forget" : "delete", row: f })
              }
            >
              <Trash2 />
              删除
            </button>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "处理中…" : op === "token" ? "完成" : "确认"}
          </button>
        </footer>
      </form>
    </div>
  );
  const nav = (i) => {
    const Icon = icons[i];
    return (
      <button key={i} className={p === i ? "active" : ""} onClick={() => go(i)}>
        <Icon />
        {pages[i]}
      </button>
    );
  };
  return (
    <>
      {toast}
      {dialog}
      {menu && <div className="overlay" onClick={() => U(false)} />}
      <aside className={menu ? "open" : ""}>
        <Logo />
        {pages.map((_, i) => nav(i))}
      </aside>
      <main>
        <header>
          <button className="mobile icon" onClick={() => U(true)}>
            <Menu />
          </button>
          <div className="input">
            <Search />
            <input
              id="search"
              placeholder="搜索资产、服务…"
              value={q}
              onChange={(e) => Q(e.target.value)}
            />
            <kbd>Ctrl K</kbd>
          </div>
          <button className="icon bell" onClick={() => go(7)}>
            <Bell />
            {!!alerts.length && <i />}
          </button>
          <button className="avatar" onClick={() => go(8)}>
            K
          </button>
        </header>
        <article>
          <div className="heading">
            <h1>{q ? "搜索结果" : p === 0 ? "综合概览" : pages[p]}</h1>
            {!q && (
              <div className="row">
                {[2, 3].includes(p) && sync}
                {[0, 1, 2, 3, 5].includes(p) &&
                  add(
                    p === 2
                      ? "AI 服务"
                      : p === 3 && tab === "服务可用性"
                        ? "监控"
                        : p === 5
                          ? "费用"
                          : "服务器",
                  )}
                {p === 4 && data.items && (
                  <>
                    <button onClick={() => run({ op: "lock" })}>锁定</button>
                    <button
                      className="primary"
                      onClick={() => F({ op: "secret" })}
                    >
                      新建凭据
                    </button>
                  </>
                )}
                {p === 7 && (
                  <button onClick={() => run({ op: "clear" })}>清空提醒</button>
                )}
              </div>
            )}
          </div>
          {q ? (
            <section>
              {list(
                assets.filter((r) =>
                  [r.name, r.account, r.kind, r.category]
                    .join(" ")
                    .toLowerCase()
                    .includes(q.toLowerCase()),
                ),
              )}
            </section>
          ) : (
            panel()
          )}
        </article>
      </main>
      <nav>{[0, 1, 2, 3, 8].map(nav)}</nav>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
