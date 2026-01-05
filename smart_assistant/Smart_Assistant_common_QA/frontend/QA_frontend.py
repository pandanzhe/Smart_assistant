# frontend/QA_frontend.py
import requests
import streamlit as st
import pandas as pd
import re
import os

# API 地址：优先使用环境变量，默认使用 localhost
BACKEND_BASE = os.getenv("BACKEND_URL", "http://localhost:8000")
BACKEND_URL = f"{BACKEND_BASE}/retrieve"

st.set_page_config(
    page_title="个性化记忆检索助手",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 个性化记忆检索助手")
st.caption("复用交互Agent产生的记忆库(Qdrant)，检索常见问答对 / 最近摘要 / 实体关系线索。")

# ==================== 样式定义 ====================
st.markdown("""
    <style>
    .highlight {
        background-color: #FFF59D;
        font-weight: bold;
    }
    .dataframe td {
        white-space: pre-wrap;
        word-break: break-word;
    }
    </style>
""", unsafe_allow_html=True)

# ==================== 函数定义 ====================

def highlight_text(text: str, keyword: str) -> str:
    """在text中高亮显示keyword"""
    if not keyword or not text:
        return text
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)
    return pattern.sub(lambda m: f"<span class='highlight'>{m.group(0)}</span>", text)

@st.cache_data(ttl=60)  # 缓存60秒，可以刷新
def get_default_faq():
    """获取默认QA和记忆库中的QA对"""
    # 硬编码的默认QA
    default_data = [
        {"question": "如何连接海康工业相机？", "answer": "请在Ubuntu中配置静态IP后使用SDK枚举设备。"},
        {"question": "YOLOv8-Seg的输出如何叠加在图像上？", "answer": "使用ultralytics提供的segmentation结果，将mask与原图alpha混合显示。"},
        {"question": "bge-m3模型是什么？", "answer": "bge-m3是一款多语言embedding模型，支持中英文语义向量化。"},
        {"question": "如何在Streamlit中展示检索结果？", "answer": "可以用st.dataframe或st.markdown渲染表格和高亮文本。"},
        {"question": "Qdrant数据库的作用是什么？", "answer": "用于存储语义向量并支持高效相似度检索。"},
    ]
    
    # 尝试从后端获取记忆库中的所有QA对
    try:
        list_url = f"{BACKEND_BASE}/list_qa"
        resp = requests.get(list_url, params={"limit": 50}, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            memory_qa = data.get("qa_pairs", [])
            
            # 将记忆库中的QA对添加到默认数据中
            for qa in memory_qa:
                question = qa.get("question", "")
                answer = qa.get("answer", "")
                source = qa.get("source", "memory")
                
                # 只添加有内容的QA对
                if answer and len(answer.strip()) > 5:
                    # 如果有问题，使用问题；如果没有问题，使用source标记
                    if not question:
                        question = f"（来自记忆库 - {source}）"
                    
                    default_data.append({
                        "question": question,
                        "answer": answer[:300]  # 限制长度
                    })
    except Exception as e:
        # 如果获取失败，只使用默认数据
        pass  # 静默失败，不显示警告
    
    return pd.DataFrame(default_data)

# ==================== 主界面 ====================

tab1, tab2 = st.tabs(["🔹 默认常见问答对", "🔍 检索记忆库"])

with tab1:
    st.subheader("📚 默认常见问答对")
    df = get_default_faq()
    st.dataframe(df, width='stretch', hide_index=True)

with tab2:
    st.subheader("🔍 个性化检索")
    query = st.text_input("请输入检索词:", placeholder="例如：相机连接、Qdrant数据库、YOLO分割...")

    if st.button("执行检索"):
        if not query.strip():
            st.warning("请输入检索词。")
        else:
            with st.spinner("正在检索，请稍候..."):
                try:
                    resp = requests.post(BACKEND_URL, json={"query": query.strip()}, timeout=10)
                    if resp.status_code == 200:
                        data = resp.json()
                    else:
                        st.error(f"后端错误代码：{resp.status_code}")
                        data = None
                except Exception as e:
                    st.error(f"请求后端失败：{e}")
                    data = None

            if data:
                # 显示调试信息（开发模式）
                with st.expander("🔍 调试信息（点击查看）"):
                    st.json(data)
                
                # 显示常见问答对
                faq_list = data.get("faq_matches", [])
                if faq_list:
                    st.markdown("### 📚 检索结果 (常见问答对)")
                    for faq in faq_list:
                        q = highlight_text(faq.get("question", ""), query)
                        a = highlight_text(faq.get("answer", ""), query)
                        score = faq.get("score", 0)
                        timestamp = faq.get("timestamp", "")
                        st.markdown(f"""
                            <div style='margin-bottom:10px; padding:10px; border-radius:8px; border:1px solid #ddd;'>
                                <b>Q:</b> {q if q else '<em>（无问题）</em>'}<br>
                                <b>A:</b> {a}<br>
                                <small>相似度: {score:.4f} | 时间: {timestamp if timestamp else '未知'}</small>
                            </div>
                        """, unsafe_allow_html=True)
                else:
                    st.info("📚 未找到常见问答对。")
                
                # 显示最近消息摘要
                latest_list = data.get("latest_messages", [])
                if latest_list:
                    st.markdown("### 📝 最近消息摘要")
                    for msg in latest_list:
                        summary = highlight_text(msg.get("summary", ""), query)
                        score = msg.get("score", 0)
                        timestamp = msg.get("timestamp", "")
                        st.markdown(f"""
                            <div style='margin-bottom:10px; padding:10px; border-radius:8px; border:1px solid #ddd; background-color:#f5f5f5;'>
                                <b>摘要:</b> {summary}<br>
                                <small>相似度: {score:.4f} | 时间: {timestamp if timestamp else '未知'}</small>
                            </div>
                        """, unsafe_allow_html=True)
                else:
                    st.info("📝 未找到最近消息摘要。")
                
                # 显示实体关系
                entities_list = data.get("entities_relations", [])
                if entities_list:
                    st.markdown("### 🔗 实体关系")
                    for er in entities_list:
                        entities = er.get("entities", [])
                        relations = er.get("relations", [])
                        score = er.get("score", 0)
                        timestamp = er.get("timestamp", "")
                        if entities or relations:
                            st.markdown(f"""
                                <div style='margin-bottom:10px; padding:10px; border-radius:8px; border:1px solid #ddd; background-color:#e8f5e9;'>
                                    <b>实体:</b> {', '.join(entities) if entities else '无'}<br>
                                    <b>关系:</b> {', '.join(relations) if relations else '无'}<br>
                                    <small>相似度: {score:.4f} | 时间: {timestamp if timestamp else '未知'}</small>
                                </div>
                            """, unsafe_allow_html=True)
                else:
                    st.info("🔗 未找到实体关系。")
                
                # 如果所有结果都为空，给出提示
                if not faq_list and not latest_list and not entities_list:
                    st.warning("⚠️ 未找到相关结果。可能的原因：")
                    st.markdown("""
                    1. **Qdrant 数据库中没有数据** - 请先运行 `add_qa_pair.py` 添加 QA 对
                    2. **相似度阈值太高** - 当前阈值为 0.3，可能过滤掉了结果
                    3. **查询词与数据库内容不匹配** - 尝试使用更通用的关键词
                    """)
