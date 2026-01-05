# backend/qdrant_client_wrapper.py

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from typing import List, Dict, Any
from .config import settings

class MemoryQdrantClient:
    """
    负责连接已有的Qdrant，检索向量
    """
    def __init__(self):
        self.client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
            prefer_grpc=False
        )
        self.collection = settings.QDRANT_COLLECTION

    def search(
        self,
        query_vector: List[float],
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        在现有collection里做相似度检索。
        假设之前插入的向量是默认的 vector space。
        返回结构：[ { "score": float, "payload": {...} }, ... ]
        """
        result = self.client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            limit=top_k,
            with_payload=True,
            with_vectors=False,
            score_threshold=None,  # 我们自己后面用SCORE_THRESHOLD过滤
        )

        hits = []
        for r in result:
            hits.append({
                "score": r.score,
                "payload": r.payload
            })
        return hits

# 单例
memory_client = MemoryQdrantClient()
