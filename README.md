# 实战：旅游智能客服（电商小二全功能横向换域）

把已完成项目「电商小二」（`day01`–`day11`，客服服务 + AI 服务 + 电商业务服务 + 两个前端）
完整迁移到 **旅游行业**，保持原项目的全部能力，只换业务域。

## 零、这个目录是什么

这是一个**干净源码副本**（2.4 MB），参照课程仓库 `2019hzk/sz260716` 的组织方式收束：

- 根目录只放文档与配置（`.gitignore`、`README.md`、`使用手册.md`）
- 每个服务自包含（自带 `pyproject.toml` + `uv.lock`，可独立 `uv sync`）
- 前端各自带 `package.json` + `package-lock.json`
- **不包含** `.venv`、`node_modules`、`dist`、`__pycache__`、`logs` 等产物
- 每个服务都提供 `.env.example`（脱敏模板）

每个 `.env` 已随包提供（含真实 Key，方便你直接用），`.gitignore` 已把它排除在版本控制之外。

**首次使用**（缺少 `.venv` / `node_modules` 时）：

```powershell
# 三个后端（用 lock 精确重建）
cd biz-data;           uv sync --frozen; cd ..
cd customer-service;   uv sync --frozen; cd ..
cd ai-service;         uv sync --frozen; cd ..

# 两个前端
cd frontend\user-frontend;  npm ci; cd ..\..
cd frontend\admin-frontend; npm ci; cd ..\..
```

然后按 `使用手册.md` 初始化数据库、启动服务。

> 三个 `uv.lock` 已校验与 `pyproject.toml` 一致（`uv lock --check` 通过），可直接 `--frozen` 安装。

## 零之二、从头复现（换机器 / 空数据库）

