# backend/qdrant_utils.py
"""
智能检索系统 Qdrant 工具类
使用独立的 Qdrant 实例（端口 6336），避免与其他系统冲突
"""
import os
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from sentence_transformers import SentenceTransformer
import uuid

class QdrantHandler:
    def __init__(self, host=None, port=None, collection_name="intelligent_retrieval"):
        """
        初始化 Qdrant 处理器
        
        Args:
            host: Qdrant 主机地址（默认从环境变量获取，或使用 localhost）
            port: Qdrant 端口（默认从环境变量获取，或使用 6336）
            collection_name: 集合名称（默认 intelligent_retrieval）
        """
        # 优先使用环境变量，否则使用默认值
        # 注意：使用端口 6336，避免与其他系统冲突：
        #   - Smart_Assistant_chat: 6333
        #   - Smart_Assistant_blurred_retrieval: 6335
        #   - Smart_Assistant_intelligent_retrieval: 6336
        self.host = host or os.getenv("QDRANT_HOST", "localhost")
        self.port = port or int(os.getenv("QDRANT_PORT", "6336"))
        self.collection_name = collection_name
        
        # 初始化 Qdrant 客户端（移除不兼容的参数，避免版本冲突）
        self.client = QdrantClient(
            host=self.host,
            port=self.port
        )
        
        # 使用本地 bge-m3 模型（如果存在），否则使用轻量级模型
        # 优先使用环境变量，如果没有则尝试默认路径
        default_model_path = os.getenv("BGE_M3_PATH") or os.getenv("EMBEDDING_MODEL_PATH", "")
        embedding_model_path = default_model_path if default_model_path else ""
        
        # 检查本地 bge-m3 模型是否存在
        if os.path.exists(embedding_model_path) and os.path.exists(os.path.join(embedding_model_path, "config.json")):
            print(f"✅ 使用本地 BGE-M3 模型: {embedding_model_path}")
            self.embedding_model = SentenceTransformer(embedding_model_path)
            self.embedding_dim = 1024  # bge-m3 是 1024 维
        else:
            print(f"⚠️  本地模型不存在，尝试使用轻量级模型（需要网络连接）")
            print(f"💡 提示：建议使用本地 bge-m3 模型，路径: {embedding_model_path}")
            try:
                # 尝试使用轻量级模型（如果网络可用）
                self.embedding_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
                self.embedding_dim = 384  # all-MiniLM-L6-v2 是 384 维
            except Exception as e:
                print(f"❌ 无法加载模型: {e}")
                print(f"💡 请确保网络连接正常，或使用本地 bge-m3 模型")
                raise
        
        self._init_collection()

    def _init_collection(self):
        """初始化集合，如果不存在则创建"""
        collections = self.client.get_collections()
        collection_names = [c.name for c in collections.collections]
        
        if self.collection_name not in collection_names:
            # 使用模型的向量维度
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=self.embedding_dim, distance=Distance.COSINE)
            )
            print(f"✅ 创建集合 '{self.collection_name}' (向量维度: {self.embedding_dim})")
        else:
            # 检查现有集合的维度是否匹配
            try:
                info = self.client.get_collection(self.collection_name)
                existing_dim = info.config.params.vectors.size
                if existing_dim != self.embedding_dim:
                    print(f"⚠️  警告: 集合维度不匹配！")
                    print(f"   集合维度: {existing_dim}, 模型维度: {self.embedding_dim}")
                    print(f"   建议删除集合并重新创建，或使用匹配的模型")
            except Exception as e:
                print(f"⚠️  无法检查集合信息: {e}")

    def add_document(self, doc_text: str, metadata: dict):
        vector = self.embedding_model.encode(doc_text).tolist()
        point = PointStruct(id=str(uuid.uuid4()), vector=vector, payload={"text": doc_text, **metadata})
        self.client.upsert(collection_name=self.collection_name, points=[point])

    def search(self, query: str, top_k: int = 5):
        """
        搜索文档
        
        Args:
            query: 查询语句
            top_k: 返回最相似的前 k 个结果
            
        Returns:
            列表，包含文档文本和相似度分数
        """
        query_vec = self.embedding_model.encode(query).tolist()
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vec,
            limit=top_k
        )
        return [{
            "text": r.payload.get("text", ""),
            "score": round(float(r.score), 4),
            "metadata": {k: v for k, v in r.payload.items() if k != "text"}
        } for r in results]
    
    def get_collection_info(self):
        """获取集合信息"""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "points_count": info.points_count,
                "vectors_count": info.vectors_count,
                "config": {
                    "size": info.config.params.vectors.size,
                    "distance": info.config.params.vectors.distance
                }
            }
        except Exception as e:
            return {"error": str(e)}
