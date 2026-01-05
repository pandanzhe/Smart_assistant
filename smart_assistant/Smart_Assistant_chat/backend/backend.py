# backend.py
# ============================================================
# Mem0G 后端（完整版 / 单文件）
# 适配你的实际环境：
# - 本地嵌入：/home/whuer/data_copilot/bge-m3
# - Qdrant：  本机 127.0.0.1:6333，只用 collection=memories (dim=1024)
# - Neo4j：   bolt://127.0.0.1:7687    （旧语法，Neo4j < 4.x 也能跑）
# - LLM：     你的 Qwen3_omni openai 格式接口
# - 前端：    你刚刚的 streamlit 前端（/api/chat, /api/memory_status, /add_multimodal/...）
# ============================================================

import os
import re
import json
import base64
import io
import hashlib
import logging
from datetime import datetime, timezone
from typing import List, Optional, Literal, Dict, Any

import numpy as np
import torch
from PIL import Image
import easyocr
try:
    from faster_whisper import WhisperModel
    HAS_FASTER_WHISPER = True
except ImportError:
    HAS_FASTER_WHISPER = False
    WhisperModel = None

from fastapi import (
    FastAPI,
    Query,
    HTTPException,
    UploadFile,
    File,
    Body,
)
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ====== 存储相关 ======
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    PointIdsList,
    Filter,
    FieldCondition,
    MatchValue,
)
from neo4j import GraphDatabase

# ====== 尝试导入可选模块（有就用，没有就兜底） ======
try:
    from mem0 import Memory
except Exception:
    Memory = None

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

# 可选 ASR / OCR
try:
    import speech_recognition as sr
except Exception:
    sr = None

try:
    import pytesseract
    from PIL import Image
except Exception:
    pytesseract = None
    Image = None

# ------------------------------------------------------------
# 日志
# ------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mem0g-backend")

# 可选音频处理库（Python 3.13 中 audioop 被移除，pydub 可能不可用）
try:
    from pydub import AudioSegment
    HAS_PYDUB = True
except (ImportError, ModuleNotFoundError) as e:
    AudioSegment = None
    HAS_PYDUB = False
    logger.warning(f"⚠️  pydub 不可用（Python 3.13 中 audioop 被移除）: {e}")
    logger.info("💡 提示：使用 data_copilot 环境（Python 3.11）可避免此问题")

# ============================================================
# 全局配置
# ==========================================================
# 默认路径：/home/whuer/data_copilot/bge-m3
DEFAULT_BGE_M3_PATH = "/home/whuer/data_copilot/bge-m3"
LOCAL_BGE_M3_PATH = os.getenv("BGE_M3_PATH") or os.getenv("EMBEDDING_MODEL_PATH") or os.getenv("MODEL_PATH", "")
# 如果环境变量未设置，且默认路径存在，则使用默认路径
if not LOCAL_BGE_M3_PATH and os.path.exists(DEFAULT_BGE_M3_PATH):
    LOCAL_BGE_M3_PATH = DEFAULT_BGE_M3_PATH
    logger.info(f"💡 使用默认 BGE-M3 模型路径: {LOCAL_BGE_M3_PATH}")  
QWEN_OMNI_BASE = os.getenv("QWEN_API_BASE", "https://poised-royal-5423-2003.east3.casdao.com:2004")
QWEN_OMNI_MODEL = "Qwen3_omni"
QWEN_OMNI_API_KEY = os.getenv("QWEN_API_KEY", "none")  

# 只要这个 1024 的库
QDRANT_HOST = os.getenv("QDRANT_HOST", "127.0.0.1")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "memories")  # ✅ 就用这个


NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "test1234")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

MEMORY_PREVIEW_LEN = 60
MIN_CONFIDENCE = 0.7
DEFAULT_USER_ID = "default"  # 给 /api/chat 用的，如果前端没传用户就用它

# ============================================================
# 小工具
# ============================================================

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _norm_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def make_content_hash(s: str) -> str:
    return hashlib.sha256(_norm_text(s).encode("utf-8")).hexdigest()

_CIT_PAT = re.compile(r"\[\d+\]")
def _strip_citations(s: str) -> str:
    return _CIT_PAT.sub("", s or "")

def pair_hash(q: str, a: str, key: Optional[str] = None) -> str:
    base = f"问题：{q or ''}\n答案：{_strip_citations(a or '')}\nkey={key or ''}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()

def make_pair_id(q: str, a: str, key: Optional[str]) -> str:
    h = pair_hash(q, a, key)
    return f"qa_{h[:24]}"

# ============================================================
# Qdrant 工具（只用 1024 的 collection: memories）
# ============================================================

def ensure_collection_1024(client: QdrantClient, name: str):
    """
    确保只创建 1024 的 collection，不再创建 1536 的。
    """
    try:
        coll = client.get_collection(name)
        # 已经有了就不用动
        return
    except Exception:
        # 没有就建
        client.recreate_collection(
            collection_name=name,
            vectors_config={
                "size": 1024,
                "distance": "Cosine",
            },
        )
        logger.info(f"✅ created qdrant collection: {name} (dim=1024)")


