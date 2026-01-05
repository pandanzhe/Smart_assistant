0 启动docker
sudo systemctl start docker
检查docker状态
sudo systemctl status docker
显示active即可



1 启动qdrant

cd /  虚拟环境外
停止 sudo docker stop qdrant
删除 sudo docker rm qdrant

开启
sudo docker run -d --name qdrant \
  -p 6333:6333 -p 6334:6334 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant:latest





2 启动 Neo4j

停止 sudo docker stop neo4j
删除 sudo docker rm neo4j

sudo docker run -d --name neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/test1234 \
  -e NEO4J_dbms_memory_pagecache_size=1G \
  -e NEO4J_dbms_memory_heap_max__size=1G \
  -v $(pwd)/neo4j_data:/data \
  -v $(pwd)/neo4j_logs:/logs \
  -v $(pwd)/neo4j_plugins:/plugins \
  neo4j:3.5

  


（3）全流程
启动云端的Qwen3_omni   连接云端服务器 启动API 

在云端作一次测试 

在ubuntu作一次测试
curl -X POST https://bright-basilisk-2699-8563.east3.casdao.com:2003/chat \
  -H "Content-Type: application/json" \
  -d '{
        "text": "你好，请介绍一下你自己",
        "history": []
      }'

启动后端  python backend/backend.py
启动前端  streamlit run frontend/frontend.py




API说明
（1）云端大模型接口（Qwen3_omni）
API Base：https://bright-basilisk-2699-8563.east3.casdao.com:2003、

API key:none

请求：
POST {API_BASE}/chat
{
  "text": "你好，请总结以下内容",
  "history": []
}


响应
{
  "response": "这是Qwen3_omni返回的总结文本"
}
运行后端后 默认启动在 http://127.0.0.1:8080


（2）POST /add_memory/{user_id}
请求
POST /add_memory/default?content=我今天学习了FastAPI框架
响应
{
  "status": "ok",
  "content_hash": "f25e3b4f..."
}


（3）POST /add_multimodal/{user_id}   
多模态输入（图像/语音/文本），自动识别内容并生成智能回复
请求
{
  "text": "请帮我总结这段语音的内容",
  "audio": "data:audio/wav;base64,UklGRjQAAABXQVZFZm10...",
  "image": null
}
响应
{
  "status": "ok",
  "recognized_text": "今天我们学习了强化学习算法",
  "text": "文本：请帮我总结这段语音的内容\n语音内容：今天我们学习了强化学习算法",
  "summary": "用户学习了强化学习算法，可能需要进一步实践。",
  "triples": [
    {
      "subj": "强化学习算法",
      "pred": "包括",
      "obj": "Q-learning",
      "confidence": 0.9
    }
  ]
}


（4）POST /api/chat   
请求
{
  "text": "我昨天学习的强化学习算法包括哪些？",
  "user_id": "default",
  "top_k": 5,
  "temperature": 0.3
}

响应
{
  "answer": "你昨天学习了Q-learning和DQN。",
  "retrieved": [...],
  "triples": [...],
  "memory_actions": [...],
  "memory_apply_results": [...]
}


（5）POST /memories/{user_id}/search   
检索相似记忆
请求
{
  "text": "强化学习",
  "limit": 3
}
响应
{
  "query": "强化学习",
  "results": [
    {"text": "我昨天学习了Q-learning", "created_at": "2025-11-03T12:00:00Z"}
  ]
}


（6）GET /graph/{user_id}/neighbors  
查看某个实体节点的邻居关系

请求
GET /graph/default/neighbors?entity=强化学习
{
  "entity": {"key": "强化学习"},
  "neighbors": [{"key": "Q-learning"}],
  "relations": [{"pred": "包括"}]
}


（7） GET
/api/memory_status
用于前端侧边栏的记忆概览

响应 {
  "memory_count": 56,
  "memory_samples": [
    {"text": "强化学习算法入门", "timestamp": "2025-11-02T22:10:00Z"}
  ]
}


（8）查看dqrant
请求所有集合  GET /collections/{collection_name}

请求
GET http://127.0.0.1:6333/collections/memories
响应  {
  "result": {
    "status": "green",
    "config": {
      "params": {"size": 1024, "distance": "Cosine"},
      "hnsw_config": {...},
      "optimizers_config": {...}
    }
  },
  "status": "ok",
  "time": 0.0002
}




（9）添加文本记忆  POST /add_memory/{user_id}
请求
POST http://127.0.0.1:8080/add_memory/default?content=我今天学习了强化学习
响应  {
  "status": "ok",
  "content_hash": "5e5c6a47ff93c4a9..."
}



（10）图谱统计

接口路径：GET /graph/{user_id}/stats
功能：统计当前用户图谱中实体和关系数量
请求
GET http://127.0.0.1:8080/graph/default/stats
响应 {
  "memories": 56,
  "triples": 128,
  "entities": 74
}


（11）向量统计

接口路径：GET /memories_stats/{user_id}
功能：扫描 Qdrant 记忆集合，统计总数与活跃数量