```powershell
# 1. 依赖（缺 .venv / node_modules 时）
cd biz-data;           uv sync --frozen; cd ..
cd customer-service;   uv sync --frozen; cd ..
cd ai-service;         uv sync --frozen; cd ..
cd frontend\user-frontend;  npm ci; cd ..\..
cd frontend\admin-frontend; npm ci; cd ..\..

# 2. 一键初始化数据库（建库 + 建表 + 造数）
powershell -ExecutionPolicy Bypass -File scripts\init_project.ps1

# 3. 启动
powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1 -WithFrontend

# 4. 上传知识库（需要 ai-service 已启动）
cd knowledge
uv run --no-project --with pyjwt python upload_knowledge.py

# 5. 体检
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

`init_project.ps1` 做了四件事，都带前置校验：

| 步骤 | 内容 | 说明 |
|---|---|---|
| 1 | 定位 `mysql.exe` | 先查 PATH，再查 `MySQL80` 服务的安装目录 |
| 2 | PostgreSQL 建库 | **补上的缺口**：两个服务只建表不建库，脚本会确保 `customer_service`、`ai_customer_service` 存在 |
| 3 | PostgreSQL 建表 | `customer-service` 5 表、`ai-service` 3 表（会先 DROP） |
| 4 | MySQL 建库 + 导入 + 造数 | 执行 `sql/travel.sql`（43 表）后跑 `generate --profile smoke`；加 `-SkipData` 可跳过造数 |

> ⚠️ 该脚本会 **DROP 并重建** 两个 PG 库的表和 MySQL 的业务库，只在初始化时使用。

**复现验证记录**（2026-12-07 实测，使用独立测试库与 8100/8101/8111 端口，未影响正式数据）：

- `uv sync --frozen` × 3：成功（3.8s / 20.2s / 16.0s）
- `npm ci` × 2：成功（10.6s / 11.1s）
- MySQL 测试库：43 表 + 造数验收全过
- PostgreSQL 测试库：`customer_repro` 5 表、`ai_repro` 3 表
- 三服务新端口启动 → 登录 → 发消息 → AI 返回真实酒店数据（含"泳池"匹配）

**唯一的硬前提**：`ai-service/.env` 里的 LLM Key 必须有效（DeepSeek 主模型；GLM 备用/护栏），这是外部服务，无法本地复现。

## 一、架构与端口

| 进程 | 端口 | 技术栈 | 对应原项目 |
|---|---|---|---|
| `biz-data` | 8001 | FastAPI + MySQL 8 | 电商业务服务（`ecommerce-service`） |
| `customer-service` | 8000 | FastAPI + PostgreSQL + Redis + WebSocket | 同名服务，未改业务逻辑 |
| `ai-service` | 8002 | FastAPI + LangChain + PostgreSQL | 同名服务，工具/技能/校验全部换域 |
| `user-frontend` | 5173 | Vue 3 + Vite | `user-frontend` |
| `admin-frontend` | 5174 | Vue 3 + Vite | `admin-frontend` |

调用链：`前端 → customer-service(轮次调度) → ai-service(Agent) → biz-data(业务数据)`
推送链：`realtime_events 表 → RealtimeWorker → Redis 通道 → WebSocket → 前端`

## 二、环境依赖

> 下面「地址」列是**开发时的示例环境**，你需要换成自己的：所有连接信息都写在各自的 `.env` 里，代码里没有硬编码任何地址。

| 组件 | 示例地址 | 说明 |
|---|---|---|
| MySQL 8 | `127.0.0.1:3306`，`root/<你的密码>` | 库 `travel`（43 张表，600 订单 / 78 产品） |
| PostgreSQL | `127.0.0.1:5432`，`customer_service/customer_service` | 库 `customer_service`、`ai_customer_service` |
| Redis | `127.0.0.1:6379` | 实时推送通道（必需，非可选） |
| 主模型 | DeepSeek `deepseek-chat` | 生成回复 |
| 备用模型 / 护栏 | 智谱 GLM `glm-4-flash` | 主备切换 + 前置分诊 + 语义护栏 |

**你需要自己准备**：MySQL 8、PostgreSQL 16（含 `pgvector` 镜像亦可）、Redis 7。三者可以全装在本机，也可以像原作者那样放在同一台虚拟机里，只要 `.env` 指向对即可。

原作者的环境是：MySQL 装 Windows 本机、PostgreSQL 与 Redis 装在 VMware 虚拟机（`192.168.10.100`）。`scripts\precheck.ps1` 会**从 `.env` 读取地址**去做连通性检查，所以在你的机器上同样适用。

### 配置 `.env`（必需，仓库里只有模板）

```powershell
copy biz-data\.env.example biz-data\.env
copy customer-service\.env.example customer-service\.env
copy ai-service\.env.example ai-service\.env
copy frontend\user-frontend\.env.example frontend\user-frontend\.env
copy frontend\admin-frontend\.env.example frontend\admin-frontend\.env
```

然后至少修改这几项：`biz-data\.env` 的 `DB_PASSWORD`；`customer-service\.env` 的 `DATABASE_URL`、`REDIS_URL`；`ai-service\.env` 的 `DATABASE_URL`、`LLM_API_KEY`（必填）、`LLM_FALLBACK_API_KEY`（可选，不填则无语义护栏）。

## 三、快速开始

```powershell
# 1. 起 MySQL（首次）
cd biz-data; uv sync
mysql -uroot -p123456 -e "CREATE DATABASE travel CHARACTER SET utf8mb4"
mysql -uroot -p123456 travel < sql/travel.sql
uv run -m generate.main --profile smoke     # 造数（约 1 分钟）

# 2. 建 PG 表（首次，会 drop 重建）
cd ..\customer-service; uv sync; uv run python -m atguigu.infrastructure.db
cd ..\ai-service;       uv sync; uv run python -m atguigu.infrastructure.db

# 3. 一键起三个后端（三个窗口）
cd ..
powershell -ExecutionPolicy Bypass -File scripts\start_all.ps1