def qdrant_scroll_all(client: QdrantClient, name: str, flt: Optional[Filter] = None, limit: int = 2000):
    """
    一个简单 scroll，兼容你后面要做统计的接口
    """
    offset = None
    while True:
        res, offset = client.scroll(
            collection_name=name,
            scroll_filter=flt,
            limit=limit,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for p in res:
            yield p
        if offset is None:
            break

# ============================================================
# 1) Graph 客户端（我们自己管）
# ============================================================

class GraphClient:
    """
    我们自己控制 Neo4j，不让 mem0 来控制，这样就不会再出现
    `'NoneType' object has no attribute 'on_neo4j_error'`
    而且我们用兼容旧版本 Neo4j 的语法。
    """
    def __init__(self):
        self.uri = NEO4J_URI
        self.user = NEO4J_USER
        self.password = NEO4J_PASSWORD
        self.database = NEO4J_DATABASE
        self.driver = None
        try:
            self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            self.driver.verify_connectivity()
            self.ensure_indexes()
            logger.info("✅ Neo4j connected")
        except Exception as e:
            logger.warning(f"⚠️ Neo4j init failed: {e}")
            self.driver = None

    def ensure_indexes(self):
        """
        你现在的 Neo4j 报：
        Invalid input 'm': expected 'r/R'
        说明它不支持
          CREATE CONSTRAINT xxx IF NOT EXISTS FOR (m:Memory) ...
        这是 4.x/5.x 的写法
        我们这里退回到 3.x 那种写法
        """
        if not self.driver:
            return
        # 老语法：CREATE CONSTRAINT ON (m:Memory) ASSERT m.content_hash IS UNIQUE
        cyphers = [
            "CREATE CONSTRAINT ON (m:Memory) ASSERT m.content_hash IS UNIQUE",
            "CREATE INDEX ON :Entity(key)",
        ]
        with self.driver.session() as s:
            for c in cyphers:
                try:
                    s.run(c)
                except Exception as e:
                    # 老版本 create constraint 多次会报错，我们忽略
                    logger.warning(f"ensure_indexes warn: {e}")

    def upsert_memory(
        self,
        user_id: str,
        *,
        content_hash: str,
        text: str,
        key: Optional[str],
        source: str,
        created_at: str,
        title: Optional[str] = None,
    ):
        if not self.driver:
            return
        title = title or (text.splitlines()[0][:40] if text else "memory")
        preview = " ".join((text or "").split())[:MEMORY_PREVIEW_LEN]
        cypher = """
        MERGE (u:User {id:$user_id})
        MERGE (m:Memory {content_hash:$content_hash})
          ON CREATE SET m.text=$text,
                        m.key=$key,
                        m.source=$source,
                        m.created_at=$created_at,
                        m.is_active=true,
                        m.title=$title,
                        m.text_preview=$preview
          ON MATCH  SET m.text=$text,
                        m.updated_at=timestamp()
        MERGE (u)-[:HAS_MEMORY]->(m)
        """
        with self.driver.session() as s:
            s.run(
                cypher,
                user_id=user_id,
                content_hash=content_hash,
                text=text,
                key=key,
                source=source,
                created_at=created_at,
                title=title,
                preview=preview,
            )

    def upsert_triple(
        self,
        user_id: str,
        *,
        subj: str,
        pred: str,
        obj: str,
        subj_type: str = "Thing",
        obj_type: str = "Thing",
        memory_hash: Optional[str] = None,
        confidence: float = 0.9,
        created_at: Optional[str] = None,
    ):
        if not self.driver:
            return
        created_at = created_at or now_iso()
        # 用老语法
        cypher = """
        MERGE (s:Entity {key:$subj})
          ON CREATE SET s.type=$subj_type
        MERGE (o:Entity {key:$obj})
          ON CREATE SET o.type=$obj_type
        MERGE (s)-[r:REL {pred:$pred, user_id:$user_id}]->(o)
          ON CREATE SET r.confidence=$confidence, r.created_at=$created_at
          ON MATCH  SET r.last_seen=$created_at
        """
        with self.driver.session() as s:
            s.run(
                cypher,
                subj=subj,
                subj_type=subj_type,
                obj=obj,
                obj_type=obj_type,
                pred=pred,
                user_id=user_id,
                confidence=confidence,
                created_at=created_at,
            )
        # 如果有 memory_hash，可以再挂一下证据（可选）
        if memory_hash:
            try:
                with self.driver.session() as s:
                    s.run(
                        """
                        MATCH (m:Memory {content_hash:$memory_hash})
                        MATCH (s:Entity {key:$subj})-[r:REL {pred:$pred, user_id:$user_id}]->(o:Entity {key:$obj})
                        MERGE (m)-[:EVIDENCE_OF]->(r)
                        """,
                        memory_hash=memory_hash,
                        subj=subj,
                        obj=obj,
                        pred=pred,
                        user_id=user_id,
                    )
            except Exception as e:
                logger.warning(f"link evidence failed: {e}")

    def neighbors(self, user_id: str, entity_key: Optional[str] = None, limit: int = 50):
        if not self.driver:
            return {"nodes": [], "edges": []}
        if entity_key:
            cypher = """
            MATCH (e:Entity {key:$entity_key})-[r:REL {user_id:$user_id}]->(x:Entity)
            RETURN e, collect(r)[..$limit] as rels, collect(x)[..$limit] as nbrs
            """
            with self.driver.session() as s:
                rec = s.run(cypher, entity_key=entity_key, user_id=user_id, limit=limit).single()
                if not rec:
                    return {"entity": None, "neighbors": [], "relations": []}
                return {
                    "entity": dict(rec["e"]) if rec["e"] else None,
                    "neighbors": [dict(n) for n in rec["nbrs"] if n is not None],
                    "relations": [dict(r) for r in rec["rels"] if r is not None],
                }
        else:
            cypher = """
            MATCH (s:Entity)-[r:REL {user_id:$user_id}]->(o:Entity)
            RETURN s,r,o LIMIT $limit
            """
            nodes, edges = {}, []
            with self.driver.session() as s:
                for rec in s.run(cypher, user_id=user_id, limit=limit):
                    s_node = rec["s"]; r = rec["r"]; o_node = rec["o"]
                    nodes[s_node["key"]] = dict(s_node)
                    nodes[o_node["key"]] = dict(o_node)
                    edges.append({"from": s_node["key"], "to": o_node["key"], "pred": r["pred"]})
            return {"nodes": list(nodes.values()), "edges": edges}

    def stats(self, user_id: str):
        if not self.driver:
            return {"memories": 0, "triples": 0, "entities": 0}
        # 简单版本统计
        with self.driver.session() as s:
            mems = s.run(
                "MATCH (u:User {id:$uid})-[:HAS_MEMORY]->(m:Memory) RETURN count(m) AS c",
                uid=user_id,
            ).single()["c"]
            triples = s.run(
                "MATCH (:Entity)-[r:REL {user_id:$uid}]->(:Entity) RETURN count(r) AS c",
                uid=user_id,
            ).single()["c"]
            ents = s.run(
                "MATCH (e:Entity) RETURN count(e) AS c"
            ).single()["c"]
        return {"memories": mems, "triples": triples, "entities": ents}

    def set_memory_active(self, content_hash: str, active: bool):
        if not self.driver:
            return
        with self.driver.session() as s:
            s.run(
                """
                MATCH (m:Memory {content_hash:$content_hash})
                SET m.is_active=$active,
                    m.updated_at=timestamp()
                """,
                content_hash=content_hash,
                active=active,
            )


# ============================================================
# 2) mem0 安全初始化（失败就 Dummy）
# ============================================================

class DummyMemory:
    """
    mem0 失败时的兜底
    """
    def __init__(self):
        self.store: List[dict] = []

    def add(self, messages: List[dict], user_id: str, metadata: dict, infer: bool = False):
        text = messages[0]["content"]
        self.store.append({"memory": text, "metadata": metadata})
        return {"status": "ok"}

    def search(self, text: str, user_id: str, limit: int = 10):
        res = []
        for item in self.store:
            t = item["memory"]
            if text in t:
                res.append(item)
        return {"results": res[:limit]}

    def get_all(self, user_id: str):
        return {"results": self.store}


def init_mem0_safe():
    if Memory is None:
        logger.warning("⚠️ mem0 not installed, use DummyMemory")
        return DummyMemory()
    
    # 检查模型路径
    model_path = LOCAL_BGE_M3_PATH
    if not model_path:
        logger.warning("⚠️ 未设置 BGE-M3 模型路径，尝试使用默认路径")
        if os.path.exists(DEFAULT_BGE_M3_PATH):
            model_path = DEFAULT_BGE_M3_PATH
            logger.info(f"💡 使用默认路径: {model_path}")
        else:
            logger.error(f"❌ 默认路径不存在: {DEFAULT_BGE_M3_PATH}")
            logger.error("💡 请设置环境变量 BGE_M3_PATH 或 EMBEDDING_MODEL_PATH")
            logger.error("   或确保模型文件存在于: /home/whuer/data_copilot/bge-m3")
            return DummyMemory()
    
    # 验证模型路径是否存在
    if not os.path.exists(model_path):
        logger.error(f"❌ 模型路径不存在: {model_path}")
        logger.error("💡 请检查路径是否正确，或设置环境变量 BGE_M3_PATH")
        return DummyMemory()
    
    try:
        cfg = {
            "embedder": {
                "provider": "huggingface",
                "config": {
                    "model": model_path,
                },
            },
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "host": QDRANT_HOST,
                    "port": QDRANT_PORT,
                    "collection_name": QDRANT_COLLECTION,
                },
            },
            # 不在这里配 graph_store
            "llm": {
                "provider": "openai",
                "config": {
                    "model": QWEN_OMNI_MODEL,
                    "api_key": QWEN_OMNI_API_KEY,
                    "openai_base_url": f"{QWEN_OMNI_BASE}",
                },
            },
        }
        logger.info(f"📦 初始化 Mem0，使用模型: {model_path}")
        m = Memory.from_config(cfg)
        logger.info("✅ Mem0 init success (local bge-m3 + qdrant: memories@1024)")
        return m
    except Exception as e:
        logger.error(f"❌ Mem0 init failed, fallback to DummyMemory: {e}")
        logger.error("💡 提示：如果网络不可达，请确保使用本地模型路径")
        logger.error(f"   当前模型路径: {model_path}")
        return DummyMemory()