请求
GET http://127.0.0.1:8080/memories_stats/default
响应 
{
  "server_time": "2025-11-03T14:12:00Z",
  "user_id": "default",
  "total": 78,
  "active": 72,
  "inactive": 6,
  "latest_created": "2025-11-03T13:50:00Z",
  "scanned": 78,
  "collection": "memories"
}


（12）记忆状态查询

接口路径：GET /api/memory_status
功能：返回前端侧边栏用的记忆概况（样例）
请求：GET http://127.0.0.1:8080/api/memory_status

响应：{
  "memory_count": 56,
  "memory_samples": [
    {"text": "强化学习算法入门", "timestamp": "2025-11-02T22:10:00Z"},
    {"text": "Q-learning 是一种值迭代算法", "timestamp": "2025-11-03T08:15:00Z"}
  ]
}


（13）软删除记忆

接口路径：POST /memories/{user_id}/{point_id}/soft_delete
功能：将 Qdrant 中某条记忆标记为失效（is_active=False）

请求
POST http://127.0.0.1:8080/memories/default/2001c3c2-1dfe-44a3/soft_delete
响应 {
  "status": "ok",
  "id": "2001c3c2-1dfe-44a3"
}



（14）恢复记忆

接口路径：POST /memories/{user_id}/{point_id}/restore
功能：将软删除的记忆重新激活（is_active=True）

请求
POST http://127.0.0.1:8080/memories/default/2001c3c2-1dfe-44a3/restore
响应 {
  "status": "ok",
  "id": "2001c3c2-1dfe-44a3"
}



（15）永久删除记忆

接口路径：DELETE /memories/{user_id}/{point_id}
功能：彻底从 Qdrant 中删除该条数据
请求
DELETE http://127.0.0.1:8080/memories/default/2001c3c2-1dfe-44a3
响应
{
  "status": "ok",
  "id": "2001c3c2-1dfe-44a3"
}


（16）健康检查

接口路径：GET /health
功能：检查后端运行状态与数据库连接情况
请求
GET http://127.0.0.1:8080/health

响应
{
  "status": "healthy",
  "mem0": "Memory",
  "qdrant_collection": "memories",
  "neo4j": true
}

（17）搜索相似向量（检索记忆）

方法：POST /collections/{collection_name}/points/search

请求示例  POST http://127.0.0.1:6333/collections/memories/points/search
请求体  {
  "vector": [0.1, 0.2, 0.3, 0.4, ...],
  "limit": 3,
  "with_payload": true,
  "filter": {
    "must": [
      {"key": "user_id", "match": {"value": "default"}},
      {"key": "is_active", "match": {"value": true}}
    ]
  }
}
响应
{
  "result": [
    {
      "id": "abc123",
      "score": 0.93,
      "payload": {
        "memory": "强化学习包括 Q-learning 和 DQN",
        "user_id": "default",
        "source": "manual",
        "created_at": "2025-11-03T13:45:00Z"
      }
    }
  ],
  "status": "ok",
  "time": 0.0012
}



# 🧠 Qdrant 向量数据库 API 文档

> 本文档用于说明智能交互助手项目中所用 Qdrant 向量数据库（collection=`memories`）的全部接口规范、请求与响应格式。  
> 所有请求均以 REST 方式发送，默认地址为 `http://127.0.0.1:6333`。

---

## ⚙️ 基础信息

| 参数 | 值 |
|------|----|
| Host | `127.0.0.1` |
| Port | `6333` |
| Collection | `memories` |
| 向量维度 | 1024 |
| 距离度量 | Cosine |

---

## 📚 数据结构说明

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `id` | string | 向量点唯一标识符 |
| `vector` | list[float] | 文本嵌入向量（1024维） |
| `payload.user_id` | string | 所属用户 ID |
| `payload.memory` | string | 记忆内容 |
| `payload.is_active` | bool | 是否有效 |
| `payload.created_at` | string | 创建时间（ISO8601 格式） |
| `payload.deactivated_at` | string | 软删除时间（可选） |
| `payload.source` | string | 来源类型（manual/chat/multimodal 等） |

---

## 🧾 API 接口一览

| 功能 | 方法 | 路径 |
|------|------|------|
| 查看所有集合 | **GET** | `/collections` |
| 查看集合详情 | **GET** | `/collections/{collection_name}` |
| 插入数据点 | **PUT** | `/collections/{collection_name}/points` |
| 搜索相似向量 | **POST** | `/collections/{collection_name}/points/search` |
| 滚动（分页）读取 | **POST** | `/collections/{collection_name}/points/scroll` |
| 更新 Payload（软删 / 恢复） | **POST** | `/collections/{collection_name}/points/payload` |
| 删除数据点 | **POST** | `/collections/{collection_name}/points/delete` |

---

## 🧩 接口详情

---

### 1️⃣ 查看所有集合

**方法**：`GET /collections`

**请求示例**
```bash
GET http://127.0.0.1:6333/collections
