from sentence_transformers import SentenceTransformer
import os

class EmbeddingModel:
    def __init__(self, model_path: str = None):
        # 如果没有提供路径，尝试从环境变量获取
        if not model_path:
            model_path = os.getenv("BGE_M3_PATH") or os.getenv("MODEL_PATH") or os.getenv("EMBEDDING_MODEL_PATH", "")
        # 检查是否包含关键文件
        valid_files = ["config.json", "modules.json", "tokenizer.json"]
        if os.path.exists(model_path) and all(os.path.exists(os.path.join(model_path, f)) for f in valid_files):
            print(f"✅ Loading local model from {model_path}")
            self.model = SentenceTransformer(model_path)
        else:
            print(f"⚠️ Local model invalid or incomplete, downloading from HuggingFace (BAAI/bge-m3)")
            self.model = SentenceTransformer("BAAI/bge-m3")

    def embed_text(self, text: str):
        return self.model.encode([text])[0].tolist()
