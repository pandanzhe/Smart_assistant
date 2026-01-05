# 常见问题解答助手

## 📋 项目简介

常见问题解答助手是一个基于 Qdrant 向量数据库的智能检索系统，**复用 Smart_Assistant_chat 的 Qdrant 数据库**（`memories` 集合），提供相似问答对检索、最近消息摘要提取和实体关系回显功能。

## 🚀 快速开始

### 前置条件

1. **确保 Qdrant 已启动**（与 Smart_Assistant_chat 共用）
   ```bash
   # Qdrant 应该运行在 127.0.0.1:6333
   # Collection: memories
   ```

2. **确保 BGE-M3 模型已下载**
   ```bash
   # 模型路径: /home/whuer/data_copilot/bge-m3
   ```

### 启动服务

```bash
# 1️⃣ 启动后端
cd Smart_Assisitant_common_QA
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# 2️⃣ 启动前端（新终端）
cd frontend
streamlit run QA_frontend.py
```

### 访问地址

- 前端界面：http://localhost:8501
- 后端 API：http://localhost:8000

- **API 文档**：
  - Swagger UI: http://localhost:8000/docs
  - ReDoc: http://localhost:8000/redoc

## 📝 添加 QA 对到 Qdrant

系统提供了脚本用于向 Qdrant 添加 QA 对：

```bash
cd backend
python add_qa_pair.py
```

脚本会：
1. 连接到 Smart_Assistant_chat 的 Qdrant（`memories` 集合）
2. 使用 BGE-M3 模型生成向量
3. 添加示例 QA 对到数据库

### 自定义 QA 对

可以修改 `add_qa_pair.py` 中的 `sample_qa_pairs` 列表，添加自己的 QA 对：

```python
sample_qa_pairs = [
    {
        "question": "你的问题",
        "answer": "你的答案"
    },
    # ... 更多 QA 对
]
```

## 📡 API 接口说明

### 1. 检索接口

**接口地址**: `POST /retrieve`

**功能描述**: 根据查询词检索 Qdrant 数据库中的相似问答对、最近消息摘要和实体关系

**请求示例**:

```bash
curl -X POST "http://127.0.0.1:8000/retrieve" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "电机经济性优化的主要方法有哪些？"
  }'
```

**请求参数**:

```json
{
  "query": "电机优化算法的主要步骤是什么？"
}
```

**响应示例**:

```json
{
  "query": "电机优化算法的主要步骤是什么？",
  "faq_matches": [
    {
      "question": "如何优化电机经济性？",
      "answer": "可以使用强化学习算法，通过最小化损耗指标实现参数搜索优化。",
      "score": 0.92,
      "timestamp": "2025-01-15T10:30:00Z"
    },
    {
      "question": "强化学习在电机优化中的关键是什么？",
      "answer": "主要在于设计合理的奖励函数与参数约束。",
      "score": 0.87,
      "timestamp": "2025-01-15T10:25:00Z"
    }
  ],
  "latest_messages": [
    {
      "score": 0.85,
      "summary": "最近一次交互提到了MotorEnv环境的参数约束问题。",
      "recent_messages": [],
      "timestamp": "2025-01-15T10:20:00Z"
    }
  ],
  "entities_relations": [
    {
      "score": 0.80,
      "entities": ["MotorEnv", "vb_algorithm", "Gfe", "Gpfe"],
      "relations": ["MotorEnv调用vb_algorithm", "vb_algorithm输出Gfe"],
      "timestamp": "2025-01-15T10:15:00Z"
    }
  ]
}
```

### 2. 健康检查接口

**接口地址**: `GET /health`

**功能描述**: 检查服务运行状态和数据库连接情况

**请求示例**:

```bash
curl http://127.0.0.1:8000/health
```

**响应示例**:

```json
{
  "status": "ok",
  "qdrant_collection": "memories",
  "collection_exists": true,
  "qdrant_host": "127.0.0.1",
  "qdrant_port": 6333
}
```

## ⚙️ 配置说明

### 环境变量

- `QDRANT_HOST`: Qdrant 服务地址（默认：`127.0.0.1`）
- `QDRANT_PORT`: Qdrant 端口（默认：`6333`）
- `QDRANT_COLLECTION`: Qdrant 集合名称（默认：`memories`）
- `EMBEDDING_MODEL_PATH`: BGE-M3 模型路径（默认：`/home/whuer/data_copilot/bge-m3`）
- `TOP_K`: 返回结果数量（默认：`5`）
- `SCORE_THRESHOLD`: 相似度阈值（默认：`0.3`）

### 数据库配置

- **Qdrant 地址**: `127.0.0.1:6333`（与 Smart_Assistant_chat 共用）
- **集合名称**: `memories`
- **向量维度**: 1024
- **距离度量**: Cosine 相似度

## 🔧 已修复的问题

1. ✅ 修复了 `retrieval.py` 中的逻辑问题（重复添加、数据结构不匹配）
2. ✅ 修复了 `schemas.py` 中的数据结构定义，添加默认值
3. ✅ 创建了 `add_qa_pair.py` 脚本，支持向 Qdrant 添加 QA 对
4. ✅ 改进了前端显示，支持显示所有三种结果类型
5. ✅ 添加了健康检查接口
6. ✅ 改进了错误处理和参数验证

## 📊 代码结构

```
Smart_Assisitant_common_QA/
├── backend/
│   ├── main.py              # FastAPI 应用
│   ├── config.py             # 配置管理
│   ├── schemas.py            # Pydantic 模型
│   ├── retrieval.py          # 检索逻辑
│   ├── embeddings.py         # 嵌入模型封装
│   ├── qdrant_client_wrapper.py  # Qdrant 客户端封装
│   ├── utils_text.py         # 文本工具函数
│   └── add_qa_pair.py        # 添加 QA 对脚本
└── frontend/
    └── QA_frontend.py         # Streamlit 前端
```

## 🔗 相关文档

- [Smart_Assistant_chat README](../Smart_Assistant_chat/README_smart_assistant_chat.md) - 交互助手文档
- [FastAPI 官方文档](https://fastapi.tiangolo.com/)
- [Qdrant 文档](https://qdrant.tech/documentation/)