# ============================================================
# 3) LLM 调用
# ============================================================
import requests

def call_llm(prompt: str, temperature: float = 0.0) -> str:
    """
    调用 Qwen3_omni 并监控响应延迟，结果上报至监控助手
    """
    import time
    from datetime import datetime
    
    monitor_url = "http://127.0.0.1:9000/api/monitor/record"  # 监控助手API地址
    
    try:
        logger.info(f"🚀 调用 Qwen3_omni 接口: {QWEN_OMNI_BASE}/chat ...")
        
        start_time = time.time()
        resp = requests.post(
            f"{QWEN_OMNI_BASE}/chat",
            json={"text": prompt, "history": []},
            timeout=60,
            verify=False  # ✅ 关闭证书验证
        )
        latency = round(time.time() - start_time, 3)
        logger.info(f"✅ LLM 延迟: {latency}s, 状态码: {resp.status_code}")
        
        # ===== 上报监控助手 =====
        try:
            monitor_response = requests.post(
                monitor_url,
                json={
                    "interaction_id": f"交互--{datetime.now().strftime('%Y%m%d-%H:%M:%S')}",
                    "latency": latency,
                    "timestamp": datetime.now().isoformat()
                },
                timeout=3,
            )
            if monitor_response.status_code == 200:
                logger.info(f"✅ 监控数据已上报成功: latency={latency}s, interaction_id=交互--{datetime.now().strftime('%Y%m%d-%H:%M:%S')}")
            else:
                logger.warning(f"⚠️ 监控上报返回异常状态码: {monitor_response.status_code}, 响应: {monitor_response.text}")
        except requests.exceptions.ConnectionError as e:
            logger.error(f"❌ 监控服务连接失败: {e}，请确保监控服务运行在 http://127.0.0.1:9000")
        except Exception as e:
            logger.error(f"❌ 监控上报失败: {type(e).__name__}: {e}")
        
        # ===== 处理返回 =====
        if resp.status_code == 200:
            data = resp.json()
            result = data.get("response") or data.get("text") or str(data)
            logger.info(f"✅ LLM 返回文本: {result[:100]}...")
            return result
        else:
            logger.warning(f"⚠️ LLM HTTP {resp.status_code}: {resp.text[:200]}")
            return f"（LLM 调用失败: {resp.status_code}）"
    except Exception as e:
        logger.warning(f"⚠️ LLM 调用异常: {e}")
        # 同样上报一次失败记录
        try:
            import time
            from datetime import datetime
            monitor_response = requests.post(
                monitor_url,
                json={
                    "interaction_id": f"交互--{datetime.now().strftime('%Y%m%d-%H:%M:%S')}",
                    "latency": -1,  # -1 表示调用失败
                    "timestamp": datetime.now().isoformat()
                },
                timeout=3,
            )
            if monitor_response.status_code == 200:
                logger.info("✅ 失败记录已上报到监控")
            else:
                logger.warning(f"⚠️ 失败记录上报返回异常: {monitor_response.status_code}")
        except requests.exceptions.ConnectionError as e2:
            logger.error(f"❌ 失败记录上报连接失败: {e2}，请确保监控服务运行在 http://127.0.0.1:9000")
        except Exception as e2:
            logger.error(f"❌ 失败记录上报失败: {type(e2).__name__}: {e2}")
        return "（LLM 调用失败，后端异常）"
# import requests, time, datetime, logging

# def call_llm(prompt: str, temperature: float = 0.0) -> str:
#     """
#     调用 Qwen3_omni 并监控响应延迟，结果上报至监控助手
#     """
#     monitor_url = "http://127.0.0.1:9000/api/monitor/record"  # ✅ 监控助手API地址

#     try:
#         logger.info(f"🚀 调用 Qwen3_omni 接口: {QWEN_OMNI_BASE}/chat ...")

#         start_time = time.time()
#         resp = requests.post(
#             f"{QWEN_OMNI_BASE}/chat",
#             json={"text": prompt, "history": []},
#             timeout=60,
#             verify=False  # ✅ 跳过证书验证
#         )
#         latency = round(time.time() - start_time, 3)
#         logger.info(f"✅ LLM 延迟: {latency}s, 状态码: {resp.status_code}")

#         # ===== 上报监控助手 =====
#         try:
#             requests.post(
#                 monitor_url,
#                 json={
#                     "interaction_id": f"交互--{datetime.datetime.now().strftime('%Y%m%d-%H:%M:%S')}",
#                     "latency": latency,
#                     "timestamp": datetime.datetime.now().isoformat()
#                 },
#                 timeout=3,
#             )
#         except Exception as e:
#             logger.warning(f"⚠️ 监控上报失败: {e}")

#         # ===== 处理返回 =====
#         if resp.status_code == 200:
#             data = resp.json()
#             result = data.get("response") or data.get("text") or str(data)
#             logger.info(f"✅ LLM 返回文本: {result[:100]}...")
#             return result
#         else:
#             logger.warning(f"⚠️ LLM HTTP {resp.status_code}: {resp.text[:200]}")
#             return f"（LLM 调用失败: {resp.status_code}）"

#     except Exception as e:
#         logger.warning(f"⚠️ LLM 调用异常: {e}")
#         # 同样上报一次失败记录
#         try:
#             requests.post(
#                 monitor_url,
#                 json={
#                     "interaction_id": f"交互--{datetime.datetime.now().strftime('%Y%m%d-%H:%M:%S')}",
#                     "latency": -1,
#                     "timestamp": datetime.datetime.now().isoformat()
#                 },
#                 timeout=3,
#             )
#         except:
#             pass
#         return "（LLM 调用失败，后端异常）"




# ============================================================
# 4) 多模态 → 文本
# ============================================================

def speech_b64_to_text(audio_b64: str) -> str:
    if not sr:
        return "[语音识别模块未安装]"
    try:
        header, b64data = audio_b64.split(",", 1) if "," in audio_b64 else ("", audio_b64)
        audio_bytes = base64.b64decode(b64data)
        r = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio = r.record(source)
        text = r.recognize_google(audio, language="zh-CN")
        return text
    except Exception as e:
        return f"[语音识别失败: {e}]"


def image_b64_to_text(image_b64: str) -> str:
    if not pytesseract or not Image:
        return "[图片识别模块未安装]"
    try:
        header, b64data = image_b64.split(",", 1) if "," in image_b64 else ("", image_b64)
        img_bytes = base64.b64decode(b64data)
        img = Image.open(io.BytesIO(img_bytes))
        txt = pytesseract.image_to_string(img, lang="chi_sim+eng")
        return txt.strip() or "[图片无文字]"
    except Exception as e:
        return f"[图片识别失败: {e}]"


# ============================================================
# 5) 三元组抽取（规则 + LLM）
# ============================================================

TRI_RULE_SPLIT = re.compile(r"[、，,；;。]+")

