#!/usr/bin/env python3
"""
向 Qdrant 添加 QA 对的脚本
用法：python add_qa_pair.py
"""

import uuid
import os
from datetime import datetime, timezone
from typing import List, Dict, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sentence_transformers import SentenceTransformer
import torch

# 配置（与 Smart_Assistant_chat 共用）
QDRANT_HOST = os.getenv("QDRANT_HOST", "127.0.0.1")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "memories")
# 优先使用环境变量，如果没有则使用空字符串（将使用轻量级模型）
EMBEDDING_MODEL_PATH = os.getenv("BGE_M3_PATH") or os.getenv("EMBEDDING_MODEL_PATH", "")
VECTOR_DIM = 1024


class QAPairAdder:
    """QA 对添加器"""
    
    def __init__(self):
        """初始化 Qdrant 客户端和嵌入模型"""
        # 初始化 Qdrant 客户端
        self.client = QdrantClient(
            host=QDRANT_HOST,
            port=QDRANT_PORT,
            prefer_grpc=False
        )
        self.collection = QDRANT_COLLECTION
        
        # 初始化嵌入模型
        print(f"🔗 加载嵌入模型: {EMBEDDING_MODEL_PATH}")
        self.embedding_model = SentenceTransformer(EMBEDDING_MODEL_PATH)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.embedding_model.to(self.device)
        print(f"✅ 模型加载完成（设备: {self.device}）")
        
        # 检查集合是否存在
        self._ensure_collection()
    
    def _ensure_collection(self):
        """确保集合存在"""
        collections = self.client.get_collections()
        collection_names = [c.name for c in collections.collections]
        
        if self.collection not in collection_names:
            print(f"⚠️  集合 '{self.collection}' 不存在，正在创建...")
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=models.VectorParams(
                    size=VECTOR_DIM,
                    distance=models.Distance.COSINE
                )
            )
            print(f"✅ 集合 '{self.collection}' 创建成功")
        else:
            print(f"✅ 集合 '{self.collection}' 已存在")
    
    def _generate_vector(self, text: str) -> List[float]:
        """生成文本向量"""
        with torch.no_grad():
            emb = self.embedding_model.encode(
                [text],
                convert_to_numpy=True,
                normalize_embeddings=True
            )
        return emb[0].tolist()
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳（ISO 格式）"""
        return datetime.now(timezone.utc).isoformat()
    
    def add_qa_pair(
        self,
        question: str,
        answer: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        添加单个 QA 对
        
        Args:
            question: 问题
            answer: 答案
            metadata: 额外的元数据（可选）
        
        Returns:
            point_id: 向量点ID
        """
        if not question or not answer:
            raise ValueError("问题和答案不能为空")
        
        # 生成向量（使用 question + answer 的组合）
        combined_text = f"{question} {answer}"
        vector = self._generate_vector(combined_text)
        
        # 构建 payload
        payload = {
            "question": question,
            "answer": answer,
            "timestamp": self._get_timestamp(),
            "source": "qa_pair",  # 标记来源
            "user_id": metadata.get("user_id", "default") if metadata else "default"
        }
        
        # 添加额外的元数据
        if metadata:
            for key, value in metadata.items():
                if key not in ["question", "answer", "timestamp"]:
                    payload[key] = value
        
        # 生成点ID
        point_id = str(uuid.uuid4())
        
        # 添加到 Qdrant
        self.client.upsert(
            collection_name=self.collection,
            points=[
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload
                )
            ]
        )
        
        return point_id
    
    def add_qa_pairs_batch(
        self,
        qa_pairs: List[Dict[str, str]],
        metadata: Optional[Dict] = None
    ) -> List[str]:
        """
        批量添加 QA 对
        
        Args:
            qa_pairs: QA 对列表，格式 [{"question": "...", "answer": "..."}, ...]
            metadata: 额外的元数据（可选）
        
        Returns:
            point_ids: 向量点ID列表
        """
        points = []
        point_ids = []
        
        print(f"📝 开始批量添加 {len(qa_pairs)} 个 QA 对...")
        
        for i, qa in enumerate(qa_pairs, 1):
            question = qa.get("question", "")
            answer = qa.get("answer", "")
            
            if not question or not answer:
                print(f"⚠️  跳过第 {i} 个 QA 对（问题或答案为空）")
                continue
            
            # 生成向量
            combined_text = f"{question} {answer}"
            vector = self._generate_vector(combined_text)
            
            # 构建 payload
            payload = {
                "question": question,
                "answer": answer,
                "timestamp": self._get_timestamp(),
                "source": "qa_pair",
                "user_id": metadata.get("user_id", "default") if metadata else "default"
            }
            
            if metadata:
                for key, value in metadata.items():
                    if key not in ["question", "answer", "timestamp"]:
                        payload[key] = value
            
            # 生成点ID
            point_id = str(uuid.uuid4())
            point_ids.append(point_id)
            
            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload
                )
            )
            
            if i % 10 == 0:
                print(f"  已处理 {i}/{len(qa_pairs)} 个 QA 对...")
        
        # 批量插入
        if points:
            self.client.upsert(
                collection_name=self.collection,
                points=points
            )
            print(f"✅ 成功添加 {len(points)} 个 QA 对")
        
        return point_ids


