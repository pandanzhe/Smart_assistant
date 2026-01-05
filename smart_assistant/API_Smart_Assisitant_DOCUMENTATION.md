# 智能助手项目 API 文档

## 项目概述

智能助手项目包含多个独立的智能助手子项目，每个子项目提供特定领域的智能服务功能。

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant`  
**后端框架**: FastAPI  
**子项目列表**:
1. Smart_Assistant_chat - 智能交互助手
2. Smart_Assistant_intelligent_retrieval - 智能检索助手
3. Smart_Assistant_common_QA - 常见问题解答助手
4. Smart_Assistant_blurred_retrieval - 模糊检索助手
5. Smart_Assistant_model_optimization - 模型趋优助手
6. Smart_Assistant_monitor - 性能监控助手
7. Smart_Assistant_vision - 图谱可视化助手

---

## 目录

- [1. 智能交互助手 (Smart_Assistant_chat)](#1-智能交互助手-smart_assistant_chat)
- [2. 智能检索助手 (Smart_Assistant_intelligent_retrieval)](#2-智能检索助手-smart_assistant_intelligent_retrieval)
- [3. 常见问题解答助手 (Smart_Assistant_common_QA)](#3-常见问题解答助手-smart_assistant_common_qa)
- [4. 模糊检索助手 (Smart_Assistant_blurred_retrieval)](#4-模糊检索助手-smart_assistant_blurred_retrieval)
- [5. 模型趋优助手 (Smart_Assistant_model_optimization)](#5-模型趋优助手-smart_assistant_model_optimization)
- [6. 性能监控助手 (Smart_Assistant_monitor)](#6-性能监控助手-smart_assistant_monitor)
- [7. 图谱可视化助手 (Smart_Assistant_vision)](#7-图谱可视化助手-smart_assistant_vision)

---

## 1. 智能交互助手 (Smart_Assistant_chat)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_chat`  
**默认端口**: `8000`  
**基础URL**: `http://127.0.0.1:8000`
**外部入口前缀**: `http://<host>/chat`

### 1.1 根路径

**接口名称**: 根路径  
**接口地址**: `GET /`  
**功能说明**: 获取服务状态和基本信息

**响应体**:
```json
{
  "status": "ok",
  "mem0": "Memory",
  "qdrant_collection": "memories",
  "neo4j": true
}
```

### 1.2 添加记忆（文本）

**接口名称**: 添加文本记忆  
**接口地址**: `POST /add_memory/{user_id}`  
**功能说明**: 添加文本记忆到 Qdrant 和 Neo4j 数据库

**路径参数**:
- `user_id`: 用户ID

**查询参数**:
- `content`: 记忆内容（必需）
- `key`: 记忆键（可选）

**请求示例**:
```bash
curl -X POST "http://127.0.0.1:8000/add_memory/user001?content=这是一个记忆&key=key1"
```

**响应体**:
```json
{
  "status": "ok",
  "content_hash": "hash_value"
}
```

### 1.3 添加多模态记忆

**接口名称**: 添加多模态记忆  
**接口地址**: `POST /add_multimodal/{user_id}`  
**功能说明**: 添加文本、图片、语音的多模态记忆，自动提取三元组并生成智能回复

**路径参数**:
- `user_id`: 用户ID

**请求体**:
```json
{
  "text": "文本内容",
  "image": "data:image/png;base64,...",  // 可选
  "audio": "data:audio/wav;base64,..."   // 可选
}
```

**响应体**:
```json
{
  "status": "ok",
  "recognized_text": "语音识别文本",
  "text": "最终文本",
  "triples": [
    {
      "subj": "实体1",
      "pred": "关系",
      "obj": "实体2",
      "subj_type": "Entity",
      "obj_type": "Entity",
      "confidence": 0.9
    }
  ],
  "summary": "智能回复内容"
}
```

### 1.4 智能对话（非流式）

**接口名称**: 智能对话  
**接口地址**: `POST /api/chat`  
**功能说明**: 支持文本、图片、语音的多模态对话，自动检索记忆并生成回复

