（1）
/api/monitor/record

请求方式：
POST /api/monitor/record

请求体 (JSON)：{
  "interaction_id": "交互1--20250924-12",
  "latency": 1.2,
  "timestamp": "2025-09-24T12:30:45"
}
响应
{
  "status": "ok",
  "message": "record added",
  "record": {
    "interaction_id": "交互1--20250924-12",
    "latency": 1.2,
    "timestamp": "2025-09-24T12:30:45"
  }
}


（2）
/api/monitor/stats

请求方式：
GET /api/monitor/stats

响应示例：
{
  "total_calls": 2,
  "avg_latency": 1.65,
  "max_latency": 2.1,
  "min_latency": 1.2,
  "call_rate": 0.5,
  "records": [
    {
      "interaction_id": "交互1--20250924-12:13",
      "latency": 1.2,
      "timestamp": "2025-09-24T12:13:00"
    },
    {
      "interaction_id": "交互1--20250924-12:14",
      "latency": 2.1,
      "timestamp": "2025-09-24T12:14:00"
    }
  ]
}


## 📋 使用方法

### 1️⃣ 安装依赖

```bash
cd ~/data_copilot/Smart_Assistant_monitor
pip install -r requirements.txt
```

### 2️⃣ 启动后端服务

```bash
cd ~/data_copilot/Smart_Assistant_monitor/backend

# 方式1：使用 uvicorn 命令
uvicorn monitor_api:app --host 0.0.0.0 --port 9000 --reload

# 方式2：直接运行 Python 文件
python monitor_api.py
```

后端服务启动后，会显示：
```
INFO:     Uvicorn running on http://0.0.0.0:9000 (Press CTRL+C to quit)
```

### 3️⃣ 启动前端界面

在新的终端窗口中：

```bash
cd ~/data_copilot/Smart_Assistant_monitor/frontend
streamlit run frontend_monitor.py --server.port 8502
```

前端界面会在浏览器中自动打开，默认地址：`http://localhost:8502`

### 4️⃣ 测试 API

#### 记录性能数据
```bash
curl -X POST "http://127.0.0.1:9000/api/monitor/record" \
  -H "Content-Type: application/json" \
  -d '{
    "interaction_id": "交互1--20250924-12:30",
    "latency": 1.2,
    "timestamp": "2025-09-24T12:30:45"
  }'
```

#### 获取统计信息
```bash
curl "http://127.0.0.1:9000/api/monitor/stats"
```

## 🔧 注意事项

1. **端口占用**：确保端口 9000（后端）和 8502（前端）未被占用
2. **数据持久化**：当前使用内存存储，服务重启后数据会丢失（生产环境建议使用 Redis 或 SQLite）
3. **自动刷新**：前端支持每 5 秒自动刷新，可在侧边栏关闭