def rule_extract_triples(question: str, answer: str) -> List[Dict[str, Any]]:
    """
    简单规则版三元组抽取：
    - 如果答里有“分为 / 包括 / 主要有” → 主题-包括-子项
    - 如果问里有“需要 / 需 / 应 / 必须” → 主题-需补充-项
    """
    triples: List[Dict[str, Any]] = []
    q = (question or "").strip()
    a = (answer or "").strip()
    subj = q[:20] or "主题"

    # 1) 包含类
    if ("分为" in a) or ("包括" in a) or ("主要有" in a):
        parts = TRI_RULE_SPLIT.split(a)
        for p in parts:
            p = p.strip()
            if not p or p.startswith(("分为", "包括", "主要有")):
                continue
            triples.append({
                "subj": subj,
                "subj_type": "Concept",
                "pred": "包括",
                "obj": p,
                "obj_type": "Thing",
                "polarity": None,
                "confidence": 0.9,
            })
    # 2) 需补充类
    if re.search(r"(需|需要|应|必须)", q):
        parts = TRI_RULE_SPLIT.split(a)
        for p in parts:
            p = p.strip()
            if not p:
                continue
            triples.append({
                "subj": subj,
                "subj_type": "Concept",
                "pred": "需补充",
                "obj": p,
                "obj_type": "Thing",
                "polarity": "require",
                "confidence": 0.9,
            })
    return triples


import json, re, logging

def llm_extract_triples(question: str, answer: str) -> List[Dict[str, Any]]:
    """
    LLM 版三元组抽取（耐脏版）

    能处理这些奇怪的返回：
    1. "json\n{...}"
    2. {"triples":}             ← 不合法，变 []
    3. {"triples": {...}}       ← 单个对象，变 [ {...} ]
    4. {"triples": [ {...} ]}   ← 正常列表
    5. 前后夹了说明文字       ← 抽 { ... } 那一段
    """
    prompt = (
        "你是三元组抽取器，请从下面的问答中抽取可以长期存储的事实关系，"
        "严格输出 JSON，格式："
        '{"triples":[{"subj":"...","subj_type":"...","pred":"...","obj":"...","obj_type":"...","polarity":"optional","confidence":0.9}]}\n'
        "如果没有就返回 {\"triples\":[]}。\n\n"
        f"[问题] {question}\n"
        f"[答案] {answer}\n"
    )
    raw = call_llm(prompt, temperature=0.0) or ""
    raw = raw.strip()

    # 1) 去掉开头可能的 "json"、"```json"、"```" 之类的前缀
    if raw.lower().startswith("```json"):
        raw = raw[7:].strip()
    elif raw.lower().startswith("```"):
        raw = raw[3:].strip()
    if raw.lower().startswith("json"):
        # 处理 "json\n{...}"
        raw = raw[4:].strip()

    # 2) 从里面提取第一段 {...}
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return []
    txt = m.group(0).strip()

    # 3) 特殊几种明显不合法的，直接当空
    if txt in ('{"triples":}', '{"triples": }', '{"triples":null}', '{"triples": null}'):
        return []

    try:
        data = json.loads(txt)
    except Exception as e:
        logging.warning(f"[llm_extract_triples] JSON 解析失败: {e} | 原文: {txt[:200]}")
        return []

    triples_field = data.get("triples", [])

    # 4) 统一拍平成 list
    if isinstance(triples_field, dict):
        triples_list = [triples_field]  # ← 这次你的情况就是这个
    elif isinstance(triples_field, list):
        triples_list = triples_field
    else:
        # 其它乱七八糟的，比如字符串、数字
        return []

    triples: List[Dict[str, Any]] = []
    for t in triples_list:
        if not isinstance(t, dict):
            # 万一它是字符串，也跳过
            continue
        triples.append({
            "subj": t.get("subj") or (question[:20] or "主题"),
            "subj_type": t.get("subj_type") or t.get("subjtype") or "Thing",
            "pred": t.get("pred") or t.get("rel") or "相关",
            "obj": t.get("obj") or t.get("object") or "",
            "obj_type": t.get("obj_type") or t.get("objtype") or "Thing",
            "polarity": t.get("polarity"),
            "confidence": float(t.get("confidence", 0.8)),
        })

    return triples



def extract_triples(question: str, answer: str) -> List[Dict[str, Any]]:
    """
    综合版：
    1) LLM 抽
    2) 规则补
    """
    llm_tris = llm_extract_triples(question, answer)
    rule_tris = rule_extract_triples(question, answer)
    # 简单去重
    seen = set()
    all_tris: List[Dict[str, Any]] = []
    for t in llm_tris + rule_tris:
        key = (t["subj"], t["pred"], t["obj"])
        if key in seen:
            continue
        seen.add(key)
        all_tris.append(t)
    return all_tris


# ============================================================
# 6) 冲突裁决
# ============================================================

class MemoryCandidate(BaseModel):
    text: str
    key: Optional[str] = None
    category: Optional[str] = None
    polarity: Optional[str] = None
    confidence: float = 0.8

class MemoryAction(BaseModel):
    action: Literal["ADD", "UPDATE", "SOFT_DELETE", "NOOP"]
    target_id: Optional[str] = None
    new_text: Optional[str] = None
    key: Optional[str] = None
    reason: Optional[str] = None
    confidence: float = 1.0

def decide_actions(mem, user_id: str, cands: List[MemoryCandidate], k: int = 5) -> List[MemoryAction]:
    """
    简易冲突裁决：查相似内容，如果高度重复就 NOOP，否则 ADD
    """
    actions: List[MemoryAction] = []
    for c in cands:
        near = mem.search(c.text, user_id=user_id, limit=k).get("results", [])
        # 看有没有完全重复的
        dup = False
        for r in near:
            t = r.get("memory") or r.get("content") or ""
            if _norm_text(t) == _norm_text(c.text):
                dup = True
                actions.append(
                    MemoryAction(
                        action="NOOP",
                        target_id=r.get("id"),
                        key=c.key,
                        reason="duplicate",
                        confidence=1.0,
                    )
                )
                break
        if not dup:
            actions.append(
                MemoryAction(
                    action="ADD",
                    new_text=c.text,
                    key=c.key,
                    reason="new_memory",
                    confidence=c.confidence,
                )
            )
    return actions


def apply_actions(mem, graph: GraphClient, user_id: str, actions: List[MemoryAction]) -> List[dict]:
    """
    真正执行裁决结果：ADD / UPDATE / SOFT_DELETE
    """
    results = []
    qclient = qdrant_client  # 下面要直接操作 payload 的 is_active
    for a in actions:
        if a.confidence < MIN_CONFIDENCE:
            results.append({"action": "SKIP_LOW_CONF", "reason": a.reason})
            continue

        if a.action == "ADD" and a.new_text:
            text = a.new_text
            ch = make_content_hash(text)
            meta = {
                "user_id": user_id,
                "key": a.key,
                "is_active": True,
                "created_at": now_iso(),
                "content_hash": ch,
                "source": "conflict_resolver",
            }
            mem.add([{"role": "user", "content": text}], user_id=user_id, metadata=meta, infer=False)
            graph.upsert_memory(user_id, content_hash=ch, text=text,
                                key=a.key, source="conflict_resolver", created_at=meta["created_at"])
            results.append({"action": "ADD", "text": text})

        elif a.action == "SOFT_DELETE" and a.target_id:
            # Qdrant 软删
            try:
                qclient.set_payload(
                    collection_name=QDRANT_COLLECTION,
                    points=[a.target_id],
                    payload={"is_active": False, "deactivated_at": now_iso()},
                )
            except Exception as e:
                logger.warning(f"soft delete in qdrant failed: {e}")
            results.append({"action": "SOFT_DELETE", "id": a.target_id})

        elif a.action == "UPDATE" and a.target_id and a.new_text:
            # 简易版：就是加一条新文本 + 把旧的软删
            text = a.new_text
            ch = make_content_hash(text)
            meta = {
                "user_id": user_id,
                "key": a.key,
                "is_active": True,
                "created_at": now_iso(),
                "content_hash": ch,
                "source": "conflict_update",
            }
            mem.add([{"role": "user", "content": text}], user_id=user_id, metadata=meta, infer=False)
            graph.upsert_memory(user_id, content_hash=ch, text=text,
                                key=a.key, source="conflict_update", created_at=meta["created_at"])
            # 旧的软删
            try:
                qclient.set_payload(
                    collection_name=QDRANT_COLLECTION,
                    points=[a.target_id],
                    payload={"is_active": False, "deactivated_at": now_iso(), "superseded_by": ch},
                )
            except Exception as e:
                logger.warning(f"update->soft delete failed: {e}")
            results.append({"action": "UPDATE", "old_id": a.target_id, "new_hash": ch})

        else:
            results.append({"action": "NOOP", "reason": a.reason})
    return results