**请求体**:
```json
{
  "text": "问题内容",
  "image": "data:image/png;base64,...",  // 可选
  "audio": "data:audio/wav;base64,...",  // 可选
  "top_k": 5,
  "temperature": 0.0,
  "user_id": "user001"
}
```

**响应体**:
```json
{
  "answer": "回答内容",
  "retrieved": [
    {
      "memory": "相关记忆内容",
      "metadata": {
        "user_id": "user001",
        "created_at": "2025-01-01T00:00:00",
        "source": "chat"
      }
    }
  ],
  "triples": [
    {
      "subj": "实体1",
      "pred": "关系",
      "obj": "实体2"
    }
  ],
  "memory_candidates": [],
  "memory_actions": [],
  "memory_apply_results": []
}
```

### 1.5 智能对话（流式）

**接口名称**: 流式对话  
**接口地址**: `POST /api/chat/stream`  
**功能说明**: 流式输出对话回复，逐字符返回

**请求体**: 同 `/api/chat`

**响应格式**: Server-Sent Events (SSE)
```
data: {"type": "metadata", "retrieved": [...]}
data: {"type": "chunk", "content": "回"}
data: {"type": "chunk", "content": "复"}
data: {"type": "chunk", "content": "内"}
data: {"type": "chunk", "content": "容"}
```

### 1.6 搜索记忆

**接口名称**: 搜索记忆  
**接口地址**: `POST /memories/{user_id}/search`  
**功能说明**: 在用户的记忆库中搜索相关内容

**路径参数**:
- `user_id`: 用户ID

**请求体**:
```json
{
  "text": "搜索关键词",
  "limit": 10
}
```

**响应体**:
```json
{
  "query": "搜索关键词",
  "results": [
    {
      "text": "记忆内容",
      "key": "记忆键",
      "source": "来源",
      "created_at": "2025-01-01T00:00:00"
    }
  ]
}
```

### 1.7 获取记忆状态

**接口名称**: 获取记忆状态  
**接口地址**: `GET /api/memory_status`  
**功能说明**: 获取记忆库的统计信息和样本

**响应体**:
```json
{
  "memory_count": 100,
  "memory_samples": [
    {
      "text": "记忆内容",
      "timestamp": "2025-01-01T00:00:00"
    }
  ]
}
```

### 1.8 获取图邻居节点

**接口名称**: 获取图邻居节点  
**接口地址**: `GET /graph/{user_id}/neighbors`  
**功能说明**: 获取指定用户在 Neo4j 图中的邻居节点

### 1.9 获取图统计

**接口名称**: 获取图统计  
**接口地址**: `GET /graph/{user_id}/stats`  
**功能说明**: 获取指定用户的图统计信息

### 1.10 获取记忆统计

**接口名称**: 获取记忆统计  
**接口地址**: `GET /memories_stats/{user_id}`  
**功能说明**: 获取指定用户的记忆统计信息

### 1.11 软删除记忆

**接口名称**: 软删除记忆  
**接口地址**: `POST /memories/{user_id}/{point_id}/soft_delete`  
**功能说明**: 软删除指定的记忆（标记为非活跃）

### 1.12 恢复记忆

**接口名称**: 恢复记忆  
**接口地址**: `POST /memories/{user_id}/{point_id}/restore`  
**功能说明**: 恢复被软删除的记忆

### 1.13 删除记忆

**接口名称**: 删除记忆  
**接口地址**: `DELETE /memories/{user_id}/{point_id}`  
**功能说明**: 永久删除指定的记忆

### 1.14 健康检查

**接口名称**: 健康检查  
**接口地址**: `GET /health`  
**功能说明**: 检查服务运行状态

---

## 2. 智能检索助手 (Smart_Assistant_intelligent_retrieval)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_intelligent_retrieval`  
**默认端口**: `8004`  
**基础URL**: `http://127.0.0.1:8004`
**外部入口前缀**: `http://<host>/ir`

### 2.1 搜索文档

**接口名称**: 搜索文档  
**接口地址**: `GET /search`  
**功能说明**: 根据查询语句在向量数据库中检索最相似的文档

