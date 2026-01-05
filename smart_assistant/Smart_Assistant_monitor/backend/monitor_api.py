# ======================================================
# 模型性能监控后端 API（Performance Monitor Agent）
# ======================================================

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
import statistics
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("monitor-api")

app = FastAPI(title="Performance Monitor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ======================================================
# 数据模型
# ======================================================
class RecordRequest(BaseModel):
    interaction_id: str
    latency: float
    timestamp: str = ""  # 可选，如果为空则使用当前时间

class StatsResponse(BaseModel):
    total_calls: int
    avg_latency: float
    max_latency: float
    min_latency: float
    call_rate: float
    records: list

# ======================================================
# 内存数据库（生产环境可替换为 Redis / SQLite）
# ======================================================
monitor_records = []

# ======================================================
# API 1️⃣: 记录调用性能
# ======================================================
@app.post("/api/monitor/record")
def record_performance(req: RecordRequest):
    # 输入验证：允许 -1 表示调用失败
    if req.latency < -1:
        return {"status": "error", "message": "latency must be >= -1 (-1 means failure)"}
    
    # 如果没有提供 timestamp，使用当前时间
    if not req.timestamp:
        req.timestamp = datetime.now().isoformat()
    
    record = {
        "interaction_id": req.interaction_id,
        "latency": req.latency,
        "timestamp": req.timestamp
    }
    monitor_records.append(record)
    # 记录日志
    logger.info(f"📊 监控记录已添加: interaction_id={req.interaction_id}, latency={req.latency}s, timestamp={req.timestamp}, 总记录数={len(monitor_records)}")
    return {"status": "ok", "message": "record added", "record": record}

# ======================================================
# API 2️⃣: 获取性能统计
# ======================================================
@app.get("/api/monitor/stats", response_model=StatsResponse)
def get_performance_stats():
    if not monitor_records:
        return StatsResponse(
            total_calls=0,
            avg_latency=0.0,
            max_latency=0.0,
            min_latency=0.0,
            call_rate=0.0,
            records=[]
        )

    # 过滤掉失败的记录（latency == -1）用于统计计算
    valid_latencies = [r["latency"] for r in monitor_records if r["latency"] >= 0]
    failed_count = len([r for r in monitor_records if r["latency"] == -1])
    
    total_calls = len(monitor_records)
    
    if valid_latencies:
        avg_latency = statistics.mean(valid_latencies)
        max_latency = max(valid_latencies)
        min_latency = min(valid_latencies)
    else:
        # 如果没有有效记录，使用默认值
        avg_latency = 0.0
        max_latency = 0.0
        min_latency = 0.0

    # 计算平均调用频率（次/秒）
    timestamps = [datetime.fromisoformat(r["timestamp"]) for r in monitor_records]
    if len(timestamps) > 1:
        duration = (max(timestamps) - min(timestamps)).total_seconds()
        # 如果时间间隔小于1秒，使用1秒作为基准
        duration = max(duration, 1.0)
        call_rate = round(total_calls / duration, 2)
    else:
        # 只有一条记录时，无法计算频率，默认为调用次数
        call_rate = float(total_calls)

    return StatsResponse(
        total_calls=total_calls,
        avg_latency=round(avg_latency, 2),
        max_latency=round(max_latency, 2),
        min_latency=round(min_latency, 2),
        call_rate=call_rate,
        records=monitor_records[-10:]  # 返回最近10条
    )

# ======================================================
# 启动命令
# ======================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)