# ============================================================
# 7) 批量导入
# ============================================================

# class QABatch(BaseModel):
#     items: List[QAPair]
#     skip_triples: bool = False

# class QAPair(BaseModel):
#     question: str
#     answer: str
#     key: Optional[str] = None

# ============================================================
# FastAPI APP
# ============================================================

app = FastAPI(title="Mem0G + Qdrant(1024) + Neo4j Backend (Full)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_headers=["*"],
    allow_methods=["*"],
    allow_credentials=True,
)

# 全局实例
qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
# 确保只用 1024 的
ensure_collection_1024(qdrant_client, QDRANT_COLLECTION)

mem = init_mem0_safe()
graph = GraphClient()


# ============================================================
# Pydantic for Chat
# ============================================================

class ChatRequest(BaseModel):
    text: Optional[str] = None
    image: Optional[str] = None
    audio: Optional[str] = None
    top_k: int = 5
    temperature: float = 0.0
    user_id: Optional[str] = None


class SearchRequest(BaseModel):
    text: str
    limit: int = 10


# ============================================================
# 基础路由
# ============================================================

@app.get("/")
def root():
    return {
        "status": "ok",
        "mem0": type(mem).__name__,
        "qdrant_collection": QDRANT_COLLECTION,
        "neo4j": bool(graph.driver),
    }


# ============================================================
# 记忆写入（纯文本）
# ============================================================

@app.post("/add_memory/{user_id}")
def add_memory_api(
    user_id: str,
    content: str = Query(...),
    key: Optional[str] = Query(None),
):
    ch = make_content_hash(content)
    meta = {
        "user_id": user_id,
        "key": key,
        "is_active": True,
        "created_at": now_iso(),
        "content_hash": ch,
        "source": "manual",
    }
    mem.add([{"role": "user", "content": content}], user_id=user_id, metadata=meta, infer=False)
    graph.upsert_memory(user_id, content_hash=ch, text=content,
                        key=key, source="manual", created_at=meta["created_at"])
    return {"status": "ok", "content_hash": ch}


# ============================================================
# 多模态写入（文字+图片+语音 → 文字）
# 前端现在就是调这个
# ============================================================

import base64, io, numpy as np
from PIL import Image
import easyocr

def image_b64_to_text(image_b64: str) -> str:
    """将前端传入的 base64 图片转为文字"""
    try:
        if not image_b64:
            return "[无图像输入]"
        image_bytes = base64.b64decode(image_b64.split(",")[-1])
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
        result = reader.readtext(np.array(img), detail=0)
        return " ".join(result) if result else "[未识别出文字]"
    except Exception as e:
        return f"[图像识别失败: {str(e)}]"

# ✅ 初始化 Whisper 模型（使用 faster-whisper，更轻量更快）
asr_model = None
asr_model_loading = False

def _ensure_asr_model():
    """确保ASR模型已加载（延迟加载）"""
    global asr_model, asr_model_loading
    if asr_model is None and not asr_model_loading:
        try:
            asr_model_loading = True
            model_size = os.getenv("WHISPER_MODEL_SIZE", "base")  # tiny, base, small, medium
            logger.info(f"🔄 正在加载 Whisper 模型: {model_size} (首次加载可能需要下载模型，请稍候...)")
            asr_model = WhisperModel(
                model_size,
                device="auto",
                compute_type="int8",
                download_root=None  # 使用默认缓存目录
            )
            logger.info("✅ Whisper 模型加载完成")
            asr_model_loading = False
        except Exception as e:
            asr_model_loading = False
            logger.error(f"❌ Whisper 模型加载失败: {e}")
            raise
    return asr_model

def image_b64_to_text(image_b64: str) -> str:
    """将前端传入的 base64 图片转为文字"""
    try:
        if not image_b64:
            return "[无图像输入]"
        image_bytes = base64.b64decode(image_b64.split(",")[-1])
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
        result = reader.readtext(np.array(img), detail=0)
        return " ".join(result) if result else "[未识别出文字]"
    except Exception as e:
        return f"[图像识别失败: {str(e)}]"

def speech_b64_to_text(audio_b64: str) -> str:
    """将前端传入的 base64 音频（麦克风录音）转为文字"""
    try:
        if not audio_b64:
            return "[无语音输入]"
        
        if not HAS_FASTER_WHISPER:
            return "[faster-whisper 未安装，请运行: pip install faster-whisper]"
        
        # 确保模型已加载
        model = _ensure_asr_model()
        if model is None:
            return "[语音识别模型未加载]"
        
        # 提取纯音频数据
        file_bytes = base64.b64decode(audio_b64.split(",")[-1])
        
        # 使用 faster-whisper 转录音频
        segments, info = model.transcribe(
            io.BytesIO(file_bytes),
            beam_size=1,
            vad_filter=True,
            language="zh"  # 指定中文，提高识别准确度和速度
        )
        text = "".join(seg.text for seg in segments).strip()
        return text if text else "[未识别出语音内容]"
    except Exception as e:
        logger.error(f"❌ 语音识别失败: {e}", exc_info=True)
        return f"[语音识别失败: {str(e)}]"

def speech_file_to_text(audio_bytes: bytes, audio_format: str = "wav") -> str:
    """将音频文件转为文字（用于文件上传）"""
    try:
        if not audio_bytes or len(audio_bytes) == 0:
            return "[音频文件为空]"
        
        if not HAS_FASTER_WHISPER:
            return "[faster-whisper 未安装，请运行: pip install faster-whisper]"
        
        # 确保模型已加载
        model = _ensure_asr_model()
        if model is None:
            return "[语音识别模型未加载]"
        
        logger.info(f"🎤 开始转录音频（长度: {len(audio_bytes)} 字节，格式: {audio_format}）")
        
        # 使用 faster-whisper 转录音频
        segments, info = model.transcribe(
            io.BytesIO(audio_bytes),
            beam_size=1,
            vad_filter=True,
            language="zh"  # 指定中文
        )
        text = "".join(seg.text for seg in segments).strip()
        logger.info(f"✅ 转录完成: {text[:50]}..." if len(text) > 50 else f"✅ 转录完成: {text}")
        return text if text else "[未识别出语音内容]"
    except Exception as e:
        logger.error(f"❌ 语音识别失败: {e}", exc_info=True)
        return f"[语音识别失败: {str(e)}]"


