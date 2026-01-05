# backend/embeddings.py

import torch
from typing import List
from sentence_transformers import SentenceTransformer
from .config import settings

class EmbeddingModel:
    """
    简单封装本地 bge-m3 模型，用于把 text -> embedding (list[float])
    """
    def __init__(self):
        # 假设本地bge-m3是兼容SentenceTransformer的。否则按你实际加载方式改。
        self.model = SentenceTransformer(settings.EMBEDDING_MODEL_PATH)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)

    def encode(self, texts: List[str]) -> List[List[float]]:
        # batch encode
        with torch.no_grad():
            emb = self.model.encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True  # 余弦相似度友好
            )
        # 确保输出是 python list
        return [e.tolist() for e in emb]

# 单例
embedding_model = EmbeddingModel()
