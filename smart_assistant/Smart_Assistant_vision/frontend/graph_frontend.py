# frontend/graph_frontend.py
# ======================================================
# Streamlit 前端：Neo4j 图谱可视化界面
# ======================================================
import streamlit as st
import requests
from pyvis.network import Network
import tempfile
import os

# ======================================================
# 配置
# ======================================================
API_BASE = "http://127.0.0.1:8090"  # 后端 graph_api.py 地址

st.set_page_config(
    page_title="Smart Assistant Vision - Neo4j Graph",
    layout="wide"
)

st.title("🕸️ 智能助手知识图谱可视化")

# ======================================================
# 搜索输入框
# ======================================================
search_term = st.text_input("🔍 搜索实体（例如：科技项目档案管理）", key="search_input")

# ======================================================
# 获取图谱数据
# ======================================================
def fetch_graph_data(limit=200):
    try:
        res = requests.get(f"{API_BASE}/graph_data", params={"limit": limit}, timeout=10)
        if res.status_code == 200:
            return res.json()
        else:
            st.error(f"后端返回错误: {res.status_code}")
            return None
    except Exception as e:
        st.error(f"无法连接到后端: {e}")
        return None

data = fetch_graph_data(300)
if not data:
    st.stop()

nodes = data["nodes"]
edges = data["edges"]

# ======================================================
# 构建 PyVis 图
# ======================================================
net = Network(
    height="600px",
    width="100%",
    bgcolor="#FFFFFF",
    font_color="black",
    directed=True
)

for n in nodes:
    label = n.get("title", n.get("label", "Node"))
    group = n.get("label", "Entity")
    color = "#FF9999" if group == "Entity" else "#90EE90"
    net.add_node(n["id"], label=label, color=color, title=f"{group}: {label}")

for e in edges:
    net.add_edge(e["from"], e["to"], label=e["label"])

# ======================================================
# 搜索高亮
# ======================================================
if search_term:
    matched = [n for n in nodes if search_term.lower() in n.get("title", "").lower()]
    if matched:
        for n in matched:
            net.add_node(n["id"], color="#FFD700")  # 高亮黄色
        st.success(f"匹配到 {len(matched)} 个相关节点")
    else:
        st.warning("未找到匹配节点")

# ======================================================
# 渲染 HTML
# ======================================================
with tempfile.NamedTemporaryFile(delete=False, suffix=".html") as tmp_file:
    net.write_html(tmp_file.name, notebook=False)

    html_content = open(tmp_file.name, "r", encoding="utf-8").read()
    st.components.v1.html(html_content, height=650, scrolling=True)

# ======================================================
# 下方统计展示
# ======================================================
st.markdown("---")
st.subheader("📊 图谱统计信息")

col1, col2, col3 = st.columns(3)
col1.metric("实体数量", data["entity_count"])
col2.metric("属性平均数", data["property_count"])
col3.metric("关系数量", data["relation_count"])

st.info("上图基于智能助手现有的 Neo4j 数据自动生成。")



# cd Smart_Assistant_vision/backend
# python3 graph_api.py


# cd ../frontend
# streamlit run graph_frontend.py

