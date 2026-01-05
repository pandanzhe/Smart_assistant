# 🕸️ Smart Assistant Vision 图谱接口 API 使用文档

> 本接口文档描述了 **Neo4j 图谱后端 (graph_api.py)** 提供的 REST API，用于智能助手系统中可视化展示知识图谱数据。  
> 系统基于 **FastAPI + Neo4j** 实现，供前端（如 Streamlit 页面）调用。

---

## 📘 基本信息

| 项目 | 内容 |
|------|------|
| **服务名称** | Smart Assistant Vision Graph API |
| **服务说明** | 提供从 Neo4j 数据库中获取节点、关系及统计数据的接口 |
| **运行端口** | 默认 `8090` |
| **数据库连接** | `bolt://127.0.0.1:7687` |
| **认证方式** | `neo4j / test1234`（可在环境变量中覆盖） |

---

## ⚙️ 环境变量配置

可在 `.env` 文件或系统环境变量中设置以下参数：

| 变量名 | 默认值 | 说明 |
|--------|---------|------|
| `NEO4J_URI` | `bolt://127.0.0.1:7687` | Neo4j 数据库连接地址 |
| `NEO4J_USER` | `neo4j` | 登录用户名 |
| `NEO4J_PASSWORD` | `test1234` | 登录密码 |

---

## 🚀 启动方式

在 `backend` 目录下运行：

```bash
uvicorn graph_api:app --host 0.0.0.0 --port 8090 --reload

请求
GET /graph_data

curl -X GET "http://127.0.0.1:8090/graph_data?limit=300"

响应 
{
  "nodes": [
    {
      "id": 123,
      "label": "Entity",
      "title": "科研项目A",
      "group": "A"
    },
    {
      "id": 124,
      "label": "Entity",
      "title": "科研机构B",
      "group": "B"
    }
  ],
  "edges": [
    {
      "from": 123,
      "to": 124,
      "label": "合作"
    }
  ],
  "entity_count": 56,
  "relation_count": 123,
  "property_count": 8
}
