# 波普特大学智能充电桩调度计费系统后端

这是按照概要设计书落地的 FastAPI 后端。当前版本使用 JSON 文件持久化仓储，严格保留 Controller、Service、Repository、Domain、DTO 分层，后续可以把 `repositories/memory_store.py` 替换为 MySQL 实现。

默认数据文件为 `data/store.json`。服务启动时会自动读取该文件；如果文件不存在，会写入默认演示数据。开发联调时可调用 `POST /dev/reset` 恢复默认数据。

## 运行

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

如需直接适配其他前端，请改用中转兼容层启动：`.\.venv\Scripts\python -m uvicorn app.frontend_adapter:app --reload --port 8000`。

## Apifox

启动后端后，在 Apifox 导入：

```text
http://127.0.0.1:8000/openapi.json
```

推荐调用顺序见 `docs/apifox.md`。

## 测试

```powershell
python -m pytest
```
