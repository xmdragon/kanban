import React from "react";
import { Cloud, RefreshCw, Settings } from "lucide-react";
export function OssPanel({
  info: o,
  configure,
  refresh,
  busy,
  compact = false,
  open = null,
}: any) {
  if (!o)
    return (
      <section>
        <h3>阿里云 OSS</h3>
        <button onClick={configure}>配置只读同步</button>
      </section>
    );
  const stamp = (t) =>
    new Date(t * 1000).toLocaleString("zh-CN", { timeZone: "Asia/Shanghai" });
  const metric = (key, title) => {
    const g = o[key],
      low = g.left <= o[key + "Limit"],
      pct = g.total ? Math.min(100, (g.left / g.total) * 100) : 0;
    return (
      <div className="card">
        <small>
          {title} · {g.count} 个有效包
        </small>
        <b className={low ? "red" : ""}>
          {g.left} GB <small>/ {g.total} GB</small>
        </b>
        <div className="bar">
          <i
            style={{
              width: pct + "%",
              background: low
                ? "var(--red)"
                : key === "storage"
                  ? "var(--green)"
                  : "var(--accent)",
            }}
          />
        </div>
        <small>
          {key === "storage"
            ? "每小时抵扣 · 单 Bucket 估算"
            : "自然月重置 · 有效包余量相加"}
        </small>
      </div>
    );
  };
  return (
    <section className="oss">
      <h3>
        <Cloud />
        阿里云 OSS{" "}
        {compact ? (
          <button className="link" onClick={open}>
            资源包明细 →
          </button>
        ) : (
          <button onClick={configure}>
            <Settings />
            配置同步
          </button>
        )}
      </h3>
      <div className="row">
        <small>
          {o.account} · {o.bucket} · 上海
        </small>
        <small className={o.linked && !o.error ? "green" : "amber"}>
          {o.linked ? "每 15 分钟同步" : "快照 · 未连接 API"} ·{" "}
          {o.route && o.route + " · "}
          {stamp(o.checked)} 北京时间
        </small>
        {!compact && o.linked && (
          <button disabled={busy} onClick={refresh}>
            <RefreshCw />
            立即同步
          </button>
        )}
      </div>
      {o.error && <p className="red">{o.error}，显示上次成功数据</p>}
      <div className="cards">
        {metric("traffic", "下行流量总余量")}
        {metric("storage", "标准存储预估余量")}
        <div className="card">
          <small>Bucket 已用容量</small>
          <b>{+o.used.toFixed(3)} GB</b>
          <small>标准存储 {+o.standard.toFixed(3)} GB</small>
          <small>
            {o.objects != null
              ? o.objects.toLocaleString() + " 个对象"
              : "控制台用量快照"}
          </small>
        </div>
      </div>
      {!compact && (
        <>
          <h3>中国大陆资源包</h3>
          {o.packs.map((x) => (
            <div className="entry" key={x.id}>
              <span className="grow">
                <b>{x.kind === "traffic" ? "下行流量包" : "标准存储包"}</b>
                <small>{x.id}</small>
              </span>
              <span>
                {x.kind === "traffic"
                  ? x.left + " / " + x.total + " GB"
                  : x.total + " GB · 按小时抵扣"}
                <small className={x.active ? "green" : "muted"}>
                  {x.active ? "生效中" : "未计入"} · {x.expiry} 到期
                </small>
              </span>
            </div>
          ))}
          <small>
            失效时间按北京时间判断。容量统计可能延迟，预估余量仅按本 Bucket
            标准存储计算，不代表实际账单。
            {o.statTime ? "统计时间 " + stamp(o.statTime) : ""}
          </small>
        </>
      )}
    </section>
  );
}