**查询参数**:
- `query`: 查询语句（必需）
- `top_k`: 返回结果数量（默认 5，范围 1-50）

**请求示例**:
```bash
curl "http://127.0.0.1:8004/search?query=项目启动会何时召开&top_k=5"
```

**外部入口示例**:
```bash
curl "http://<host>/ir/search?query=项目启动会何时召开&top_k=5"
```

**响应体**:
```json
{
  "query": "项目启动会何时召开",
  "results": [
    {
      "text": "信通公司科技项目启动会将在2025年9月2号召开",
      "score": 0.92,
      "metadata": {
        "filename": "文件1",
        "category": "项目通知",
        "source": "示例数据"
      }
    }
  ],
  "total": 1
}
```

### 2.2 上传PDF文件

**接口名称**: 上传PDF文件  
**接口地址**: `POST /upload`  
**功能说明**: 上传PDF文件并提取文本内容存入向量数据库

**请求方式**: `multipart/form-data`

**请求参数**:
- `file`: PDF文件（必需）

**响应体**:
```json
{
  "status": "success",
  "message": "成功上传 PDF 文件",
  "filename": "document.pdf",
  "pages_processed": 10
}
```

**注意**: 需要安装 PyMuPDF: `pip install PyMuPDF`

### 2.3 添加文档

**接口名称**: 添加文档  
**接口地址**: `POST /add_document`  
**功能说明**: 直接添加文本文档到向量数据库

**请求体**:
```json
{
  "text": "文档文本内容",
  "metadata": {
    "filename": "文档1.txt",
    "category": "技术文档",
    "source": "manual"
  }
}
```

**响应体**:
```json
{
  "status": "success",
  "message": "成功添加文档（长度: 123 字符）",
  "document_id": "uuid"
}
```

### 2.4 健康检查

**接口名称**: 健康检查  
**接口地址**: `GET /health`  
**功能说明**: 检查服务运行状态和数据库连接情况

**响应体**:
```json
{
  "status": "ok",
  "collection_info": {
    "name": "intelligent_retrieval",
    "points_count": 100,
    "vectors_count": 100,
    "config": {
      "size": 1024,
      "distance": "Cosine"
    }
  }
}
```

---

## 3. 常见问题解答助手 (Smart_Assistant_common_QA)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_common_QA`  
**默认端口**: `8002`  
**基础URL**: `http://127.0.0.1:8002`
**外部入口前缀**: `http://<host>/qa`

### 3.1 检索记忆

**接口名称**: 检索记忆  
**接口地址**: `POST /retrieve`  
**功能说明**: 根据查询词检索 Qdrant 数据库中的相似问答对、最近消息摘要和实体关系

**请求体**:
```json
{
  "query": "电机优化算法的主要步骤是什么？"
}
```

**响应体**:
```json
{
  "query": "电机优化算法的主要步骤是什么？",
  "faq_matches": [
    {
      "score": 0.92,
      "question": "电机优化算法的主要步骤",
      "answer": "电机优化算法主要包括以下步骤...",
      "timestamp": "2025-01-01T00:00:00"
    }
  ],
  "latest_messages": [
    {
      "score": 0.85,
      "summary": "最近消息摘要",
      "recent_messages": ["消息1", "消息2"],
      "timestamp": "2025-01-01T00:00:00"
    }
  ],
  "entities_relations": [
    {
      "score": 0.88,
      "entities": ["实体1", "实体2"],
      "relations": ["关系1", "关系2"],
      "timestamp": "2025-01-01T00:00:00"
    }
  ]
}
```

### 3.2 获取所有QA对

**接口名称**: 获取所有QA对  
**接口地址**: `GET /list_qa`  
**功能说明**: 从记忆库中获取所有QA对

**查询参数**:
- `limit`: 返回数量限制（默认 100）

**响应体**:
```json
{
  "total": 50,
  "qa_pairs": [
    {
      "question": "问题内容",
      "answer": "答案内容",
      "source": "qa_pair",
      "timestamp": "2025-01-01T00:00:00"
    }
  ]
}
```

### 3.3 健康检查