# 4. 起两个前端
cd frontend\user-frontend;  npm install; npm run dev    # http://127.0.0.1:5173
cd ..\admin-frontend;       npm install; npm run dev    # http://127.0.0.1:5174

# 5. 体检
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

前端登录：用户端下拉选择体验账号（`1` 钱宇洁 等）；管理端账号填 `staff_1`（客服）或 `admin_1`（管理员）。

## 四、验证脚本（均在 `ai-service` 目录执行）

| 脚本 | 覆盖内容 |
|---|---|
| `uv run python -m atguigu.test.offline_business_check` | 工具层/防腐层（不消耗 LLM） |
| `uv run python -m atguigu.test.e2e_check` | 7 个 Agent 用例：搜索、班次、产品、订单、知识库、退款、取消 |
| `uv run python -m atguigu.test.full_chain_check` | 客服轮次调度全链路 |
| `uv run python -m atguigu.test.realtime_ws_check` | WebSocket 实时推送（Redis 链路） |
| `uv run python -m atguigu.test.legacy_feature_check` | 对象消息 + 人工转接工单全流程 |

## 五、功能对照表（对齐原项目 67 个文件）

### 5.1 客服服务（21 个文件，全部保留，零业务改动）

| 能力 | 状态 | 说明 |
|---|---|---|
| 会话模式机 AI/QUEUED/HUMAN/CLOSED + 30 分钟空闲关闭 | ✅ | 原样 |
| 消息接入（text / object） | ✅ | 实测文本+订单对象合并成一轮，AI 正确读取 `orderId` |
| 轮次状态机 COLLECTING/RUNNING/COMPLETED/SUPERSEDED/FAILED | ✅ | 原样，800ms 防抖 |
| 用户插话（SUPERSEDED）与失败重试 | ✅ | 原样 |
| 三角色鉴权 user/staff/admin | ✅ | 新增登录接口签发对应角色 |
| JWT 24 小时有效期 + 过期转 401 | ✅ | 对齐原电商服务的 `exp` 策略 |
| 人工工单 WAITING/ACTIVE/RESOLVE | ✅ | 实测接单→回复→关闭→回 AI |
| 实时推送（Redis 发布 / WS 订阅） | ✅ | **修复**：原代码硬编码旧 IP，已改配置化 |
| 监控指标接口 | ✅ | 原样 |

### 5.2 AI 服务（31 个文件，全部保留，规则层换域）

| 能力 | 状态 | 说明 |
|---|---|---|
| Agent 组装、结构化输出 4 类型 | ✅ | 原样 |
| 技能渐进披露（5 个领域） | ✅ | 产品/订单/退款/会员/政策 |
| 工具执行器（统一 ToolResult + 入库） | ✅ | 新增防腐层适配旅游裸数据 |
| 事实校验（编号/数值/状态） | ✅ | 正则与状态码换成旅游枚举 |
| 写操作校验（白名单+订单确认+状态许可） | ✅ | 支持订单号/订单 ID 双匹配 |
| 纠错重试 2 次 | ✅ | 原样 |
| 知识库上传/列表/检索 | ✅ | 入库《旅游平台服务规则》PDF（8 章） |
| **双模型协同**：前置分诊 | ✅ | 原方案 TypeSafe Jev 保留；无 Key 时用 **GLM** 等价实现 |
| **双模型协同**：语义护栏 | ✅ | 同上；并加关键词预筛降低误判 |
| **主备模型切换** | ✅ | DeepSeek 主 / GLM 备（`ModelFallbackMiddleware`） |
| 监控 trace / tool_call / metrics | ✅ | 原样 |

### 5.3 业务服务（电商 → 旅游）

