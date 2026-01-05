# backend/main.py
"""
模糊检索助手 API 服务
提供模糊词检索、添加、删除等功能
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models
from .embedding_model import EmbeddingModel
from .qdrant_init import init_qdrant, COLLECTION_NAME, add_word, delete_word
import os

# FastAPI 应用配置
app = FastAPI(
    title="模糊检索助手 API",
    description="基于 Qdrant 向量数据库和 BGE-M3 嵌入模型的模糊词检索服务",
    version="1.0.0",
    docs_url="/docs",  # Swagger UI 文档地址
    redoc_url="/redoc"  # ReDoc 文档地址
)

# 添加 CORS 中间件，支持跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境建议指定具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 模型路径：优先使用环境变量，如果在 Docker 中则使用挂载路径
# 优先使用 BGE_M3_PATH，然后是 MODEL_PATH，最后是默认路径
model_path = os.getenv("BGE_M3_PATH") or os.getenv("MODEL_PATH") or os.getenv("EMBEDDING_MODEL_PATH", "")
if not model_path or not os.path.exists(model_path):
    # Docker 环境中的路径
    if os.path.exists("/app/bge-m3"):
        model_path = "/app/bge-m3"
    elif not model_path:
        # 如果没有设置环境变量，使用空字符串（将使用轻量级模型）
        model_path = ""

model = EmbeddingModel(model_path)
client = init_qdrant()

# ==================== 请求/响应模型 ====================

class SearchRequest(BaseModel):
    """模糊词检索请求"""
    query: str = Field(..., description="查询词", example="电解槽")
    top_k: int = Field(5, ge=1, le=100, description="返回结果数量", example=5)

class SearchResult(BaseModel):
    """检索结果项"""
    模糊词: str = Field(..., description="模糊词", example="电解槽")
    近义词组: List[str] = Field(..., description="近义词组", example=["电解装置", "电解反应槽"])
    相似度: float = Field(..., description="相似度分数", example=0.9654)

class SearchResponse(BaseModel):
    """模糊词检索响应"""
    result: List[SearchResult] = Field(..., description="检索结果列表")
    message: Optional[str] = Field(None, description="提示信息")

class AddWordRequest(BaseModel):
    """添加模糊词请求"""
    word: str = Field(..., description="模糊词（主词）", example="电解槽")
    synonyms: List[str] = Field(default_factory=list, description="近义词组", example=["电解装置", "电解反应槽"])

class AddWordResponse(BaseModel):
    """添加模糊词响应"""
    message: str = Field(..., description="操作结果消息", example="成功添加模糊词: 电解槽")
    point_id: str = Field(..., description="向量点ID", example="uuid-string")

class DeleteWordRequest(BaseModel):
    """删除模糊词请求"""
    word: str = Field(..., description="要删除的模糊词", example="电解槽")

class DeleteWordResponse(BaseModel):
    """删除模糊词响应"""
    message: str = Field(..., description="操作结果消息", example="成功删除模糊词: 电解槽")

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(..., description="服务状态", example="ok")
    collection: str = Field(..., description="集合名称", example="blurred_retrieval")

# ==================== API 接口 ====================

@app.post(
    "/search",
    response_model=SearchResponse,
    summary="模糊词检索",
    description="根据查询词检索数据库中语义最接近的模糊词与近义词组",
    tags=["检索"]
)
def search_text(req: SearchRequest):
    """
    模糊词检索接口
    
    - **query**: 查询词，例如 "电解槽"
    - **top_k**: 返回结果数量，默认 5，范围 1-100
    
    返回相似度最高的模糊词及其近义词组。
    """
    try:
        vector = model.embed_text(req.query)
        results = client.search(
            collection_name=COLLECTION_NAME,
            query_vector=vector,
            limit=req.top_k,
        )

        if not results:
            return SearchResponse(result=[], message="未检索到结果")

        rows = []
        for r in results:
            payload = r.payload
            score = r.score
            rows.append(SearchResult(
                模糊词=payload.get("word", ""),
                近义词组=payload.get("synonyms", []),
                相似度=round(score, 4)
            ))
        return SearchResponse(result=rows)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检索失败: {str(e)}")

@app.post(
    "/add_word",
    response_model=AddWordResponse,
    summary="添加模糊词",
    description="添加新的模糊词及其近义词组到词库",
    tags=["词库管理"]
)
def add_word_endpoint(req: AddWordRequest):
    """
    添加模糊词接口
    
    - **word**: 模糊词（主词），必填
    - **synonyms**: 近义词组列表，可选
    
    系统会自动生成模糊词的向量表示并存储到 Qdrant 数据库。
    """
    try:
        if not req.word or not req.word.strip():
            raise HTTPException(status_code=400, detail="模糊词不能为空")
        
        vector = model.embed_text(req.word)
        point_id = add_word(client, req.word.strip(), req.synonyms, vector)
        return AddWordResponse(
            message=f"成功添加模糊词: {req.word}",
            point_id=point_id
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加失败: {str(e)}")

@app.post(
    "/delete_word",
    response_model=DeleteWordResponse,
    summary="删除模糊词",
    description="从词库中删除指定的模糊词",
    tags=["词库管理"]
)

def delete_word_endpoint(req: DeleteWordRequest):
    """
    删除模糊词接口
    
    - **word**: 要删除的模糊词，必填
    
    系统会从 Qdrant 数据库中删除匹配该模糊词的所有记录。
    """
    try:
        if not req.word or not req.word.strip():
            raise HTTPException(status_code=400, detail="模糊词不能为空")
        
        delete_word(client, req.word.strip())
        return DeleteWordResponse(message=f"成功删除模糊词: {req.word}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")

@app.get(
    "/health",
    response_model=HealthResponse,
    summary="健康检查",
    description="检查服务运行状态和数据库连接情况",
    tags=["系统"]
)
def health_check():
    """
    健康检查接口
    
    用于检查 API 服务是否正常运行，以及 Qdrant 数据库连接状态。
    """
    return HealthResponse(status="ok", collection=COLLECTION_NAME)
