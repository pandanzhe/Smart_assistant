# backend/qdrant_init.py
from qdrant_client import QdrantClient
from qdrant_client.http import models
import os
import uuid

# Qdrant 连接地址：优先使用环境变量，Docker 环境使用服务名，本地使用端口 6335
# 注意：交互助手使用 6333，模糊检索系统使用 6335，避免端口冲突
QDRANT_URL = os.getenv("QDRANT_URL")
if not QDRANT_URL:
    # 在 Docker 环境中，使用服务名（内部端口6333）；本地环境使用 localhost:6335
    QDRANT_URL = "http://qdrant:6333" if os.path.exists("/.dockerenv") else "http://localhost:6335"

QDRANT_PATH = QDRANT_URL
COLLECTION_NAME = "blurred_retrieval"  # 统一集合名称

def init_qdrant():
    """初始化 Qdrant 数据库"""
    client = QdrantClient(url=QDRANT_PATH)
    collections = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME not in collections:
        client.recreate_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(size=1024, distance=models.Distance.COSINE),
        )
        print(f"✅ Created collection: {COLLECTION_NAME}")
    else:
        print(f"✅ Collection already exists: {COLLECTION_NAME}")
    return client

def add_word(client: QdrantClient, word: str, synonyms: list, vector: list):
    """添加模糊词"""
    point_id = str(uuid.uuid4())
    payload = {"word": word, "synonyms": synonyms}
    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[models.PointStruct(id=point_id, vector=vector, payload=payload)]
    )
    return point_id

def delete_word(client: QdrantClient, word: str):
    """删除模糊词"""
    # 按 payload.word 匹配删除
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[models.FieldCondition(
                    key="word",
                    match=models.MatchValue(value=word)
                )]
            )
        )
    )
    return True

if __name__ == "__main__":
    """直接运行此脚本以初始化数据库"""
    print(f"🔗 Connecting to Qdrant at {QDRANT_PATH}...")
    client = init_qdrant()
    print(f"✅ Qdrant initialization completed!")
    print(f"📊 Collection name: {COLLECTION_NAME}")