@app.post("/asr")
async def speech_to_text(file: UploadFile = File(...)):
    """语音转文本接口（支持多种音频格式：WAV, WebM, MP3, M4A等）"""
    try:
        logger.info(f"🎤 收到 ASR 请求: 文件名 = {file.filename}, 内容类型 = {file.content_type}")
        audio_data = await file.read()
        logger.info(f"📊 音频数据大小: {len(audio_data)} 字节")
        
        if not audio_data or len(audio_data) == 0:
            logger.warning("⚠️ 音频文件为空")
            raise HTTPException(status_code=400, detail="音频文件为空")
        
        # 确定音频格式
        audio_format = "wav"  # 默认
        if file.filename:
            filename_lower = file.filename.lower()
            if filename_lower.endswith('.webm'):
                audio_format = "webm"
            elif filename_lower.endswith('.mp3'):
                audio_format = "mp3"
            elif filename_lower.endswith('.m4a'):
                audio_format = "m4a"
            elif filename_lower.endswith('.ogg'):
                audio_format = "ogg"
            elif filename_lower.endswith('.wav'):
                audio_format = "wav"
        elif file.content_type:
            if 'webm' in file.content_type.lower():
                audio_format = "webm"
            elif 'mp3' in file.content_type.lower() or 'mpeg' in file.content_type.lower():
                audio_format = "mp3"
            elif 'm4a' in file.content_type.lower() or 'mp4' in file.content_type.lower():
                audio_format = "m4a"
            elif 'wav' in file.content_type.lower():
                audio_format = "wav"
        
        logger.info(f"🔄 开始转录音频（格式: {audio_format}）...")
        try:
            text = speech_file_to_text(audio_data, audio_format=audio_format)
            logger.info(f"✅ 转录完成: {text[:50]}..." if len(text) > 50 else f"✅ 转录完成: {text}")
            return {"text": text}
        except Exception as transcribe_error:
            logger.error(f"❌ 转录过程失败: {transcribe_error}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"语音识别失败: {str(transcribe_error)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ASR 处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"语音识别失败: {str(e)}")

@app.post("/asr/base64")
async def speech_to_text_base64(req: dict = Body(...)):
    """语音转文本接口（base64格式，用于前端麦克风录音）"""
    try:
        audio_b64 = req.get("audio", "")
        if not audio_b64:
            raise HTTPException(status_code=400, detail="音频数据为空")
        
        logger.info(f"🎤 收到 ASR base64 请求: 数据长度 = {len(audio_b64)}")
        text = speech_b64_to_text(audio_b64)
        logger.info(f"✅ 转录完成: {text[:50]}..." if len(text) > 50 else f"✅ 转录完成: {text}")
        return {"text": text}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ASR 处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"语音识别失败: {str(e)}")

def speech_to_text_via_llm(audio_b64: str) -> str:
    """使用云端LLM（Qwen3-Omni）进行语音识别"""
    try:
        if not audio_b64:
            return "[无语音输入]"
        
        # 确保音频格式正确
        if not audio_b64.startswith("data:audio"):
            if audio_b64.startswith("data:"):
                # 已经是data:格式，但可能缺少audio前缀
                pass
            else:
                # 纯base64，添加前缀
                audio_b64 = f"data:audio/wav;base64,{audio_b64}"
        
        # 构建请求，让LLM专门做转写任务
        prompt = "请将这段音频转写为文字。只输出转写结果，不要添加任何解释或额外内容。"
        
        payload = {
            "text": prompt,
            "audio": audio_b64,
            "history": []
        }
        
        logger.info(f"🤖 使用云端LLM进行语音识别...")
        response = requests.post(
            f"{QWEN_OMNI_BASE}/chat",
            json=payload,
            timeout=60,
            verify=False
        )
        
        if response.status_code == 200:
            result = response.json()
            text = result.get("response", "").strip()
            # 清理可能的额外内容
            text = text.split("\n")[0].strip()  # 只取第一行
            return text if text else "[未识别出语音内容]"
        else:
            logger.error(f"❌ LLM API返回错误: {response.status_code}")
            return f"[LLM API错误: {response.status_code}]"
    except Exception as e:
        logger.error(f"❌ LLM语音识别失败: {e}", exc_info=True)
        return f"[LLM语音识别失败: {str(e)}]"

def speech_file_to_text_via_llm(audio_bytes: bytes, audio_format: str = "wav") -> str:
    """使用云端LLM（Qwen3-Omni）进行语音识别（文件格式）"""
    try:
        if not audio_bytes or len(audio_bytes) == 0:
            return "[音频文件为空]"
        
        # 转换为base64
        audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
        audio_data_url = f"data:audio/{audio_format};base64,{audio_base64}"
        
        return speech_to_text_via_llm(audio_data_url)
    except Exception as e:
        logger.error(f"❌ LLM语音识别失败: {e}", exc_info=True)
        return f"[LLM语音识别失败: {str(e)}]"

@app.post("/asr/llm")
async def speech_to_text_llm(file: UploadFile = File(...)):
    """语音转文本接口（使用云端LLM，无需本地Whisper模型）"""
    try:
        logger.info(f"🎤 收到 LLM ASR 请求: 文件名 = {file.filename}, 内容类型 = {file.content_type}")
        audio_data = await file.read()
        logger.info(f"📊 音频数据大小: {len(audio_data)} 字节")
        
        if not audio_data or len(audio_data) == 0:
            logger.warning("⚠️ 音频文件为空")
            raise HTTPException(status_code=400, detail="音频文件为空")
        
        # 确定音频格式
        audio_format = "wav"  # 默认
        if file.filename:
            filename_lower = file.filename.lower()
            if filename_lower.endswith('.webm'):
                audio_format = "webm"
            elif filename_lower.endswith('.mp3'):
                audio_format = "mp3"
            elif filename_lower.endswith('.m4a'):
                audio_format = "m4a"
            elif filename_lower.endswith('.ogg'):
                audio_format = "ogg"
            elif filename_lower.endswith('.wav'):
                audio_format = "wav"
        elif file.content_type:
            if 'webm' in file.content_type.lower():
                audio_format = "webm"
            elif 'mp3' in file.content_type.lower() or 'mpeg' in file.content_type.lower():
                audio_format = "mp3"
            elif 'm4a' in file.content_type.lower() or 'mp4' in file.content_type.lower():
                audio_format = "m4a"
            elif 'wav' in file.content_type.lower():
                audio_format = "wav"
        
        logger.info(f"🔄 使用云端LLM转录音频（格式: {audio_format}）...")
        try:
            text = speech_file_to_text_via_llm(audio_data, audio_format=audio_format)
            logger.info(f"✅ 转录完成: {text[:50]}..." if len(text) > 50 else f"✅ 转录完成: {text}")
            return {"text": text}
        except Exception as transcribe_error:
            logger.error(f"❌ 转录过程失败: {transcribe_error}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"语音识别失败: {str(transcribe_error)}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ASR 处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"语音识别失败: {str(e)}")

@app.post("/asr/llm/base64")
async def speech_to_text_llm_base64(req: dict = Body(...)):
    """语音转文本接口（使用云端LLM，base64格式，无需本地Whisper模型）"""
    try:
        audio_b64 = req.get("audio", "")
        if not audio_b64:
            raise HTTPException(status_code=400, detail="音频数据为空")
        
        logger.info(f"🎤 收到 LLM ASR base64 请求: 数据长度 = {len(audio_b64)}")
        text = speech_to_text_via_llm(audio_b64)
        logger.info(f"✅ 转录完成: {text[:50]}..." if len(text) > 50 else f"✅ 转录完成: {text}")
        return {"text": text}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ASR 处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"语音识别失败: {str(e)}")

