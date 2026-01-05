# 智能检索系统 API 文档

## 📋 概述

智能检索系统是一个基于 Qdrant 向量数据库的文档检索服务，提供文档检索、文档上传等功能。

### 基础信息

- **API 地址**: `http://127.0.0.1:8000`
- **API 文档**: `http://127.0.0.1:8000/docs` (Swagger UI)
- **ReDoc 文档**: `http://127.0.0.1:8000/redoc`
- **Qdrant 端口**: `6336`（独立端口，避免与其他系统冲突）

### 系统架构

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐
│   前端界面  │ ────> │   FastAPI    │ ────> │   Qdrant    │
│  Streamlit  │      │   后端服务   │      │  端口:6336  │
└─────────────┘      └──────────────┘      └─────────────┘
```

## 🚀 快速开始

### 1. 启动 Qdrant（端口 6336）

```bash
# 使用 Docker 启动 Qdrant（端口 6336）
docker run -d --name qdrant_intelligent_retrieval \
  -p 6336:6333 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant:v1.10.0
```

**注意**：使用端口 `6336`，避免与其他系统冲突：
- `Smart_Assistant_chat`: 6333
- `Smart_Assistant_blurred_retrieval`: 6335
- `Smart_Assistant_intelligent_retrieval`: 6336

### 2. 初始化数据

```bash
cd Smart_Assistant_intelligent_retrieval/backend

# 添加示例文档
python add_data.py

# 或使用通用脚本添加文档
python add_documents.py --file document.txt
python add_documents.py --dir /path/to/documents/
python add_documents.py --interactive
```

### 3. 启动后端服务

```bash
cd Smart_Assistant_intelligent_retrieval/backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. 启动前端界面

```bash
cd Smart_Assistant_intelligent_retrieval/frontend
streamlit run app.py --server.port 8503
```

## 📚 API 端点

### 1. 搜索文档

**端点**: `GET /search`

**描述**: 根据查询语句检索最相似的文档

**参数**:
- `query` (string, required): 查询语句
- `top_k` (int, optional): 返回结果数量，默认 5，范围 1-50

**请求示例**:
```bash
curl "http://127.0.0.1:8000/search?query=项目启动会何时召开&top_k=5"
```

**响应示例**:
```json
{
  "query": "项目启动会何时召开",
  "results": [
    {
      "text": "信通公司科技项目启动会将在2025年9月2号召开",
      "score": 0.9234,
      "metadata": {
        "filename": "文件1",
        "category": "项目通知",
        "source": "示例数据"
      }
    },
    {
      "text": "南网科技项目启动会将在2025年10月6号召开",
      "score": 0.8912,
      "metadata": {
        "filename": "文件2",
        "category": "项目通知",
        "source": "示例数据"
      }
    }
  ],
  "total": 2
}
```

**响应字段说明**:
- `query`: 查询语句
- `results`: 搜索结果列表
  - `text`: 文档文本内容
  - `score`: 相似度分数（0-1，越高越相似）
  - `metadata`: 文档元数据（文件名、标签等）
- `total`: 返回结果总数

---

### 2. 上传 PDF 文件

**端点**: `POST /upload`

**描述**: 上传 PDF 文件并提取文本内容存入向量数据库

**请求格式**: `multipart/form-data`

**参数**:
- `file` (file, required): PDF 文件

**请求示例**:
```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@document.pdf"
```

**响应示例**:
```json
{
  "status": "success",
  "message": "成功上传 PDF 文件",
  "filename": "document.pdf",
  "pages_processed": 10
}
```

**响应字段说明**:
- `status`: 操作状态
- `message`: 操作消息
- `filename`: 文件名
- `pages_processed`: 处理的页数

---

### 3. 添加文档

**端点**: `POST /add_document`

**描述**: 直接添加文本文档到向量数据库

**请求体**:
```json
{
  "text": "文档文本内容",
  "metadata": {
    "filename": "document.txt",
    "category": "技术文档",
    "tags": ["重要", "技术"]
  }
}
```

**请求示例**:
```bash
curl -X POST "http://127.0.0.1:8000/add_document" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "这是一个示例文档",
    "metadata": {
      "filename": "example.txt",
      "category": "示例"
    }
  }'
```

**响应示例**:
```json
{
  "status": "success",
  "message": "成功添加文档（长度: 10 字符）",
  "document_id": null
}
```

**响应字段说明**:
- `status`: 操作状态
- `message`: 操作消息（包含文档长度信息）
- `document_id`: 文档ID（目前为 null）

---

### 4. 健康检查

**端点**: `GET /health`

**描述**: 检查服务运行状态和数据库连接情况

**请求示例**:
```bash
curl "http://127.0.0.1:8000/health"
```

**响应示例**:
```json
{
  "status": "ok",
  "collection_info": {
    "name": "intelligent_retrieval",
    "points_count": 10,
    "vectors_count": 10,
    "config": {
      "size": 384,
      "distance": "Cosine"
    }
  }
}
```

**响应字段说明**:
- `status`: 服务状态（"ok" 或 "error"）
- `collection_info`: 集合信息
  - `name`: 集合名称
  - `points_count`: 数据点数量
  - `vectors_count`: 向量数量
  - `config`: 配置信息
    - `size`: 向量维度（384）
    - `distance`: 距离度量方式（Cosine）

