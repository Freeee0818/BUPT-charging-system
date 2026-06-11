# Apifox 联调说明

## 环境

- 后端地址：`http://127.0.0.1:8000`
- OpenAPI 导入地址：`http://127.0.0.1:8000/openapi.json`
- 前端环境变量：`VITE_API_BASE_URL=http://127.0.0.1:8000`
- JSON 持久化文件：`data/store.json`

## 启动

```powershell
cd F:\桌面\Freee\da3xia\软件工程\work3\charging-system-backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

cd F:\桌面\Freee\da3xia\软件工程\work3\charging-system-frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

## 推荐调用顺序

1. `POST /dev/reset`：恢复默认演示数据并写回 `data/store.json`。
2. `POST /auth/login`：默认账号 `car_id=EV-1024`，`password=123456`。
3. `POST /charging/submitRequest`：提交充电请求。
4. `GET /queue/query/{car_id}`：查询排队号码、等待车辆数和充电桩。
5. `POST /charging/startCharging`：开始充电。
6. `POST /charging/endCharging`：结束充电并生成账单。
7. `GET /bill/requestBill/{car_id}`：查看历史订单。
8. `GET /bill/billDetails/{bill_id}`：查看订单详单。
9. `GET /monitor/monitor_piles`：管理端查看充电桩状态。
10. `POST /monitor/handle_fault`、`POST /monitor/recover_pile`：故障处理与恢复。
11. `GET /monitor/report`：查看统计报表。

## 常用示例数据

- 默认车辆编号：`EV-1024`
- 默认密码：`123456`
- 默认快充桩：`F01`、`F02`
- 默认慢充桩：`T01`、`T02`、`T03`

注册接口可使用新的车辆编号，例如 `EV-2026`，避免和默认账号重复。

## 数据重置

联调过程中如果流程跑乱了，直接调用：

```http
POST http://127.0.0.1:8000/dev/reset
```

随后可以调用：

```http
GET http://127.0.0.1:8000/dev/state
```

查看当前 JSON 仓储快照。该接口只用于本地开发和课程演示。
