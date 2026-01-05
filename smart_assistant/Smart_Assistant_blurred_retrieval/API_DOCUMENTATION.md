# 模糊检索助手 API 文档

## 📋 概述

模糊检索助手 API 提供基于 Qdrant 向量数据库和 BGE-M3 嵌入模型的模糊词检索服务。支持模糊词查询、添加、删除等功能。

### 基础信息

- **API 地址**: `http://localhost:8000` (默认)
- **API 版本**: `1.0.0`
- **文档地址**: 
  - Swagger UI: `http://localhost:8000/docs`
  - ReDoc: `http://localhost:8000/redoc`
- **数据格式**: JSON
- **字符编码**: UTF-8

### 统一响应格式

所有接口遵循统一的响应格式：

**成功响应**:
```json
{
  "status": "ok",
  "data": {...},
  "message": "操作成功"
}
```

**错误响应**:
```json
{
  "status": "error",
  "detail": "错误详情"
}
```

---

## 🔍 API 接口详情

### 1. 模糊词检索接口

**接口地址**: `POST /search`

**功能描述**: 根据查询词检索数据库中语义最接近的模糊词与近义词组

**请求参数**:

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| query | string | 是 | 查询词 | "电解槽" |
| top_k | integer | 否 | 返回结果数量，默认 5，范围 1-100 | 5 |

**请求示例**:

```bash
curl -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "电解槽",
    "top_k": 5
  }'
```

**响应示例**:

```json
{
  "result": [
    {
      "模糊词": "铝电解槽",
      "近义词组": ["铝电解槽体", "铝电解槽设备", "铝电解反应器", "铝电解容器"],
      "相似度": 0.9654
    },
    {
      "模糊词": "电解槽",
      "近义词组": ["电解装置", "电解反应槽", "电解设备", "电解容器"],
      "相似度": 0.9127
    }
  ],
  "message": null
}
```

**响应字段说明**:

| 字段名 | 类型 | 说明 |
|--------|------|------|
| result | array | 检索结果列表 |
| result[].模糊词 | string | 匹配的模糊词 |
| result[].近义词组 | array | 该模糊词的近义词组 |
| result[].相似度 | float | 相似度分数（0-1之间） |
| message | string | 提示信息（可选） |

**错误码**:

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 500 | 服务器内部错误 |

---

### 2. 添加模糊词接口

**接口地址**: `POST /add_word`

**功能描述**: 添加新的模糊词及其近义词组到词库

**请求参数**:

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| word | string | 是 | 模糊词（主词） | "电解槽" |
| synonyms | array | 否 | 近义词组列表 | ["电解装置", "电解反应槽"] |

**请求示例**:

```bash
curl -X POST "http://localhost:8000/add_word" \
  -H "Content-Type: application/json" \
  -d '{
    "word": "电解槽",
    "synonyms": ["电解装置", "电解反应槽", "电解设备"]
  }'
```

**响应示例**:

```json
{
  "message": "成功添加模糊词: 电解槽",
  "point_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**响应字段说明**:

| 字段名 | 类型 | 说明 |
|--------|------|------|
| message | string | 操作结果消息 |
| point_id | string | 向量点ID（UUID格式） |

**错误码**:

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 成功 |
| 400 | 请求参数错误（如模糊词为空） |
| 500 | 服务器内部错误 |

---

### 3. 删除模糊词接口

**接口地址**: `POST /delete_word`

**功能描述**: 从词库中删除指定的模糊词

**请求参数**:

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| word | string | 是 | 要删除的模糊词 | "电解槽" |

**请求示例**:

```bash
curl -X POST "http://localhost:8000/delete_word" \
  -H "Content-Type: application/json" \
  -d '{
    "word": "电解槽"
  }'
```

**响应示例**:

```json
{
  "message": "成功删除模糊词: 电解槽"
}
```

**响应字段说明**:

| 字段名 | 类型 | 说明 |
|--------|------|------|
| message | string | 操作结果消息 |

**错误码**:

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 成功 |
| 400 | 请求参数错误（如模糊词为空） |
| 500 | 服务器内部错误 |

---

### 4. 健康检查接口

**接口地址**: `GET /health`

**功能描述**: 检查服务运行状态和数据库连接情况

**请求示例**:

```bash
curl -X GET "http://localhost:8000/health"
```

**响应示例**:

```json
{
  "status": "ok",
  "collection": "blurred_retrieval"
}
```

**响应字段说明**:

| 字段名 | 类型 | 说明 |
|--------|------|------|
| status | string | 服务状态（"ok" 表示正常） |
| collection | string | Qdrant 集合名称 |

**错误码**:

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 服务正常 |

---

## 📝 使用示例

### Python 示例

```python
import requests

API_BASE = "http://localhost:8000"

# 1. 健康检查
response = requests.get(f"{API_BASE}/health")
print(response.json())

# 2. 模糊词检索
response = requests.post(
    f"{API_BASE}/search",
    json={"query": "电解槽", "top_k": 5}
)
results = response.json()
print(f"找到 {len(results['result'])} 个匹配结果")

# 3. 添加模糊词
response = requests.post(
    f"{API_BASE}/add_word",
    json={
        "word": "强化学习",
        "synonyms": ["增强学习", "RL", "Reinforcement Learning"]
    }
)
print(response.json())

# 4. 删除模糊词
response = requests.post(
    f"{API_BASE}/delete_word",
    json={"word": "强化学习"}
)
print(response.json())
```

### JavaScript 示例

```javascript
const API_BASE = "http://localhost:8000";

// 1. 健康检查
fetch(`${API_BASE}/health`)
  .then(res => res.json())
  .then(data => console.log(data));

// 2. 模糊词检索
fetch(`${API_BASE}/search`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query: "电解槽",
    top_k: 5
  })
})
  .then(res => res.json())
  .then(data => console.log(data));

// 3. 添加模糊词
fetch(`${API_BASE}/add_word`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    word: "强化学习",
    synonyms: ["增强学习", "RL"]
  })
})
  .then(res => res.json())
  .then(data => console.log(data));
```

---

## 🔧 错误处理

### 常见错误

1. **400 Bad Request**: 请求参数错误
   ```json
   {
     "detail": "模糊词不能为空"
   }
   ```

2. **500 Internal Server Error**: 服务器内部错误
   ```json
   {
     "detail": "检索失败: 具体错误信息"
   }
   ```

3. **连接错误**: 确保后端服务已启动
   ```bash
   # 检查服务状态
   curl http://localhost:8000/health
   ```

---

## 🚀 快速开始

### 1. 启动服务

```bash
cd ~/data_copilot/Smart_Assistant_blurred_retrieval/backend
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2. 访问文档

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 3. 测试接口

```bash
# 健康检查
curl http://localhost:8000/health

# 模糊词检索
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "电解槽", "top_k": 5}'
```

---

## 📊 技术栈

- **框架**: FastAPI
- **向量数据库**: Qdrant
- **嵌入模型**: BGE-M3
- **向量维度**: 1024
- **距离度量**: Cosine 相似度

---

## 🔗 相关文档

- [项目 README](Smart_Assistant_blurred_retrieval.md)
- [FastAPI 官方文档](https://fastapi.tiangolo.com/)
- [Qdrant 文档](https://qdrant.tech/documentation/)

