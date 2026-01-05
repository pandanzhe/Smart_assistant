# backend/main.py
"""
智能检索系统后端 API
提供文档检索、文档上传等功能
"""
from fastapi import FastAPI, Query, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from backend.qdrant_utils import QdrantHandler
import os

# 可选导入 PyMuPDF（PDF 处理）
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    fitz = None
    HAS_PYMUPDF = False
    print("⚠️  PyMuPDF 未安装，PDF 上传功能将不可用")
    print("💡 安装命令: pip install PyMuPDF")

app = FastAPI(
    title="智能检索系统 API",
    description="基于 Qdrant 向量数据库的智能文档检索服务",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化 Qdrant 处理器
qdrant = QdrantHandler()

# ==================== 请求/响应模型 ====================

class SearchRequest(BaseModel):
    """搜索请求"""
    query: str
    top_k: int = 5

class SearchResult(BaseModel):
    """搜索结果项"""
    text: str
    score: float
    metadata: dict = {}

class SearchResponse(BaseModel):
    """搜索响应"""
    query: str
    results: List[SearchResult]
    total: int

class AddDocumentRequest(BaseModel):
    """添加文档请求"""
    text: str
    metadata: dict = {}

class AddDocumentResponse(BaseModel):
    """添加文档响应"""
    status: str
    message: str
    document_id: Optional[str] = None

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    collection_info: dict

# ==================== API 端点 ====================

@app.get(
    "/search",
    response_model=SearchResponse,
    summary="搜索文档",
    description="根据查询语句检索最相似的文档",
    tags=["检索"]
)
def search_docs(
    query: str = Query(..., description="查询语句", example="项目启动会何时召开？"),
    top_k: int = Query(5, ge=1, le=50, description="返回结果数量", example=5)
):
    """
    搜索文档接口
    
    - **query**: 查询语句，例如 "项目启动会何时召开？"
    - **top_k**: 返回最相似的前 k 个结果，默认 5，范围 1-50
    
    返回最相似的文档列表，包含文档文本、相似度分数和元数据。
    """
    try:
        if not query or not query.strip():
            raise HTTPException(status_code=400, detail="查询语句不能为空")
        
        results = qdrant.search(query.strip(), top_k)
        return SearchResponse(
            query=query,
            results=[SearchResult(**r) for r in results],
            total=len(results)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")

@app.post(
    "/upload",
    summary="上传 PDF 文件",
    description="上传 PDF 文件并提取文本内容存入向量数据库",
    tags=["文档管理"]
)
async def upload_pdf(file: UploadFile = File(..., description="PDF 文件")):
    """
    上传 PDF 文件接口
    
    - **file**: PDF 文件（multipart/form-data）
    
    系统会自动提取 PDF 每页的文本内容，并存入向量数据库。
    """
    # 检查 PyMuPDF 是否可用
    if not HAS_PYMUPDF:
        raise HTTPException(
            status_code=503,
            detail="PDF 处理功能不可用：PyMuPDF 未安装。请运行: pip install PyMuPDF"
        )
    
    try:
        if not file.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="只支持 PDF 文件")
        
        contents = await file.read()
        pdf = fitz.open(stream=contents, filetype="pdf")
        
        page_count = 0
        for page_num, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()
            if text:
                qdrant.add_document(
                    doc_text=text,
                    metadata={
                        "filename": file.filename,
                        "page_number": page_num,
                        "file_type": "pdf",
                        "source": "upload"
                    }
                )
                page_count += 1
        
        pdf.close()
        
        return {
            "status": "success",
            "message": f"成功上传 PDF 文件",
            "filename": file.filename,
            "pages_processed": page_count
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")

@app.post(
    "/add_document",
    response_model=AddDocumentResponse,
    summary="添加文档",
    description="直接添加文本文档到向量数据库",
    tags=["文档管理"]
)
def add_document(req: AddDocumentRequest):
    """
    添加文档接口
    
    - **text**: 文档文本内容，必填
    - **metadata**: 文档元数据（可选），例如文件名、作者、标签等
    
    系统会自动生成文档的向量表示并存储到 Qdrant 数据库。
    """
    try:
        if not req.text or not req.text.strip():
            raise HTTPException(status_code=400, detail="文档文本不能为空")
        
        qdrant.add_document(
            doc_text=req.text.strip(),
            metadata=req.metadata or {}
        )
        
        return AddDocumentResponse(
            status="success",
            message=f"成功添加文档（长度: {len(req.text)} 字符）"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加文档失败: {str(e)}")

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
    try:
        collection_info = qdrant.get_collection_info()
        return HealthResponse(
            status="ok",
            collection_info=collection_info
        )
    except Exception as e:
        return HealthResponse(
            status="error",
            collection_info={"error": str(e)}
        )

