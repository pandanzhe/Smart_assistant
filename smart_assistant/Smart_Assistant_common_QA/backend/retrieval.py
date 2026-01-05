# backend/retrieval.py

from typing import Dict, Any, List
from .config import settings
from .embeddings import embedding_model
from .qdrant_client_wrapper import memory_client
from .utils_text import safe_truncate


def retrieve_memory(query: str) -> Dict[str, Any]:
    """
    1. embed query
    2. qdrant向量检索
    3. 整理结果为三个板块：
       - faq_matches        常见问答对
       - latest_messages    最近对话/摘要
       - entities_relations 实体&关系
    """
    query_vec = embedding_model.encode([query])[0]

    # 增加检索数量，以便后续过滤
    hits = memory_client.search(
        query_vector=query_vec,
        top_k=settings.TOP_K * 3  # 检索更多结果，便于过滤
    )

    # 调试：打印检索到的原始结果数量和分数范围
    if hits:
        scores = [h["score"] for h in hits]
        print(f"[检索调试] 查询: {query[:50]}... | 检索到 {len(hits)} 条结果 | 分数范围: {min(scores):.4f} - {max(scores):.4f}")

    # 过滤分数太低的
    filtered = [
        h for h in hits
        if h["score"] >= settings.SCORE_THRESHOLD
    ]
    
    # 如果过滤后结果太少，使用原始结果（但限制数量）
    if len(filtered) == 0 and len(hits) > 0:
        # 如果没有结果通过阈值，至少返回前几个结果
        filtered = hits[:settings.TOP_K]
        print(f"[检索调试] 阈值过滤后无结果，使用前 {len(filtered)} 条结果")

    faq_matches = []
    latest_messages = []
    entities_relations = []

    # 这里假设payload结构中可能包含：
    #   "question": str
    #   "answer": str
    #   "summary": str        # 9条对话摘要 or 会话窗口摘要
    #   "recent_messages": list[str]  # 最近几条消息
    #   "entities": list[str]         # 实体
    #   "relations": list[str]        # 关系列表 / 三元组
    #   "timestamp": str
    #
    # 如果你真实的payload key不一样，就在下面改映射逻辑。

    # 调试：打印 payload 结构（仅前3条）
    if filtered:
        print(f"[检索调试] 开始处理 {len(filtered)} 条过滤后的结果")
        for i, h in enumerate(filtered[:3], 1):
            p = h.get("payload", {})
            data_preview = str(p.get("data", ""))[:50] if p.get("data") else "无"
            print(f"[检索调试] 结果 {i} - Score: {h.get('score', 0):.4f} | Payload keys: {list(p.keys())} | data预览: {data_preview}...")
    
    for h in filtered:
        p = h["payload"] or {}
        score = round(float(h["score"]), 4)
        timestamp = p.get("timestamp") or p.get("created_at") or ""

        # 1) 常见问答对
        # 优先使用 question/answer 字段，如果没有则使用 memory/content/text 作为 answer
        if "question" in p and "answer" in p:
            # 标准 QA 对格式
            faq_matches.append({
                "score": score,
                "question": p.get("question", ""),
                "answer": safe_truncate(p.get("answer", ""), 500),
                "timestamp": timestamp
            })
        elif "question" in p:
            # 只有 question，没有 answer
            faq_matches.append({
                "score": score,
                "question": p.get("question", ""),
                "answer": safe_truncate(p.get("answer", ""), 500),
                "timestamp": timestamp
            })
        else:
            # 没有 question/answer，但有 data/memory/content/text，作为 answer
            # Smart_Assistant_chat 使用 'data' 字段存储文本内容
            text = p.get("data") or p.get("memory") or p.get("content") or p.get("text") or ""
            if text:
                # 从 data 字段提取文本（可能包含 "文本：xxx" 这样的格式）
                # 如果 data 以 "文本：" 开头，提取后面的内容
                if text.startswith("文本："):
                    text = text[3:].strip()
                elif text.startswith("文本:"):
                    text = text[3:].strip()
                
                faq_matches.append({
                    "score": score,
                    "question": "",  # 没有明确的问题，留空
                    "answer": safe_truncate(text, 500),
                    "timestamp": timestamp
                })

        # 2) 最新消息摘要
        if ("summary" in p) or ("recent_messages" in p):
            latest_messages.append({
                "score": score,
                "summary": safe_truncate(p.get("summary", ""), 500),
                "recent_messages": p.get("recent_messages", []),
                "timestamp": timestamp
            })

        # 3) 实体关系
        if ("entities" in p) or ("relations" in p):
            # 处理 relations，可能是列表或字符串列表
            relations = p.get("relations", [])
            if isinstance(relations, list):
                # 如果已经是列表，直接使用
                relations_list = relations
            else:
                # 如果是单个字符串，转换为列表
                relations_list = [relations] if relations else []
            
            entities_relations.append({
                "score": score,
                "entities": p.get("entities", []),
                "relations": relations_list,
                "timestamp": timestamp
            })

    # 去重/裁剪一下长度，避免太啰嗦
    def dedup_by_content(items: List[Dict[str, Any]], key_fields: List[str], topn: int = 5):
        seen = set()
        output = []
        for item in items:
            sig = "|".join([str(item.get(k, "")) for k in key_fields])
            if sig not in seen:
                seen.add(sig)
                output.append(item)
            if len(output) >= topn:
                break
        return output

    faq_matches = dedup_by_content(faq_matches, ["question", "answer"])
    latest_messages = dedup_by_content(latest_messages, ["summary"])
    entities_relations = dedup_by_content(entities_relations, ["entities", "relations"])

    # 调试：打印最终结果统计
    print(f"[检索调试] 最终结果 - FAQ匹配: {len(faq_matches)} | 最新消息: {len(latest_messages)} | 实体关系: {len(entities_relations)}")

    return {
        "query": query,
        "faq_matches": faq_matches,
        "latest_messages": latest_messages,
        "entities_relations": entities_relations
    }
