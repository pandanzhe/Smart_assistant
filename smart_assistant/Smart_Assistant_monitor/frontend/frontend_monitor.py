# ======================================================
# Streamlit 前端：性能指标监控界面
# ======================================================
import streamlit as st
import requests
import pandas as pd

API_BASE = "http://127.0.0.1:9000"

st.set_page_config(page_title="📊 模型性能监控", layout="centered")

st.title("📈 性能指标监控信息")

# 自动刷新
import time
st_autorefresh = st.sidebar.checkbox("每 5 秒自动刷新", value=True)

# 手动刷新按钮
if st.sidebar.button("🔄 立即刷新"):
    st.rerun()

# 获取监控数据
try:
    res = requests.get(f"{API_BASE}/api/monitor/stats", timeout=5)
    if res.status_code == 200:
        data = res.json()
    else:
        st.error(f"❌ 请求失败: HTTP {res.status_code}")
        st.info(f"💡 请确保后端服务正在运行在 {API_BASE}")
        st.stop()
except requests.exceptions.ConnectionError:
    st.error(f"❌ 无法连接到后端服务: {API_BASE}")
    st.info(f"💡 请先启动后端服务：")
    st.code("cd backend\nuvicorn monitor_api:app --host 0.0.0.0 --port 9000 --reload", language="bash")
    st.stop()
except Exception as e:
    st.error(f"❌ 发生错误: {str(e)}")
    st.stop()

# 计算失败次数（latency == -1）
failed_count = len([r for r in data.get("records", []) if r.get("latency") == -1])
success_count = data["total_calls"] - failed_count

# 显示统计指标
col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("总调用次数", data["total_calls"])
col2.metric("成功调用", success_count)
col3.metric("失败调用", failed_count, delta=f"-{failed_count}" if failed_count > 0 else None)
col4.metric("平均延迟 (s)", f"{data['avg_latency']:.2f}")
col5.metric("最大延迟 (s)", f"{data['max_latency']:.2f}")
col6.metric("最小延迟 (s)", f"{data['min_latency']:.2f}")

st.metric("调用频率 (次/s)", f"{data['call_rate']:.2f}")

# 显示详细记录
st.markdown("### 🧾 最近交互记录")
if data["records"]:
    df = pd.DataFrame(data["records"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    # 格式化 latency：-1 显示为 "失败"
    df["latency_display"] = df["latency"].apply(lambda x: "❌ 失败" if x == -1 else f"{x:.3f}s")
    # 按时间倒序排列（最新的在前）
    df = df.sort_values("timestamp", ascending=False)
    # 只显示需要的列
    display_df = df[["interaction_id", "latency_display", "timestamp"]].copy()
    display_df.columns = ["交互ID", "延迟", "时间戳"]
    st.dataframe(display_df, use_container_width=True)
else:
    st.info("暂无监控数据，请先触发调用。")

# 自动刷新逻辑（放在最后）
if st_autorefresh:
    import time
    if "last_refresh" not in st.session_state:
        st.session_state.last_refresh = time.time()
    
    current_time = time.time()
    if current_time - st.session_state.last_refresh >= 5:
        st.session_state.last_refresh = current_time
        time.sleep(0.1)  # 短暂延迟，避免过快刷新
        st.rerun()