---

## 🛠️ 工具脚本

### 1. `add_data.py` - 快速添加示例文档

```bash
cd backend
python add_data.py
```

**功能**: 添加预定义的示例文档到向量数据库

---

### 2. `add_documents.py` - 通用文档添加脚本

**用法**:

```bash
# 添加单个文件
python add_documents.py --file document.txt

# 添加多个文件
python add_documents.py --file file1.txt file2.txt

# 添加目录下所有文本文件
python add_documents.py --dir /path/to/documents/

# 交互式添加文本
python add_documents.py --interactive
```

**功能**:
- 支持添加单个或多个文本文件
- 支持递归添加目录下所有文本文件
- 支持交互式输入文本内容
- 自动提取文件元数据

---

### 3. `add_pdf_data.py` - 批量添加 PDF 文件

```bash
cd backend
python add_pdf_data.py
```

**功能**: 从指定目录批量读取 PDF 文件并提取文本内容

**配置**: 修改脚本中的 `pdf_dir` 变量指定 PDF 文件目录

---

## 📊 数据模型

### 向量配置

- **向量维度**: 384
- **距离度量**: Cosine（余弦相似度）
- **嵌入模型**: `sentence-transformers/all-MiniLM-L6-v2`

### 文档结构

每个文档包含以下字段：

- `text` (string): 文档文本内容
- `metadata` (dict): 文档元数据
  - `filename`: 文件名
  - `category`: 分类
  - `tags`: 标签列表
  - `source`: 来源
  - `file_type`: 文件类型
  - 其他自定义字段

---

## 🔧 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `QDRANT_HOST` | `localhost` | Qdrant 主机地址 |
| `QDRANT_PORT` | `6336` | Qdrant 端口 |
| `API_BASE` | `http://127.0.0.1:8000` | API 地址（前端使用） |

### 集合配置

- **集合名称**: `intelligent_retrieval`
- **向量维度**: 384
- **距离度量**: Cosine

---

## 📝 使用示例

### Python 客户端示例

```python
import requests

# 1. 搜索文档
response = requests.get(
    "http://127.0.0.1:8000/search",
    params={"query": "项目启动会何时召开", "top_k": 5}
)
results = response.json()
print(f"找到 {results['total']} 条相关文档")
for item in results['results']:
    print(f"- {item['text']} (相似度: {item['score']:.4f})")

# 2. 添加文档
response = requests.post(
    "http://127.0.0.1:8000/add_document",
    json={
        "text": "这是一个新文档",
        "metadata": {"filename": "new_doc.txt", "category": "测试"}
    }
)
print(response.json())

# 3. 上传 PDF 文件
with open("document.pdf", "rb") as f:
    files = {"file": ("document.pdf", f, "application/pdf")}
    response = requests.post(
        "http://127.0.0.1:8000/upload",
        files=files
    )
    print(response.json())

# 4. 健康检查
response = requests.get("http://127.0.0.1:8000/health")
print(response.json())
```

### cURL 示例

```bash
# 搜索
curl "http://127.0.0.1:8000/search?query=项目启动会&top_k=3"

# 添加文档
curl -X POST "http://127.0.0.1:8000/add_document" \
  -H "Content-Type: application/json" \
  -d '{"text": "新文档内容", "metadata": {"filename": "doc.txt"}}'

# 上传 PDF
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "file=@document.pdf"

# 健康检查
curl "http://127.0.0.1:8000/health"
```

---

## ⚠️ 注意事项

1. **端口冲突**: 确保 Qdrant 使用端口 6336，避免与其他系统冲突
2. **数据持久化**: Qdrant 数据存储在 `qdrant_storage` 目录，确保目录权限正确
3. **嵌入模型**: 首次运行时会自动下载 `all-MiniLM-L6-v2` 模型
4. **文件大小**: PDF 文件建议不超过 100MB
5. **文本长度**: 单个文档建议不超过 10000 字符

---

## 🐛 故障排查

### 问题 1: 无法连接到 Qdrant

**错误**: `Connection refused` 或 `无法连接到 Qdrant`

**解决方案**:
1. 检查 Qdrant 服务是否运行：`docker ps | grep qdrant`
2. 检查端口是否正确：`netstat -tlnp | grep 6336`
3. 检查环境变量：`echo $QDRANT_HOST $QDRANT_PORT`

### 问题 2: 集合不存在

**错误**: `Collection not found`

**解决方案**: 集合会在首次使用时自动创建，确保 Qdrant 服务正常运行

### 问题 3: 搜索无结果

**原因**: 向量数据库中暂无文档

**解决方案**: 使用 `add_data.py` 或 `add_documents.py` 添加文档

---

## 📖 相关文档

- [Qdrant 官方文档](https://qdrant.tech/documentation/)
- [FastAPI 文档](https://fastapi.tiangolo.com/)
- [Sentence Transformers 文档](https://www.sbert.net/)

---

## 📄 更新日志

### v1.0.0 (2025-01-XX)
- ✅ 初始版本
- ✅ 支持文档检索
- ✅ 支持 PDF 文件上传
- ✅ 支持文本文档添加
- ✅ 使用独立 Qdrant 实例（端口 6336）
- ✅ 完整的 API 文档