**接口名称**: 健康检查  
**接口地址**: `GET /health`  
**功能说明**: 检查服务运行状态和数据库连接情况

**响应体**:
```json
{
  "status": "ok",
  "qdrant_collection": "memories",
  "collection_exists": true,
  "qdrant_host": "127.0.0.1",
  "qdrant_port": 6333
}
```

---

## 4. 模糊检索助手 (Smart_Assistant_blurred_retrieval)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_blurred_retrieval`  
**默认端口**: `8003`  
**基础URL**: `http://127.0.0.1:8003`
**外部入口前缀**: `http://<host>/blurred`

### 4.1 模糊词检索

**接口名称**: 模糊词检索  
**接口地址**: `POST /search`  
**功能说明**: 根据查询词检索数据库中语义最接近的模糊词与近义词组

**请求体**:
```json
{
  "query": "电解槽",
  "top_k": 5
}
```

**响应体**:
```json
{
  "result": [
    {
      "模糊词": "电解槽",
      "近义词组": ["电解装置", "电解反应槽", "电解设备", "电解容器"],
      "相似度": 0.9654
    }
  ],
  "message": null
}
```

### 4.2 添加模糊词

**接口名称**: 添加模糊词  
**接口地址**: `POST /add_word`  
**功能说明**: 添加新的模糊词及其近义词组到词库

**请求体**:
```json
{
  "word": "电解槽",
  "synonyms": ["电解装置", "电解反应槽", "电解设备"]
}
```

**响应体**:
```json
{
  "message": "成功添加模糊词: 电解槽",
  "point_id": "uuid-string"
}
```

### 4.3 删除模糊词

**接口名称**: 删除模糊词  
**接口地址**: `POST /delete_word`  
**功能说明**: 从词库中删除指定的模糊词

**请求体**:
```json
{
  "word": "电解槽"
}
```

**响应体**:
```json
{
  "message": "成功删除模糊词: 电解槽"
}
```

### 4.4 健康检查

**接口名称**: 健康检查  
**接口地址**: `GET /health`  
**功能说明**: 检查服务运行状态和数据库连接情况

**响应体**:
```json
{
  "status": "ok",
  "collection": "blurred_retrieval"
}
```

---

## 5. 模型趋优助手 (Smart_Assistant_model_optimization)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_model_optimization`  
**默认端口**: `8668`  
**基础URL**: `http://127.0.0.1:8668`
**外部入口前缀**: `http://<host>/lora`

模型趋优助手提供基于 LoRA (Low-Rank Adaptation) 技术的模型微调功能，支持对本地 Qwen3 模型进行高效微调。

### 5.1 启动LoRA微调

**接口名称**: 启动LoRA微调  
**接口地址**: `POST /train_lora`  
**功能说明**: 启动 LoRA 微调训练任务（后台异步执行）

**请求体**:
```json
{
  "base_model": "Qwen3-4B",
  "local_model_path": "/home/whuer/data_copilot/Qwen3-4B",
  "train_data_path": "./data/finetune/mem_finetune.json",
  "output_dir": "./backend/lora/adapters",
  "epochs": 3,
  "batch_size": 1,
  "accum_steps": 8,
  "learning_rate": 0.0001,
  "r": 8,
  "alpha": 32,
  "dropout": 0.05,
  "max_length": 1024
}
```

**参数说明**:
- `base_model`: HuggingFace 模型名称（如果未设置 local_model_path）
- `local_model_path`: 本地模型路径（优先使用，避免网络下载）
- `train_data_path`: 训练数据 JSON 文件路径
- `output_dir`: LoRA adapter 输出目录
- `epochs`: 训练轮数
- `batch_size`: 批次大小
- `accum_steps`: 梯度累积步数
- `learning_rate`: 学习率
- `r`: LoRA rank 参数
- `alpha`: LoRA alpha 参数
- `dropout`: Dropout 比率
- `max_length`: 最大序列长度

**响应体**:
```json
{
  "status": "started",
  "message": "✅ LoRA微调任务已启动，请使用 /training_status 接口查看训练进度",
  "output_dir": "./backend/lora/adapters",
  "task_id": "train_1234567890"
}
```