| 原电商能力 | 旅游实现 | 状态 |
|---|---|---|
| `/products?query=` 关键词搜索 | `/products/search`（含中文设施别名：泳池→pool） | ✅ |
| `/products/{id}` + 库存 | `/hotels/{id}`、`/scenic-spots/{id}` + 房型/票种 | ✅ |
| `/orders`、`/orders/{id}` | 同名（且支持状态/类型/时间筛选与分页） | ✅ |
| `/orders/{id}/logistics` | 无物流；由订单详情中的行程信息覆盖 | ⚠️ 业务差异 |
| `/orders/{id}/cancel` | 同名 | ✅ |
| `/orders/{id}/address` | 无地址概念；改为「申请退款」 | ⚠️ 业务差异 |
| `/orders/{id}/after-sales` | `/orders/{id}/items/{itemId}/refund-requests` | ✅ |
| `/auth/demo-token` | `customer-service /api/v1/auth/login`（校验业务用户真实存在） | ✅ 等价 |
| `/demo/users` | `/demo/users` | ✅ |
| `/admin/summary` | `/admin/summary` | ✅ |
| 写接口幂等（Idempotency-Key） | 旅游 API 无；Agent 不直接调写接口，不影响 | ⚠️ 差异 |

### 5.4 前端两页（全部迁移）

| 能力 | 用户端 5173 | 管理端 5174 |
|---|---|---|
| 登录 | ✅ 下拉体验账号 | ✅ staff/admin 账号 |
| 对话/历史/实时 | ✅ 含选项卡、页面动作、Markdown | — |
| 产品/订单/详情 | ✅ 酒店景区、行程、退款记录 | — |
| 写操作 | ✅ 取消订单、申请退款 | — |
| 工单处理 | — | ✅ 列表/接单/回复/关闭 |
| 监控与知识库 | — | ✅ traces/指标/PDF 上传 |

## 六、本次改造清单（相对原项目）

### 业务侧（biz-data）

| 文件 | 改造 |
|---|---|
| `app/routers/areas.py` | **新增** 地区查询（酒店/景区接口强制要 `areaId`） |
| `app/routers/search.py` | **新增** 关键词搜索 + 中文设施别名映射 |
| `app/routers/demo.py` | **新增** 体验账号列表 |
| `app/routers/ops.py` | **新增** 运维汇总（对齐原 `/admin/summary`） |
| `app/main.py` | 注册上述路由 |
| `.env` | `APP_PORT=8001`、MySQL 口令 |

### 客服侧（customer-service）

| 文件 | 改造 |
|---|---|
| `app/routers/auth.py` | **新增** 登录（业务库校验 + 角色签发） |
| `app/services/auth.py` | JWT 加 24h `exp`；解码失败转 401 |
| `common/settings.py` | 新增 `business_service_url`、`redis_url` |
| `infrastructure/redis_client.py` | 地址配置化（**修复推送链路**） |
| `infrastructure/db.py` | `AsyncGenerator[AsyncSession, None]`（Python 3.12） |
| `.env` | PG/Redis/业务服务地址、JWT、超时参数 |

### AI 侧（ai-service）

| 文件 | 改造 |
|---|---|
| `infrastructure/client.py` | 重写为 `BusinessClient`：`X-User-Id` 鉴权 + 响应防腐层 |
| `agent/harness/tools/definitions.py` | 12 个工具（含搜索、班次、退款、会员） |
| `agent/harness/tools/catelog.py` | 工具目录 |
| `agent/harness/rule/skill.py` | 5 个旅游领域技能包 |
| `agent/harness/rule/action.py` | 取消订单 / 申请退款 / 查看旅客 |
| `agent/llm/prompt.py` | 旅游提示词 + 注入当前日期 + 只读措辞约束 |
| `agent/llm/output.py` | 订单语义 |
| `agent/harness/run/context.py` | `AgentRunContext.user_id` |
| `agent/harness/run/execute.py` | 传 `user_id`；Jev/GLM 双路径前置分诊 |
| `agent/agent.py` | 备用模型条件挂载 |
| `agent/harness/validator/llm_guard.py` | **新增** GLM 分诊与语义护栏（Jev 等价实现） |
| `agent/harness/validator/answer.py` | 订单号正则、金额单位、状态映射 |
| `agent/harness/validator/action.py` | 订单号/ID 双匹配、状态许可 |
| `agent/harness/validator/validator.py` | 澄清卡、兜底文案、护栏双路径 |
| `common/settings.py` | 业务服务地址、GLM 备用、`jev_enabled`/`fallback_enabled` |
| `infrastructure/db.py` | `AsyncGenerator` 修复 |