def main():
    """主函数：示例用法"""
    print("=" * 60)
    print("🚀 QA 对添加工具")
    print("=" * 60)
    print(f"📡 Qdrant: {QDRANT_HOST}:{QDRANT_PORT}")
    print(f"📚 集合: {QDRANT_COLLECTION}\n")
    
    # 初始化添加器
    adder = QAPairAdder()
    
    # 示例 QA 对
    sample_qa_pairs = [
        {
            "question": "如何优化电机经济性？",
            "answer": "可以使用强化学习算法，通过最小化损耗指标实现参数搜索优化。主要步骤包括：1) 定义状态空间和动作空间；2) 设计奖励函数；3) 使用 DQN 或 PPO 算法训练；4) 评估优化效果。"
        },
        {
            "question": "强化学习在电机优化中的关键是什么？",
            "answer": "主要在于设计合理的奖励函数与参数约束。奖励函数应该同时考虑效率和经济性，参数约束需要确保电机运行在安全范围内。"
        },
        {
            "question": "电机优化算法的主要步骤是什么？",
            "answer": "电机优化算法的主要步骤包括：1) 建立数学模型；2) 定义优化目标函数；3) 设置约束条件；4) 选择优化算法（如遗传算法、粒子群优化、强化学习等）；5) 执行优化并评估结果。"
        },
        {
            "question": "什么是 MotorEnv 环境？",
            "answer": "MotorEnv 是一个用于电机优化的强化学习环境，它封装了电机的物理模型和优化任务，提供了标准的 Gym 接口。通过 MotorEnv，可以方便地使用各种强化学习算法进行电机参数优化。"
        },
        {
            "question": "vb_algorithm 是什么？",
            "answer": "vb_algorithm 是一种用于电机优化的变分贝叶斯算法，它可以输出 Gfe 和 Gpfe 等损耗指标。该算法通过变分推理方法，在考虑参数不确定性的同时进行优化。"
        }
    ]
    
    # 批量添加
    print("\n" + "=" * 60)
    print("📝 开始添加示例 QA 对")
    print("=" * 60)
    
    point_ids = adder.add_qa_pairs_batch(
        sample_qa_pairs,
        metadata={"source": "example", "user_id": "default"}
    )
    
    print("\n" + "=" * 60)
    print("✅ 添加完成")
    print("=" * 60)
    print(f"📊 成功添加 {len(point_ids)} 个 QA 对")
    print(f"📝 Point IDs: {point_ids[:3]}..." if len(point_ids) > 3 else f"📝 Point IDs: {point_ids}")


if __name__ == "__main__":
    main()