**错误响应**:
```json
{
  "detail": "训练任务正在进行中，请等待完成"
}
```
或
```json
{
  "detail": "训练数据文件不存在: ./data/finetune/mem_finetune.json\n\n💡 解决方案：\n1. 先导出记忆数据：\n   cd Smart_Assistant_model_optimization/backend/scripts\n   python export_memories.py\n\n2. 或者手动指定正确的数据文件路径"
}
```

**前端使用**: 前端界面 (`frontend/finetune_main.py` 或 `frontend/finetune_training.py`) 会自动调用此接口启动训练

### 5.2 获取训练状态

**接口名称**: 获取训练状态  
**接口地址**: `GET /training_status`  
**功能说明**: 获取当前训练状态和指标（包括最终loss值）

**请求示例**:
```bash
curl http://127.0.0.1:8668/training_status
```

**响应体**:
```json
{
  "status": "training",  // "training" | "completed" | "idle"
  "is_training": true,
  "metrics": {
    "training_completed": true,
    "total_epochs": 3,
    "total_samples": 1000,
    "final_loss": 0.5234,
    "training_time": 3600.0,
    "samples_per_second": 0.28,
    "detailed_metrics": {
      "losses": [
        {"step": 1, "epoch": 0.0, "loss": 0.8234},
        {"step": 2, "epoch": 0.1, "loss": 0.7891},
        {"step": 3, "epoch": 0.2, "loss": 0.7543}
      ],
      "learning_rates": [
        {"step": 1, "epoch": 0.0, "learning_rate": 0.0001}
      ],
      "steps": [1, 2, 3]
    }
  },
  "error": null,
  "training_time": 1800.0
}
```

**字段说明**:
- `status`: 训练状态（"training" 训练中, "completed" 已完成, "idle" 空闲）
- `is_training`: 是否正在训练
- `metrics.final_loss`: **最终损失值**（训练完成后）
- `metrics.detailed_metrics.losses`: 每轮每步的 loss 数据列表，包含 `step`（步数）、`epoch`（轮次）、`loss`（损失值）

**前端使用**: 前端界面会定期调用此接口，实时显示训练进度和每轮每步的 loss 数据

### 5.3 获取详细训练指标

**接口名称**: 获取详细训练指标  
**接口地址**: `GET /training_metrics`  
**功能说明**: 获取训练过程中的详细指标，包括每轮每步的 loss 数据（不包含图表，仅数据）

**请求示例**:
```bash
curl http://127.0.0.1:8668/training_metrics
```

**响应体**:
```json
{
  "losses": [
    {
      "step": 1,
      "epoch": 0.0,
      "loss": 0.823456
    },
    {
      "step": 2,
      "epoch": 0.1,
      "loss": 0.789123
    },
    {
      "step": 3,
      "epoch": 0.2,
      "loss": 0.754321
    },
    {
      "step": 4,
      "epoch": 1.0,
      "loss": 0.623456
    },
    {
      "step": 5,
      "epoch": 1.1,
      "loss": 0.589123
    }
  ],
  "learning_rates": [
    {
      "step": 1,
      "epoch": 0.0,
      "learning_rate": 0.0001
    },
    {
      "step": 2,
      "epoch": 0.1,
      "learning_rate": 0.0001
    }
  ],
  "final_loss": 0.523456,
  "training_time": 3600.0,
  "total_samples": 1000,
  "total_epochs": 3
}
```

**字段说明**:
- `losses`: 每轮每步的 loss 数据列表
  - `step`: 训练步数
  - `epoch`: 训练轮次（浮点数，如 0.0 表示第 1 轮，1.0 表示第 2 轮）
  - `loss`: 该步的损失值（保留 6 位小数）
- `learning_rates`: 学习率变化数据
- `final_loss`: **最终损失值**（训练完成后的最后一个 loss）
- `training_time`: 总训练时间（秒）
- `total_samples`: 训练样本总数
- `total_epochs`: 训练轮数

