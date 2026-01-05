# frontend/app.py
"""
智能检索系统前端界面
"""
import streamlit as st
import requests
import os

# API 地址：优先使用环境变量，默认使用 localhost
API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="智能文档检索系统",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📄 智能文档检索系统")

# ==================== 侧边栏 ====================
with st.sidebar:
    st.header("⚙️ 系统设置")
    
    # 健康检查
    if st.button("🔄 检查服务状态"):
        try:
            response = requests.get(f"{API_BASE}/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                st.success("✅ 服务运行正常")
                st.json(data.get("collection_info", {}))
            else:
                st.error(f"❌ 服务异常: {response.status_code}")
        except requests.exceptions.ConnectionError:
            st.error("❌ 无法连接到后端服务")
            st.info(f"💡 请确保后端服务运行在 {API_BASE}")
        except Exception as e:
            st.error(f"❌ 检查失败: {str(e)}")
    
    st.markdown("---")
    st.markdown("### 📚 使用说明")
    st.markdown("""
    1. 在搜索框输入查询语句
    2. 点击"搜索"按钮进行检索
    3. 系统会返回最相似的文档
    4. 可以查看文档的相似度分数和元数据
    """)

# ==================== 主界面 ====================
st.markdown("### 🔍 文档检索")

# 搜索框
col1, col2 = st.columns([4, 1])
with col1:
    query = st.text_input(
        "请输入查询语句",
        placeholder="例如：项目启动会应在何时召开？",
        key="search_query"
    )
with col2:
    top_k = st.number_input(
        "返回数量",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
        key="top_k"
    )

if st.button("🔍 搜索", type="primary", use_container_width=True):
    if not query.strip():
        st.warning("⚠️ 请输入查询内容！")
    else:
        try:
            with st.spinner("正在检索中..."):
                response = requests.get(
                    f"{API_BASE}/search",
                    params={"query": query, "top_k": top_k},
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    results = data.get("results", [])
                    total = data.get("total", 0)
                    
                    if not results:
                        st.warning("📭 未找到相关文档。")
                        st.info("💡 提示：请尝试使用不同的关键词，或先添加文档到数据库")
                    else:
                        st.success(f"✅ 找到 {total} 条相关文档")
                        
                        # 显示结果
                        for i, item in enumerate(results, start=1):
                            with st.expander(
                                f"📄 文档 {i} (相似度: {item['score']:.4f})",
                                expanded=(i == 1)  # 默认展开第一个
                            ):
                                st.markdown(f"**内容:**")
                                st.markdown(f"<div style='background:#f5f5f5;padding:15px;border-radius:8px;white-space:pre-wrap;'>{item['text']}</div>", unsafe_allow_html=True)
                                
                                # 显示元数据
                                metadata = item.get("metadata", {})
                                if metadata:
                                    st.markdown("**元数据:**")
                                    metadata_str = ", ".join([f"{k}: {v}" for k, v in metadata.items()])
                                    st.caption(metadata_str)
                        st.markdown("---")
                else:
                    st.error(f"❌ 请求失败: HTTP {response.status_code}")
                    try:
                        error_data = response.json()
                        st.error(f"错误详情: {error_data.get('detail', '未知错误')}")
                    except:
                        st.error(f"响应内容: {response.text[:200]}")
        except requests.exceptions.ConnectionError:
            st.error(f"❌ 无法连接到后端服务: {API_BASE}")
            st.info("💡 请确保后端服务正在运行：")
            st.code("cd backend\nuvicorn main:app --host 0.0.0.0 --port 8000 --reload", language="bash")
        except requests.exceptions.Timeout:
            st.error("⏱️ 请求超时，请稍后重试")
        except Exception as e:
            st.error(f"⚠️ 发生错误: {str(e)}")

# ==================== 文档上传（可选） ====================
st.markdown("---")
st.markdown("### 📤 文档上传（可选）")

uploaded_file = st.file_uploader(
    "上传 PDF 文件",
    type=['pdf'],
    help="上传 PDF 文件，系统会自动提取文本内容并存入向量数据库"
)

if uploaded_file is not None:
    if st.button("📤 上传文件", type="primary"):
        try:
            with st.spinner("正在上传并处理文件..."):
                files = {"file": (uploaded_file.name, uploaded_file.read(), "application/pdf")}
                response = requests.post(
                    f"{API_BASE}/upload",
                    files=files,
                    timeout=60
                )
                
                if response.status_code == 200:
                    data = response.json()
                    st.success(f"✅ 上传成功！")
                    st.info(f"📄 文件名: {data.get('filename')}\n📑 处理页数: {data.get('pages_processed', 0)}")
                else:
                    st.error(f"❌ 上传失败: HTTP {response.status_code}")
                    try:
                        error_data = response.json()
                        st.error(f"错误详情: {error_data.get('detail', '未知错误')}")
                    except:
                        pass
        except Exception as e:
            st.error(f"⚠️ 上传失败: {str(e)}")



# cd intelligent_retrieval/frontend
# streamlit run app.py