@app.post("/add_multimodal/{user_id}")
def add_multimodal(user_id: str, req: ChatRequest):
    """
    🔄 多模态接口增强：
    - 文本输入保持不变
    - 支持麦克风语音自动识别
    - 自动生成 LLM 回答与三元组
    """
    parts = []
    recognized_text = None  # ✅ 新增：保存语音识别文字

    if req.text:
        parts.append(f"文本：{req.text}")
    if req.image:
        parts.append(f"图片内容：{image_b64_to_text(req.image)}")
    if req.audio:
        recognized_text = speech_b64_to_text(req.audio)
        parts.append(f"语音内容：{recognized_text}")

    final_text = "\n".join(parts) if parts else "[空输入]"

    # 写入记忆库（Qdrant + Neo4j）
    ch = make_content_hash(final_text)
    meta = {
        "user_id": user_id,
        "is_active": True,
        "created_at": now_iso(),
        "content_hash": ch,
        "source": "multimodal",
    }
    mem.add([{"role": "user", "content": final_text}], user_id=user_id, metadata=meta, infer=False)
    graph.upsert_memory(user_id, content_hash=ch, text=final_text,
                        key=None, source="multimodal", created_at=meta["created_at"])

    # 抽取知识三元组
    tris = extract_triples("多模态输入", final_text)
    for t in tris:
        graph.upsert_triple(
            user_id,
            subj=t["subj"],
            pred=t["pred"],
            obj=t["obj"],
            subj_type=t.get("subj_type", "Thing"),
            obj_type=t.get("obj_type", "Thing"),
            memory_hash=ch,
            confidence=t.get("confidence", 0.9),
        )

    # 自动调用 LLM 生成语义总结与回答
    prompt = f"用户输入如下：\n{final_text}\n\n请总结该输入的主题、语义和情感，并生成智能回复："
    answer = call_llm(prompt, temperature=0.0)

    return {
        "status": "ok",
        "recognized_text": recognized_text,  # ✅ 新增字段
        "text": final_text,
        "triples": tris,
        "summary": answer
    }


# ============================================================
# QA 写入
# ============================================================

# @app.post("/add_qa/{user_id}")
# def add_qa(user_id: str, qa: QAPair, skip_triples: bool = Query(False)):
#     text = f"问题：{qa.question}\n答案：{qa.answer}"
#     ch = pair_hash(qa.question, qa.answer, qa.key)
#     pid = make_pair_id(qa.question, qa.answer, qa.key)
#     meta = {
#         "user_id": user_id,
#         "key": qa.key,
#         "pair_id": pid,
#         "is_active": True,
#         "created_at": now_iso(),
#         "content_hash": ch,
#         "source": "bulk_qa",
#     }
#     mem.add([{"role": "user", "content": text}], user_id=user_id, metadata=meta, infer=False)
#     graph.upsert_memory(user_id, content_hash=ch, text=text,
#                         key=qa.key, source="bulk_qa", created_at=meta["created_at"])

#     if not skip_triples:
#         tris = extract_triples(qa.question, qa.answer)
#         for t in tris:
#             graph.upsert_triple(
#                 user_id,
#                 subj=t["subj"],
#                 pred=t["pred"],
#                 obj=t["obj"],
#                 subj_type=t.get("subj_type", "Thing"),
#                 obj_type=t.get("obj_type", "Thing"),
#                 memory_hash=ch,
#                 confidence=t.get("confidence", 0.9),
#             )
#     else:
#         tris = []

#     return {"status": "ok", "pair_id": pid, "triples": tris}


# ============================================================
# 批量导入
# ============================================================

# @app.post("/import_qa/{user_id}")
# def import_qa(user_id: str, body: QABatch):
#     results = []
#     for it in body.items:
#         try:
#             r = add_qa(user_id, it, skip_triples=body.skip_triples)
#             results.append(r)
#         except Exception as e:
#             results.append({"status": "error", "error": str(e), "question": it.question})
    # return {"count": len(results), "results": results}


# ============================================================
# 记忆搜索（前端记忆表格用的）
# ============================================================

@app.post("/memories/{user_id}/search")
def search_memories(user_id: str, req: SearchRequest):
    res = mem.search(req.text, user_id=user_id, limit=req.limit)
    out = []
    for r in res.get("results", []):
        text = r.get("memory") or r.get("content") or ""
        md = r.get("metadata") or {}
        out.append({
            "text": text,
            "key": md.get("key"),
            "source": md.get("source"),
            "created_at": md.get("created_at"),
        })
    return {
        "query": req.text,
        "results": out,
    }


# ============================================================
# 记忆状态（前端侧边栏用的）
# ============================================================

@app.get("/api/memory_status")
def memory_status():
    try:
        ensure_collection_1024(qdrant_client, QDRANT_COLLECTION)
        flt = Filter(must=[])
        scroll_res, _ = qdrant_client.scroll(
            collection_name=QDRANT_COLLECTION,
            scroll_filter=flt,
            limit=50,
            with_payload=True,
        )
        samples = []
        for p in scroll_res:
            pl = p.payload or {}
            text = pl.get("memory") or pl.get("content") or ""
            samples.append({
                "text": text,
                "timestamp": pl.get("created_at"),
            })
        return {
            "memory_count": len(samples),
            "memory_samples": samples[:10],
        }
    except Exception as e:
        return {
            "memory_count": 0,
            "memory_samples": [],
            "error": str(e),
        }


# ============================================================
# 对话接口（前端主按钮调的）
# ============================================================

@app.post("/api/chat")
def chat_api(req: ChatRequest):
    """原始聊天接口（非流式，保持向后兼容）"""
    user_id = req.user_id or DEFAULT_USER_ID

    # 1) 多模态打平
    parts = []
    if req.text:
        parts.append(req.text)
    if req.image:
        parts.append(image_b64_to_text(req.image))
    if req.audio:
        parts.append(speech_b64_to_text(req.audio))
    flat_text = "\n".join(parts) if parts else "[空输入]"

    # 2) 检索
    search_res = mem.search(flat_text, user_id=user_id, limit=req.top_k)
    retrieved = search_res.get("results", [])

    # 3) 拼 prompt
    ctx_lines = []
    for i, r in enumerate(retrieved):
        t = r.get("memory") or r.get("content") or ""
        ctx_lines.append(f"[{i}] {t}")
    ctx = "\n".join(ctx_lines) if ctx_lines else "（无匹配记忆）"
    prompt = (
        "下面是和用户历史记忆库中检索到的相关内容：\n"
        f"{ctx}\n\n"
        "请结合这些内容，回答用户的最新输入。如果上下文不够，就按常识回答，并说明不足。\n"
        f"用户输入：{flat_text}\n"
    )
    answer = call_llm(prompt, temperature=req.temperature)

    # 4) 回写记忆
    chat_text = f"问：{flat_text}\n答：{answer}"
    ch = make_content_hash(chat_text)
    meta = {
        "user_id": user_id,
        "is_active": True,
        "created_at": now_iso(),
        "content_hash": ch,
        "source": "chat",
    }
    mem.add([{"role": "user", "content": chat_text}], user_id=user_id, metadata=meta, infer=False)
    graph.upsert_memory(user_id, content_hash=ch, text=chat_text,
                        key=None, source="chat", created_at=meta["created_at"])

    # 5) 抽三元组、冲突裁决
    triples = extract_triples(flat_text, answer)
    for t in triples:
        graph.upsert_triple(
            user_id,
            subj=t["subj"],
            pred=t["pred"],
            obj=t["obj"],
            subj_type=t.get("subj_type", "Thing"),
            obj_type=t.get("obj_type", "Thing"),
            memory_hash=ch,
            confidence=t.get("confidence", 0.9),
        )

    # 6) 生成候选记忆 → 冲突裁决
    candidates = [
        MemoryCandidate(text=flat_text, key=None, category="chat_input", confidence=0.85),
        MemoryCandidate(text=answer, key=None, category="chat_answer", confidence=0.9),
    ]
    actions = decide_actions(mem, user_id, candidates, k=5)
    applied = apply_actions(mem, graph, user_id, actions)

    return {
        "answer": answer,
        "retrieved": retrieved,
        "triples": triples,
        "memory_candidates": [c.model_dump() for c in candidates],
        "memory_actions": [a.model_dump() for a in actions],
        "memory_apply_results": applied,
    }