**前端显示**: 
- 前端界面会按轮次分组显示 loss 数据
- 显示每轮每步的详细 loss 表格
- 显示每轮的平均 loss 和最小 loss
- **不绘制 loss 曲线图**，仅以表格形式展示数据
- 突出显示最终 loss 值

**错误响应**:
```json
{
  "detail": "训练指标文件不存在，可能训练尚未完成"
}
```

### 5.4 健康检查

**接口名称**: 健康检查  
**接口地址**: `GET /health`  
**功能说明**: 检查服务运行状态

**响应体**:
```json
{
  "status": "ok",
  "service": "LoRA Fine-tuning API"
}
```

### 前端界面使用

**启动前端**:
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_model_optimization/frontend
streamlit run finetune_main.py
# 或
streamlit run finetune_training.py
```

**前端功能**:
1. **训练监控页面** (`finetune_training.py`):
   - 显示训练状态卡片
   - 显示最终 loss 值
   - 按轮次分组显示每轮每步的 loss 数据表格
   - 显示每轮的平均 loss 和最小 loss
   - 自动刷新（每 5 秒）

2. **主界面** (`finetune_main.py`):
   - 启动微调训练
   - 训练监控标签页：实时显示每轮每步的 loss 数据
   - 效果测试标签页：对比微调前后的模型效果

**Loss 数据显示格式**:
- **最终 Loss**: 显示在页面顶部（大标题）
- **每轮每步详情**: 按轮次分组，每轮显示：
  - 该轮所有步数的 loss 数据表格
  - 该轮平均 Loss 和最小 Loss（指标卡片）
- **完整数据表格**: 可展开查看所有 loss 数据

**注意**: 前端不绘制 loss 曲线图，仅以表格形式展示每轮每步的 loss 数据，便于查看具体数值。

### 训练数据准备

在启动训练前，需要准备训练数据：

```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_model_optimization/backend/scripts
python export_memories.py
```

这会生成 `./data/finetune/mem_finetune.json` 训练数据文件。

### 使用示例

**Python 示例**:
```python
import requests
import time

BASE_URL = "http://127.0.0.1:8668"

# 启动训练
response = requests.post(f"{BASE_URL}/train_lora", json={
    "base_model": "Qwen3-4B",
    "local_model_path": "/home/whuer/data_copilot/Qwen3-4B",
    "train_data_path": "./data/finetune/mem_finetune.json",
    "epochs": 3,
    "batch_size": 1,
    "learning_rate": 0.0001
})
print(response.json())

# 监控训练状态
while True:
    status = requests.get(f"{BASE_URL}/training_status").json()
    print(f"状态: {status['status']}, 正在训练: {status['is_training']}")
    
    if status.get("metrics"):
        final_loss = status["metrics"].get("final_loss")
        if final_loss:
            print(f"最终 Loss: {final_loss:.6f}")
    
    if not status["is_training"]:
        break
    
    time.sleep(5)

# 获取详细指标
metrics = requests.get(f"{BASE_URL}/training_metrics").json()
print(f"最终 Loss: {metrics['final_loss']:.6f}")
print(f"总步数: {len(metrics['losses'])}")
print(f"总轮数: {metrics['total_epochs']}")

# 按轮次查看 loss
for epoch in range(int(metrics['total_epochs'])):
    epoch_losses = [l for l in metrics['losses'] if int(l['epoch']) == epoch]
    if epoch_losses:
        avg_loss = sum(l['loss'] for l in epoch_losses) / len(epoch_losses)
        print(f"第 {epoch + 1} 轮: {len(epoch_losses)} 步, 平均 Loss: {avg_loss:.6f}")
```

**cURL 示例**:
```bash
# 启动训练
curl -X POST http://127.0.0.1:8668/train_lora \
  -H "Content-Type: application/json" \
  -d '{
    "base_model": "Qwen3-4B",
    "local_model_path": "/home/whuer/data_copilot/Qwen3-4B",
    "train_data_path": "./data/finetune/mem_finetune.json",
    "epochs": 3,
    "batch_size": 1,
    "learning_rate": 0.0001
  }'

# 获取训练状态
curl http://127.0.0.1:8668/training_status

