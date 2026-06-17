# 智能充电桩调度计费系统

本项目是软件工程课程大作业“智能充电桩调度计费系统实现”的前后端实现。系统面向电动车充电站场景，支持车主提交充电请求、排队调度、自动开始充电、分时计费、账单查询、充电桩管理、故障上报与恢复、统计报表等功能。

## 项目结构

```text
.
├── charging-system-backend/      # FastAPI 后端
│   ├── app/
│   │   ├── api/                  # 接口路由层
│   │   ├── models/               # 领域模型
│   │   ├── repositories/          # JSON 持久化仓储
│   │   ├── schemas/              # DTO / 请求响应模型
│   │   └── services/             # 业务逻辑层
│   ├── data/                     # 默认演示数据（users/billing/runtime/station 四个 JSON）
│   ├── docs/apifox.md            # Apifox 联调说明
│   └── tests/                    # pytest 自动化测试
├── charging-system-frontend/     # Vue 3 + Vite 前端
│   ├── src/
│   └── tests/e2e/                # Playwright E2E 测试
├── 接口文档.md                    # 后端接口说明
├── 测试说明.md                    # 自动化测试说明
├── start-all.ps1                 # 一键启动脚本
└── stop-all.ps1                  # 一键停止脚本
```

## 技术栈

- 后端：Python、FastAPI、Pydantic、pytest。
- 前端：Vue 3、Vite、Playwright。
- 数据存储：本地 JSON 文件，默认拆分为 `users.json`、`billing.json`、`runtime.json`、`station.json`。
- 接口文档：FastAPI OpenAPI，可导入 Apifox。

## 默认验收参数

系统默认参数已按验收用例配置：

- 快充桩：`F01`、`F02`，功率 `30` 度/小时。
- 慢充桩：`S01`、`S02`、`S03`，功率 `10` 度/小时。
- 桩前队列容量：每个充电桩 `3` 辆。
- 等候区容量：`10` 辆。
- 电价：峰时 `1.0` 元/度，平时 `0.7` 元/度，谷时 `0.4` 元/度。
- 服务费：快充、慢充均为 `0.8` 元/度。
- 时间比例：验收用例 `1:10`，即实际 30 秒对应模拟 5 分钟。
- 预置验收车辆：`V1` 到 `V30`，电池容量 `120`。
- 兼容验收表输入：`F` 表示快充，`T` 表示慢充；`F1` 会映射到 `F01`，`T1` 会映射到 `S01`。

## 快速启动

推荐直接使用根目录脚本：

```powershell
.\start-all.ps1
```

启动成功后访问：

- 前端页面：`http://127.0.0.1:5173`
- 后端接口：`http://127.0.0.1:8000`
- OpenAPI：`http://127.0.0.1:8000/openapi.json`

停止服务：

```powershell
.\stop-all.ps1
```

## 后端运行

```powershell
cd charging-system-backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

重置演示数据：

```http
POST http://127.0.0.1:8000/dev/reset
```

## 前端运行

如果本机全局 Node 版本不满足 Vite 要求，可使用项目内本地 Node：

```powershell
cd charging-system-frontend
..\tools\node-v24.16.0-win-x64\node.exe .\node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173
```

生产构建：

```powershell
cd charging-system-frontend
..\tools\node-v24.16.0-win-x64\node.exe .\node_modules\vite\bin\vite.js build
```

## 测试

后端自动化测试：

```powershell
cd charging-system-backend
python -m pytest -q
```

当前回归覆盖包括登录注册、充电请求、自动调度、分时计费、账单、故障处理、等候区容量、WebSocket、并发 smoke，以及老师验收表 42 条事件输入重放。

前端 E2E：

```powershell
cd charging-system-frontend
..\tools\node-v24.16.0-win-x64\node.exe .\node_modules\@playwright\test\cli.js test
```

最近一次验证结果：

```text
后端 pytest：37 passed
前端构建：built successfully
前端 Playwright：2 passed
```

## 常用账号

- 默认车主：手机号 `13800001024`，车辆编号 `EV-1024`，密码 `123456`。
- 演示车主：手机号 `13800001025` 到 `13800001034`，车辆编号 `EV-1025` 到 `EV-1034`，密码 `1`。
- 验收车辆：`V1` 到 `V30`，密码 `1`。

当前演示版本不严格校验车主密码，已有车辆支持空密码或任意密码登录。

## 核心功能

- 车主账户创建、登录、密码设置。
- 提交快充/慢充请求。
- 自动调度到充电桩，空闲桩自动开始充电。
- 查询车辆排队状态和充电状态。
- 修改未开始充电的请求金额或充电模式。
- 取消未开始或充电中的请求。
- 结束充电并生成账单。
- 分时电价账单详单拆分。
- 充电桩开关机、运行、桩前队列容量设置。
- 故障上报、确认重调度、恢复故障桩。
- 管理端统计报表。
- WebSocket 查询充电桩状态快照。

## 接口联调

后端启动后可导入 OpenAPI：

```text
http://127.0.0.1:8000/openapi.json
```

更详细的调用示例见：

- `接口文档.md`
- `charging-system-backend/docs/apifox.md`

## 注意事项

- 当前项目使用拆分 JSON 文件持久化，适合课程演示和本地验收，不是生产数据库方案。
- 当前系统没有真实 Token、Session 或 RBAC 权限控制，管理端接口主要用于课程演示。
- Playwright 测试会临时启动或复用 `8000` 和 `5173` 端口。
- 如果流程测试把数据跑乱，可调用 `/dev/reset` 恢复默认状态。
