# Kanban

单管理员数字资产看板。React + TypeScript 前端、FastAPI 单进程服务、PostgreSQL、Caddy 和独立的 Linux Agent。域名为 https://kanban.zhipinerp.com 。

## 使用

- 首次使用 admin 和随机初始密码，登录后强制设置新密码。系统设置中绑定 Authenticator，离线保存一次性恢复码。新登录会注销旧会话。容器重启需重新登录。
- 在资产管理添加服务器、域名或 AI 订阅。续费日历按北京时间显示日期。在编辑窗口登记续费时会写入费用流水。按币种独立统计，充值后产生的消耗不重复计费。
- 默认在到期前 30、15、7、3、1 天和当天提醒。系统设置中配置天数、Telegram 或 SMTP，再发送测试。未配置时仅站内提醒。每 30 秒检查一次，事件按状态变化去重。单机故障时本机无法发送离线通知。
- AI 余额支持手动填写或通过公网 HTTPS GET 同步。填写 URL、可选 Bearer Token、JSON 路径（如 data.balance）和换算乘数。按服务商的余额单位配置，每 15 分钟拉取。不会跟随跳转。失败时保留旧值。HTTPS 可用性监控约每分钟一次，统计最近 48 次，2xx 和 3xx 视为可达。
- Chromium 浏览器可通过扩展开发者模式加载 connector 目录。选中网页中表示剩余额度的纯数字或百分数，右键导入，登录后选择对应服务并确认。扩展不读取 Cookie，不在后台自动抓取。
- 保险箱使用独立主密码，服务端 scrypt 派生密钥并用 Fernet 加密。退出保险箱页面会请求锁定，解锁或写入后 5 分钟失效。无法找回主密码。密钥在解锁期间由服务进程持有。后台同步凭据使用独立的 APP_KEY。请勿将备份和密钥放在同一公开位置。未做独立安全审计。

## 构建与验证

使用 Node 20.19+、Python 3.12 和 Go 1.22+。

```sh
python3 -m venv ~/.venvs/kanban
source ~/.venvs/kanban/bin/activate
pip install -r requirements.txt
npm ci
npx playwright install chromium
npm test
CGO_ENABLED=0 go build -o /tmp/kanban-agent agent/main.go
```

测试启动本机 HTTPS 服务，使用独立 SQLite 数据库。生产必须保持单个 Uvicorn worker，调度器和会话在进程内，数据以加密记录存入 PostgreSQL。

## 部署与备份

首次部署需在服务器安装 Docker Compose，创建权限 700 的 /opt/kanban 目录，在该目录运行 ops/bootstrap.sh 生成 .env。保存初始密码后从本机执行 ./deploy.sh（要求配置 SSH 别名 kanban）。首次启动成功后从 .env 删除 INITIAL_PASSWORD 一行，保留 DB_PASSWORD 和 APP_KEY。再次执行 ./deploy.sh 更新应用。切勿对已有数据库重新生成密钥。

生产环境每日服务器时间 03:17 执行 ops/backup.sh，生成 /opt/kanban/backups 下的 pg_dump 归档，保留约 14 天。备份为同机副本，应另行保管异地副本和 .env。恢复时先在空白 PostgreSQL 库运行 pg_restore --no-owner -d 库名 备份文件，指定原 APP_KEY，验证数据后切换。不要直接覆盖在线库。

## 接入 Linux 主机

添加服务器时保存一次性显示的令牌。已有资产可在编辑页轮换令牌。按目标架构构建 Agent，安装到 /usr/local/bin/kanban-agent，把 agent/kanban-agent.service 放入 /etc/systemd/system/。创建仅 root 可读的 /etc/kanban-agent.env，内容为 KANBAN_TOKEN=令牌。执行 systemctl daemon-reload 和 systemctl enable --now kanban-agent。

Agent 每 15 秒上报主机 CPU、内存、根分区、网络速率，在线阈值为 90 秒。保留最近 120 个采样点。可由 root 每分钟运行 ops/containers.sh 写出 Docker 名称与状态，避免给 Agent 分配 Docker socket 权限。ops/enroll.py 仅供全新空库首次登记本机，标准部署无需运行。

## 当前范围

尚无云厂商资源清单自动发现、各家个人订阅专用自动采集、DNS/TCP 监控、长期指标聚合或多用户管理。浏览器连接器是手动导入辅助工具。通知需用户提供相应平台的有效凭据。

## 阿里云 OSS 只读监控

在「资产管理 → 阿里云 OSS → 配置同步」填写独立 RAM 用户的 AccessKey。界面提供按 Bucket 生成的只读策略。需要 oss:GetBucketStat（指定上海 Bucket）和 bss:DescribeInstances（费用中心查询，资源范围 *）。不要使用主账号密钥。AK 和 Secret 由服务端加密保存，配置前先验证两项查询，断开后移除凭据、保留快照。

- 一个阿里云账号、一个上海 Bucket。通过官方 SDK 每 15 分钟分页读取资源包实例，按 ID 去重、北京时间起止时刻筛选有效包。仅统计 OSS 中国大陆下行流量包与标准存储包。
- 下行总余量为各有效流量包的剩余额度之和，标准存储预估余量为有效包总容量减去该 Bucket 标准存储用量，最低为 0。共享抵扣、其他 Bucket 和统计延迟都会造成差异。
- 默认在流量余量不高于 10 GB、存储预估余量不高于 50 GB 时提醒，可独立调整。各包按现有到期规则提醒。连接异常时保留上次快照，显示同步失败。
- 运行 python -m unittest discover -s tests 验证单位换算、有效期、资源分组和模拟 SDK 响应。

OSS 统计优先直连上海。可勾选仅在网络超时时通过已开通的传输加速端点重试一次 GetBucketStat，可能产生阿里云加速费用。鉴权错误不触发重试。费用中心查询始终走原端点。操作日志只记录脱敏后的错误分类。
