# backend/config.py

import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # === Qdrant 连接配置 ===
    QDRANT_HOST: str = "127.0.0.1"                # ✅ 与后端一致，本地运行时使用127.0.0.1
    QDRANT_PORT: int = 6333                       # ✅ 后端中定义的端口
    QDRANT_COLLECTION: str = "memories"           # ✅ 与后端 ensure_collection_1024 使用的名称一致


    # === 向量模型配置 ===
    # 优先使用环境变量，如果没有则使用空字符串（将使用轻量级模型）
    EMBEDDING_MODEL_PATH: str = os.getenv("BGE_M3_PATH") or os.getenv("EMBEDDING_MODEL_PATH", "")  # 本地bge-m3路径（可通过环境变量设置）
    EMBEDDING_DIM: int = 1024  # bge-m3一般是1024维(如果不同请改)

    # === 检索相关 ===
    TOP_K: int = 10  # 返回前k条最相似（增加数量）
    SCORE_THRESHOLD: float = 0.1  # 归一化/余弦相似度过滤阈值（降低阈值，提高召回率）

settings = Settings()