## 七、五个真实踩坑（面试可讲）

1. **配置静默失效**：原 `.env.example` 写 `AI_DATABASE_URL`，但 `Settings` 字段是 `database_url` —— pydantic-settings 只读 `DATABASE_URL`，改了也不生效且不报错。
2. **响应契约不一致**：`ToolExecutor` 强校验 `{success, code, message, data}`；原电商服务自带该结构，旅游 API 返回裸数据，不加防腐层会**静默变成"查不到数据"**。
3. **鉴权异构**：客服侧 JWT，业务侧 `X-User-Id`；解法是登录接口校验业务用户后签发 JWT，AI 侧适配层再转请求头。
4. **Redis 是主链路**：`RealtimeWorker` 发布 / WebSocket 订阅，地址硬编码旧 IP 会让推送无声失效（事件一直不标记已发布）。
5. **LLM-as-judge 会误判**：GLM 把"请点击按钮前往取消"判成"声称已执行"。解法是关键词预筛（只把"已为您/已提交"这类完成式措辞送审）+ 提示词给出正反例。
6. **业务服务缺 CORS**：原电商服务自带 `CORSMiddleware`，`travel-data` 没有。前端在 5173 调 8001 会被浏览器拦截，表现是 `Failed to fetch`（聊天能通是因为客服服务有 CORS，容易误判为服务挂了）。已给 `biz-data` 补齐 5173/5174 白名单。
7. **PowerShell 读 UTF-8 的 `.env` 会丢行**：`.env` 里有中文注释时，`Get-Content` 默认按 ANSI 解码，中文字节会吞掉后面的换行，导致 `REDIS_URL` 被当成注释的一部分而读不到（表现是 Redis 检查被跳过、推送静默失效）。脚本里必须写 `Get-Content -Encoding UTF8`。
8. **PowerShell 5.1 执行含中文的 `.ps1`**：脚本若为 UTF-8 无 BOM 且含中文，会解析报错（`Unexpected token`）。本仓库的脚本已加 BOM，自己改脚本时注意保持。

## 八、与原项目的差异（如实说明）

| 项 | 说明 |
|---|---|
| 语义护栏/前置分诊的模型 | 原项目用 TypeSafe Jev；本项目在无 TypeSafe Key 时用 GLM 等价实现，Jev 代码路径保留（配 `.env` 即切换） |
| 物流查询 | 旅游业务无物流，等价信息由订单详情（行程/出行人）覆盖 |
| 修改地址 | 旅游业务无收货地址，等价操作为「申请退款」 |
| 写接口幂等 | 原电商服务有 `Idempotency-Key`；旅游 API 无。Agent 只做页面动作引导、不直接调写接口，故无影响 |

## 九、目录说明

```
电商小二旅游项目实战/          # 仓库根目录
├─ biz-data/           旅游业务数据服务（+ areas/search/demo/ops 四个新接口）
├─ customer-service/   客服服务（+ 登录、Redis 配置化、JWT 24h）
├─ ai-service/         AI 服务（工具/技能/校验换域 + GLM 双模型协同）
├─ frontend/
│  ├─ user-frontend/   用户端（5173）
│  └─ admin-frontend/  管理端（5174）
├─ knowledge/          平台规则 PDF 生成与入库脚本
└─ scripts/            precheck / init_project / start_all / stop_all / verify
```
