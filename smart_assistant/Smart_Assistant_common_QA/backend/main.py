# backend/main.py
"""
常见问题解答助手 API
复用 Smart_Assistant_chat 的 Qdrant 数据库，提供 QA 对检索功能
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .schemas import RetrievalRequest, RetrievalResponse
from .retrieval import retrieve_memory

app = FastAPI(
    title="常见问题解答助手 API",
    description="复用交互助手 Qdrant 内存，实现相似问答对检索 / 最近摘要提取 / 实体关系回显",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 添加 CORS 中间件，支持跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境建议指定具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post(
    "/retrieve",
    response_model=RetrievalResponse,
    summary="检索记忆",
    description="根据查询词检索 Qdrant 数据库中的相似问答对、最近消息摘要和实体关系",
    tags=["检索"]
)
def retrieve_endpoint(body: RetrievalRequest):
    """
    检索接口
    
    - **query**: 查询词，例如 "电机优化算法的主要步骤是什么？"
    
    返回三个部分：
    - **faq_matches**: 常见问答对列表
    - **latest_messages**: 最近消息摘要列表
    - **entities_relations**: 实体关系列表
    """
    try:
        if not body.query or not body.query.strip():
            raise HTTPException(status_code=400, detail="查询词不能为空")
        
        data = retrieve_memory(body.query.strip())
        return RetrievalResponse(**data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检索失败: {str(e)}")

@app.get(
    "/list_qa",
    summary="获取所有QA对",
    description="从记忆库中获取所有QA对（包括question/answer格式和data格式的）",
    tags=["检索"]
)
def list_all_qa(limit: int = 100):
    """获取记忆库中的所有QA对"""
    try:
        from .config import settings
        from .qdrant_client_wrapper import memory_client
        from qdrant_client.http import models as qdrant_models
        
        # 直接从 Qdrant 获取所有数据点（不使用向量检索）
        qa_list = []
        seen = set()
        offset = None
        
        # 使用 scroll 方法获取所有数据点
        while len(qa_list) < limit:
            # 每次获取一批数据
            result = memory_client.client.scroll(
                collection_name=settings.QDRANT_COLLECTION,
                limit=min(limit * 2, 100),  # 每次最多100条
                offset=offset,
                with_payload=True,
                with_vectors=False
            )
            
            points = result[0]  # 结果列表
            offset = result[1]  # 下一个偏移量
            
            if not points:
                break  # 没有更多数据
            
            for point in points:
                p = point.payload or {}
                
                # 优先使用 question/answer
                if "question" in p and "answer" in p:
                    qa_key = f"{p.get('question')}|{p.get('answer')}"
                    if qa_key not in seen:
                        seen.add(qa_key)
                        qa_list.append({
                            "question": p.get("question", ""),
                            "answer": p.get("answer", ""),
                            "source": p.get("source", "qa_pair"),
                            "timestamp": p.get("timestamp") or p.get("created_at", "")
                        })
                # 或者使用 data 字段（记忆库中的对话记录）
                elif "data" in p:
                    data_text = p.get("data", "")
                    if data_text:
                        # 清理文本
                        if data_text.startswith("文本："):
                            data_text = data_text[3:].strip()
                        elif data_text.startswith("文本:"):
                            data_text = data_text[3:].strip()
                        
                        # 如果data文本不为空，作为answer
                        if data_text and len(data_text) > 10:  # 至少10个字符
                            qa_key = data_text[:100]  # 使用前100字符作为key
                            if qa_key not in seen:
                                seen.add(qa_key)
                                qa_list.append({
                                    "question": "",  # 没有明确的问题
                                    "answer": data_text[:500],  # 限制长度
                                    "source": p.get("source", "memory"),
                                    "timestamp": p.get("created_at", "")
                                })
                
                if len(qa_list) >= limit:
                    break
            
            if offset is None:
                break  # 没有更多数据
        
        return {
            "total": len(qa_list),
            "qa_pairs": qa_list
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取QA对失败: {str(e)}")

@app.get(
    "/health",
    summary="健康检查",
    description="检查服务运行状态和数据库连接情况",
    tags=["系统"]
)
def health_check():
    """健康检查接口"""
    try:
        from .config import settings
        from .qdrant_client_wrapper import memory_client
        
        # 尝试连接 Qdrant
        collections = memory_client.client.get_collections()
        collection_names = [c.name for c in collections.collections]
        
        return {
            "status": "ok",
            "qdrant_collection": settings.QDRANT_COLLECTION,
            "collection_exists": settings.QDRANT_COLLECTION in collection_names,
            "qdrant_host": settings.QDRANT_HOST,
            "qdrant_port": settings.QDRANT_PORT
        }
    except Exception as e:
        return {
            "status": "error",
            "detail": str(e)
        }
