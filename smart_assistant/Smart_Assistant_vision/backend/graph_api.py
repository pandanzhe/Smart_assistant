# backend/graph_api.py
# ======================================================
# Neo4j 图谱后端接口（供 Streamlit 调用）
# ======================================================
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from pydantic import BaseModel
import os

# ======================================================
# 基本配置（与智能交互助手保持一致）
# ======================================================
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "test1234")

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

# ======================================================
# FastAPI 初始化
# ======================================================
app = FastAPI(title="Smart Assistant Vision Graph API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ======================================================
# 数据模型
# ======================================================
class GraphResponse(BaseModel):
    nodes: list
    edges: list
    entity_count: int
    relation_count: int
    property_count: int

class StatisticsResponse(BaseModel):
    entity_count: int
    relation_count: int
    property_count: int

# ======================================================
# 获取图谱数据
# ======================================================
@app.get("/graph_data", response_model=GraphResponse)
def get_graph_data(limit: int = 200):
    with driver.session() as session:
        # 获取节点和关系
        result = session.run("""
            MATCH (a)-[r]->(b)
            RETURN a, r, b
            LIMIT $limit
        """, limit=limit)

        nodes = {}
        edges = []

        for record in result:
            a = record["a"]
            b = record["b"]
            r = record["r"]

            # 添加节点
            if a.id not in nodes:
                nodes[a.id] = {"id": a.id, "label": list(a.labels)[0], "title": a.get("key", a.get("title", "entity")), "group": "A"}
            if b.id not in nodes:
                nodes[b.id] = {"id": b.id, "label": list(b.labels)[0], "title": b.get("key", b.get("title", "entity")), "group": "B"}

            # 添加边
            edges.append({
                "from": a.id,
                "to": b.id,
                "label": r.type,
            })

        # 统计数量
        entity_count = session.run("MATCH (n:Entity) RETURN count(n) AS c").single()["c"]
        relation_count = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
        property_count = session.run("MATCH (n) RETURN avg(size(keys(n))) AS c").single()["c"]

        return GraphResponse(
            nodes=list(nodes.values()),
            edges=edges,
            entity_count=entity_count,
            relation_count=relation_count,
            property_count=int(property_count) if property_count else 0,
        )

# ======================================================
# 获取图谱统计信息
# ======================================================
@app.get("/statistics", response_model=StatisticsResponse)
def get_statistics():
    """获取图谱统计信息（不包含节点和边数据，仅返回统计数据）"""
    try:
        with driver.session() as session:
            # 统计数量
            entity_count = session.run("MATCH (n:Entity) RETURN count(n) AS c").single()["c"]
            relation_count = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            property_count_result = session.run("MATCH (n) RETURN avg(size(keys(n))) AS c").single()
            property_count = property_count_result["c"] if property_count_result["c"] is not None else 0

            return StatisticsResponse(
                entity_count=entity_count or 0,
                relation_count=relation_count or 0,
                property_count=int(property_count) if property_count else 0,
            )
    except Exception as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=f"获取统计信息失败: {str(e)}")

# ======================================================
# 启动命令
# ======================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8090)