@app.post("/api/chat/stream")
def chat_api_stream(req: ChatRequest):
    """流式聊天接口：逐字符流式输出答案"""
    import time
    import json
    
    user_id = req.user_id or DEFAULT_USER_ID

    # 1) 多模态打平
    parts = []
    if req.text:
        parts.append(req.text)
    if req.image:
        parts.append(image_b64_to_text(req.image))
    if req.audio:
        parts.append(speech_b64_to_text(req.audio))
    flat_text = "\n".join(parts) if parts else "[空输入]"

    # 2) 检索
    search_res = mem.search(flat_text, user_id=user_id, limit=req.top_k)
    retrieved = search_res.get("results", [])

    # 3) 拼 prompt
    ctx_lines = []
    for i, r in enumerate(retrieved):
        t = r.get("memory") or r.get("content") or ""
        ctx_lines.append(f"[{i}] {t}")
    ctx = "\n".join(ctx_lines) if ctx_lines else "（无匹配记忆）"
    prompt = (
        "下面是和用户历史记忆库中检索到的相关内容：\n"
        f"{ctx}\n\n"
        "请结合这些内容，回答用户的最新输入。如果上下文不够，就按常识回答，并说明不足。\n"
        f"用户输入：{flat_text}\n"
    )
    
    # 4) 调用 LLM 获取完整答案
    answer = call_llm(prompt, temperature=req.temperature)
    
    # 5) 处理智能回复部分（如果存在）
    if answer and ("智能回复：" in answer or "智能回复:" in answer):
        import re
        match = re.search(r'智能回复[：:]\s*(.+?)(?=\n\n(?:语义|情感)|$)', answer, re.DOTALL)
        if not match:
            match = re.search(r'智能回复[：:]\s*(.+)', answer, re.DOTALL)
        if match:
            answer = match.group(1).strip()
    
    # 6) 流式输出函数
    def generate_stream():
        """逐字符流式输出答案"""
        # 先发送检索到的上下文信息（作为元数据）
        metadata = {
            "type": "metadata",
            "retrieved_count": len(retrieved),
            "retrieved": [{"text": (r.get("memory") or r.get("content") or "")[:100]} for r in retrieved[:3]]
        }
        yield f"data: {json.dumps(metadata, ensure_ascii=False)}\n\n"
        
        # 逐字符流式输出答案
        char_delay = 0.02  # 每个字符延迟20毫秒（可调整）
        for char in answer:
            chunk = {
                "type": "chunk",
                "content": char
            }
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            time.sleep(char_delay)
        
        # 发送结束标记
        end_marker = {
            "type": "done",
            "full_answer": answer
        }
        yield f"data: {json.dumps(end_marker, ensure_ascii=False)}\n\n"
        
        # 7) 后台处理：回写记忆（不阻塞流式输出）
        try:
            chat_text = f"问：{flat_text}\n答：{answer}"
            ch = make_content_hash(chat_text)
            meta = {
                "user_id": user_id,
                "is_active": True,
                "created_at": now_iso(),
                "content_hash": ch,
                "source": "chat",
            }
            mem.add([{"role": "user", "content": chat_text}], user_id=user_id, metadata=meta, infer=False)
            graph.upsert_memory(user_id, content_hash=ch, text=chat_text,
                                key=None, source="chat", created_at=meta["created_at"])
            
            # 抽三元组
            triples = extract_triples(flat_text, answer)
            for t in triples:
                graph.upsert_triple(
                    user_id,
                    subj=t["subj"],
                    pred=t["pred"],
                    obj=t["obj"],
                    subj_type=t.get("subj_type", "Thing"),
                    obj_type=t.get("obj_type", "Thing"),
                    memory_hash=ch,
                    confidence=t.get("confidence", 0.9),
                )
        except Exception as e:
            logger.warning(f"⚠️ 后台处理记忆保存失败: {e}")

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # 禁用Nginx缓冲
        }
    )


# ============================================================
# 图谱接口
# ============================================================

@app.get("/graph/{user_id}/neighbors")
def graph_neighbors(user_id: str, entity: Optional[str] = None, limit: int = 50):
    return graph.neighbors(user_id, entity_key=entity, limit=limit)

@app.get("/graph/{user_id}/stats")
def graph_stats(user_id: str):
    return graph.stats(user_id)


# ============================================================
# 统计接口（向量侧）
# ============================================================

@app.get("/memories_stats/{user_id}")
def memories_stats(user_id: str, max_scan: int = 20000):
    """
    从 qdrant 侧做一个简单统计，前端有需要可以直接调
    """
    try:
        flt = Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))])
        total = 0
        active = 0
        inactive = 0
        scanned = 0
        latest_created = None
        for p in qdrant_scroll_all(qdrant_client, QDRANT_COLLECTION, flt=flt, limit=2000):
            scanned += 1
            if scanned > max_scan:
                break
            total += 1
            payload = p.payload or {}
            if payload.get("is_active", True):
                active += 1
            else:
                inactive += 1
            ca = payload.get("created_at")
            if ca:
                if (latest_created is None) or (ca > latest_created):
                    latest_created = ca
        return {
            "server_time": now_iso(),
            "user_id": user_id,
            "total": total,
            "active": active,
            "inactive": inactive,
            "latest_created": latest_created,
            "scanned": scanned,
            "collection": QDRANT_COLLECTION,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# 软删 / 恢复 / 硬删
# ============================================================

@app.post("/memories/{user_id}/{point_id}/soft_delete")
def soft_delete_memory(user_id: str, point_id: str):
    try:
        qdrant_client.set_payload(
            collection_name=QDRANT_COLLECTION,
            points=[point_id],
            payload={"is_active": False, "deactivated_at": now_iso(), "deactivated_by": "manual"},
        )
        # 同步图谱
        # 因为这里我们没有直接拿到 content_hash，就不强制同步
        return {"status": "ok", "id": point_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/memories/{user_id}/{point_id}/restore")
def restore_memory(user_id: str, point_id: str):
    try:
        qdrant_client.set_payload(
            collection_name=QDRANT_COLLECTION,
            points=[point_id],
            payload={"is_active": True},
        )
        return {"status": "ok", "id": point_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/memories/{user_id}/{point_id}")
def hard_delete_memory(user_id: str, point_id: str):
    try:
        qdrant_client.delete(
            collection_name=QDRANT_COLLECTION,
            points_selector=PointIdsList(points=[point_id]),
        )
        return {"status": "ok", "id": point_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# Health
# ============================================================

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "mem0": type(mem).__name__,
        "qdrant_collection": QDRANT_COLLECTION,
        "neo4j": bool(graph.driver),
    }


# ============================================================
# 启动
# ============================================================

if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting backend on 0.0.0.0:8080 ...")
    uvicorn.run(app, host="0.0.0.0", port=8080)