# 获取详细指标
curl http://127.0.0.1:8668/training_metrics
```

---

## 6. 性能监控助手 (Smart_Assistant_monitor)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_monitor`  
**默认端口**: `9000`  
**基础URL**: `http://127.0.0.1:9000`
**外部入口前缀**: `http://<host>/monitor`

### 6.1 记录调用性能

**接口名称**: 记录调用性能  
**接口地址**: `POST /api/monitor/record`  
**功能说明**: 记录API调用的性能指标（延迟等）

**请求体**:
```json
{
  "interaction_id": "interaction_001",
  "latency": 1.5,  // 延迟时间（秒），-1 表示调用失败
  "timestamp": "2025-01-01T00:00:00"  // 可选，为空则使用当前时间
}
```

**响应体**:
```json
{
  "status": "ok",
  "message": "record added",
  "record": {
    "interaction_id": "interaction_001",
    "latency": 1.5,
    "timestamp": "2025-01-01T00:00:00"
  }
}
```

### 6.2 获取性能统计

**接口名称**: 获取性能统计  
**接口地址**: `GET /api/monitor/stats`  
**功能说明**: 获取性能统计信息，包括平均延迟、最大延迟、调用频率等

**响应体**:
```json
{
  "total_calls": 100,
  "avg_latency": 1.2,
  "max_latency": 3.5,
  "min_latency": 0.5,
  "call_rate": 10.5,  // 调用频率（次/秒）
  "records": [
    {
      "interaction_id": "interaction_001",
      "latency": 1.5,
      "timestamp": "2025-01-01T00:00:00"
    }
  ]
}
```

---

## 7. 图谱可视化助手 (Smart_Assistant_vision)

**项目路径**: `/home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_vision`  
**默认端口**: `8090`  
**基础URL**: `http://127.0.0.1:8090`
**外部入口前缀**: `http://<host>/vision`

### 7.1 获取图谱数据

**接口名称**: 获取图谱数据  
**接口地址**: `GET /graph_data`  
**功能说明**: 获取 Neo4j 图数据库中的节点和关系数据用于可视化

**查询参数**:
- `limit`: 返回节点数量限制（默认 200）

**响应体**:
```json
{
  "nodes": [
    {
      "id": 1,
      "label": "Entity",
      "title": "实体名称",
      "group": "A"
    }
  ],
  "edges": [
    {
      "from": 1,
      "to": 2,
      "label": "关系类型"
    }
  ],
  "entity_count": 100,
  "relation_count": 150,
  "property_count": 5
}
```

---

## 各子项目启动方式

### Smart_Assistant_chat
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_chat/backend
uvicorn backend:app --host 0.0.0.0 --port 8000 --reload
```

### Smart_Assistant_intelligent_retrieval
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_intelligent_retrieval/backend
uvicorn main:app --host 0.0.0.0 --port 8004 --reload
```

### Smart_Assistant_common_QA
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_common_QA/backend
uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

### Smart_Assistant_blurred_retrieval
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_blurred_retrieval/backend
uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

### Smart_Assistant_model_optimization
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_model_optimization/backend/lora
uvicorn lora_api:app --host 0.0.0.0 --port 8668 --reload
```

### Smart_Assistant_monitor
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_monitor/backend
uvicorn monitor_api:app --host 0.0.0.0 --port 9000 --reload
```

### Smart_Assistant_vision
```bash
cd /home/whuer/data_copilot/Smart_Assistant/Smart_Assistant_vision/backend
uvicorn graph_api:app --host 0.0.0.0 --port 8090 --reload
```

---

## 通用说明

### 错误处理

所有接口在出错时会返回以下格式：

```json
{
  "detail": "错误描述信息"
}
```

常见错误码：
- `400`: 请求参数错误
- `404`: 资源不存在
- `500`: 服务器内部错误
- `503`: 服务不可用（如依赖未安装）

### CORS 配置

所有子项目都配置了 CORS 中间件，允许跨域请求：
- `allow_origins`: `["*"]`
- `allow_methods`: `["*"]`
- `allow_headers`: `["*"]`

### 交互式API文档

每个子项目启动后，可以访问以下地址查看交互式API文档：

- **Swagger UI**: `http://127.0.0.1:{端口}/docs`
- **ReDoc**: `http://127.0.0.1:{端口}/redoc`

---

## 数据模型说明

### ChatRequest (智能交互助手)
```python
{
  "text": "文本内容",           // 可选
  "image": "base64图片",       // 可选
  "audio": "base64音频",       // 可选
  "top_k": 5,                 // 检索数量
  "temperature": 0.0,         // 温度参数
  "user_id": "user001"         // 用户ID
}
```

### SearchRequest (智能检索)
```python
{
  "query": "查询语句",
  "top_k": 5                  // 返回结果数量
}
```

### RetrievalRequest (常见问题解答)
```python
{
  "query": "查询词"
}
```

### AddWordRequest (模糊检索)
```python
{
  "word": "模糊词",
  "synonyms": ["近义词1", "近义词2"]
}
```

### FinetuneRequest (模型趋优)
```python
{
  "base_model": "Qwen3-4B",
  "local_model_path": "/path/to/model",
  "train_data_path": "./data/finetune/mem_finetune.json",
  "output_dir": "./backend/lora/adapters",
  "epochs": 3,
  "batch_size": 1,
  "accum_steps": 8,
  "learning_rate": 0.0001,
  "r": 8,
  "alpha": 32,
  "dropout": 0.05,
  "max_length": 1024
}
```

---

## 使用示例

### Python 示例

```python
import requests

# 智能交互助手 - 对话
BASE_CHAT = "http://127.0.0.1:8000"
response = requests.post(f"{BASE_CHAT}/api/chat", json={
    "text": "你好",
    "user_id": "user001",
    "top_k": 5
})
print(response.json())

# 智能检索助手 - 搜索
BASE_RETRIEVAL = "http://127.0.0.1:8004"
response = requests.get(f"{BASE_RETRIEVAL}/search?query=项目启动会&top_k=5")
print(response.json())

# 模型趋优助手 - 训练状态
BASE_TRAIN = "http://127.0.0.1:8668"
response = requests.get(f"{BASE_TRAIN}/training_status")
print(response.json())
```

### cURL 示例

```bash
# 智能交互助手 - 对话
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好",
    "user_id": "user001",
    "top_k": 5
  }'

# 智能检索助手 - 搜索
curl "http://127.0.0.1:8004/search?query=项目启动会&top_k=5"

# 常见问题解答 - 检索
curl -X POST http://127.0.0.1:8002/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "电机优化算法"}'

### 通过 Nginx 前缀路径访问（外部入口）

```bash
# 智能交互助手 - 对话
curl -X POST http://<host>/chat/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "text": "你好",
    "user_id": "user001",
    "top_k": 5
  }'

# 智能检索助手 - 搜索
curl "http://<host>/ir/search?query=项目启动会&top_k=5"

# 常见问题解答 - 检索
curl -X POST http://<host>/qa/retrieve \
  -H "Content-Type: application/json" \
  -d '{"query": "电机优化算法"}'

# 模糊检索助手 - 模糊词检索
curl -X POST http://<host>/blurred/search \
  -H "Content-Type: application/json" \
  -d '{"query": "电解槽", "top_k": 5}'

# 模型趋优助手 - 训练状态
curl http://<host>/lora/training_status

# 性能监控助手 - 获取性能统计
curl http://<host>/monitor/api/monitor/stats

# 图谱可视化助手 - 获取图谱数据
curl "http://<host>/vision/graph_data?limit=200"
```
```

---

## 注意事项

1. **端口冲突**: 各子项目默认使用不同端口，如遇冲突请修改配置
2. **依赖安装**: 部分功能需要额外依赖（如 PyMuPDF、Whisper等）
3. **数据库连接**: 确保 Qdrant 和 Neo4j 数据库服务正在运行
4. **模型路径**: 模型趋优助手需要本地模型路径，请确保路径正确
5. **数据准备**: 使用检索功能前，需要先添加文档到数据库

---

## 版本信息

- **API版本**: 1.0
- **后端框架**: FastAPI
- **Python版本**: 3.11+
