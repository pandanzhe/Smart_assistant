# frontend/frontend.py
# ==========================================
# Streamlit 前端：多模态智能体交互界面（含麦克风录音功能）
# 对接 backend.py (Mem0 + Qdrant + Neo4j + Whisper)
# ==========================================

import streamlit as st
import requests
import base64
import pandas as pd
import re

# =========================================================
# 后端 API 地址
# =========================================================
API_BASE = "http://127.0.0.1:8080"  # 后端地址
USER_ID = "user001"

# =========================================================
# 页面设置
# =========================================================
st.set_page_config(
    page_title="🧠  智能体多模态界面",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.title("🤖 智能体多模态交互界面 ")

# =========================================================
# 工具函数
# =========================================================
def fetch_memories(limit=10):
    try:
        payload = {"text": "", "limit": limit}
        r = requests.post(f"{API_BASE}/memories/{USER_ID}/search", json=payload, timeout=10)
        if r.status_code == 200:
            return r.json().get("results", [])
    except Exception as e:
        st.warning(f"无法获取记忆数据: {e}")
    return []

def encode_file_to_b64(file):
    return base64.b64encode(file.read()).decode("utf-8")

def highlight_text(text, keyword):
    if not keyword:
        return text
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)
    return pattern.sub(f"<mark style='background-color: #fdf28f;'>{keyword}</mark>", text)

# =========================================================
# 左侧栏：记忆状态
# =========================================================
with st.sidebar:
    st.header("📚 记忆库状态")
    if st.button("🔄 刷新记忆库"):
        st.session_state["memories"] = fetch_memories(10)

    if "memories" not in st.session_state:
        st.session_state["memories"] = fetch_memories(10)

    memories = st.session_state["memories"]
    st.markdown(f"**记忆条数:** {len(memories)}")

    if memories:
        for m in memories:
            txt = m.get("text", m.get("memory", ""))[:60]
            st.markdown(f"- {txt}")
    else:
        st.info("暂无记忆记录。")

# =========================================================
# 主输入区（文本 + 麦克风）
# =========================================================
st.markdown("### 💬 多模态输入")

# ===== 样式定义 =====
st.markdown("""
<style>
.mic-container {
  display: flex;
  align-items: center;
}
.mic-button {
  margin-left: 10px;
  background-color: #ffd54f;
  border: none;
  border-radius: 50%;
  padding: 10px;
  cursor: pointer;
  font-size: 22px;
}
.mic-button:hover {
  background-color: #ffeb3b;
}
</style>
""", unsafe_allow_html=True)

user_text = st.text_area("请输入你的问题或内容：", key="input_text", height=100)
st.markdown('<div class="mic-container"><button class="mic-button" id="micButton">🎤</button></div>', unsafe_allow_html=True)

# ===== JavaScript录音逻辑 =====
from streamlit.components.v1 import html

record_html = f"""
<div id="mic-root"></div>
<style>
.mic-button {{
  margin-left: 10px; background-color: #ffd54f; border: none; border-radius: 50%;
  padding: 10px; cursor: pointer; font-size: 22px;
}}
.mic-button:hover {{ background-color: #ffeb3b; }}
</style>

<button class="mic-button" id="micButton">🎤</button>

<script>
let mediaRecorder;
let audioChunks = [];
let isRecording = false;
const micButton = document.getElementById('micButton');

micButton.addEventListener('click', async () => {{
  if (!isRecording) {{
    try {{
      const stream = await navigator.mediaDevices.getUserMedia({{ audio: true }});
      mediaRecorder = new MediaRecorder(stream);
      audioChunks = [];
      mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
      mediaRecorder.onstop = async () => {{
        const blob = new Blob(audioChunks, {{ type: 'audio/wav' }});
        const reader = new FileReader();
        reader.readAsDataURL(blob);
        reader.onloadend = async () => {{
          const base64data = reader.result;   // data:audio/wav;base64,xxxx
          const payload = {{ audio: base64data }};
          const response = await fetch("{API_BASE}/add_multimodal/{USER_ID}", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(payload)
          }});
          const data = await response.json();
          const recognized = data.recognized_text || "(未识别)";
          const summary = data.summary || "(无回答)";
          const outDiv = document.createElement("div");
          outDiv.innerHTML = `
            <div style="margin-top:10px;padding:10px;background:#f5faff;border-radius:8px">
              <b>🎧 语音识别结果:</b> ${{
                recognized.replace(/</g,"&lt;").replace(/>/g,"&gt;")
              }}<br>
              <b>🤖 智能体回答:</b> ${{
                summary.replace(/</g,"&lt;").replace(/>/g,"&gt;")
              }}
            </div>`;
          document.getElementById("mic-root").appendChild(outDiv);
        }};
        mediaRecorder.stream.getTracks().forEach(track => track.stop());
      }};
      mediaRecorder.start();
      isRecording = true;
      micButton.innerText = "⛔";
    }} catch (err) {{
      alert("无法访问麦克风: " + err);
    }}
  }} else {{
    mediaRecorder.stop();
    isRecording = false;
    micButton.innerText = "🎤";
  }}
}});
</script>
"""

# 用 components.html 注入（高度 0，不占空间）
html(record_html, height=0)

# st.markdown(record_js, unsafe_allow_html=True)

# =========================================================
# 上传图片
# =========================================================
st.markdown("#### 🖼️ 上传图片 (可选)")
img_file = st.file_uploader("", type=["jpg", "png", "jpeg"], key="img_file")

image_b64 = None
if img_file:
    image_b64 = encode_file_to_b64(img_file)
    st.image(img_file, caption="上传的图片", use_container_width=True)

# =========================================================
# 发送按钮
# =========================================================
if st.button("🚀 发送到智能体"):
    if not (user_text or image_b64):
        st.warning("请输入文本或上传图片后再发送。")
    else:
        payload = {"text": user_text, "image": image_b64}
        try:
            with st.spinner("🤔 智能体正在思考中..."):
                res = requests.post(f"{API_BASE}/add_multimodal/{USER_ID}", json=payload, timeout=120)
                if res.status_code == 200:
                    result = res.json()
                    st.success("✅ 已存入记忆库！")
                    if result.get("recognized_text"):
                        st.info(f"🎧 语音识别结果: {result['recognized_text']}")
                    st.write("**🤖 内容摘要:**")
                    summary = result.get("summary", "")
                    # 如果summary包含结构化的"智能回复"部分，提取它
                    if "智能回复：" in summary or "智能回复:" in summary:
                        import re
                        # 匹配"智能回复："或"智能回复:"之后的完整内容，直到文本结束或遇到新的"语义"/"情感"标题
                        match = re.search(r'智能回复[：:]\s*(.+?)(?=\n\n(?:语义|情感)|$)', summary, re.DOTALL)
                        if not match:
                            # 如果没匹配到，尝试匹配到文本结束
                            match = re.search(r'智能回复[：:]\s*(.+)', summary, re.DOTALL)
                        if match:
                            summary = match.group(1).strip()
                        else:
                            # 如果正则匹配失败，使用简单分割
                            parts = summary.split("智能回复")
                            if len(parts) > 1:
                                smart_reply = parts[1]
                                if smart_reply.startswith("：") or smart_reply.startswith(":"):
                                    smart_reply = smart_reply[1:].strip()
                                # 去掉后续的"语义"、"情感"等部分
                                for sep in ["\n\n语义", "\n语义", "\n\n情感", "\n情感"]:
                                    if sep in smart_reply:
                                        smart_reply = smart_reply.split(sep)[0]
                                summary = smart_reply.strip()
                    st.info(summary)  # 显示完整内容，不再截断
                else:
                    st.error(f"❌ 请求失败：{res.status_code}")
        except Exception as e:
            st.error(f"请求异常: {e}")

# =========================================================
# 聊天检索区
# =========================================================
st.markdown("---")
st.subheader("💡 问答聊天")

query = st.text_input("请输入查询问题：", key="query_text")

# 流式输出开关
use_stream = st.checkbox("启用流式输出", value=True, help="启用后回答会逐字显示，体验更好")

if st.button("💬 发送查询"):
    if not query.strip():
        st.warning("请输入问题")
    else:
        if use_stream:
            # ========== 流式输出模式 ==========
            try:
                payload = {"text": query, "user_id": USER_ID}
                st.markdown("#### 🤖 智能体回答")
                
                # 创建占位符用于流式显示
                answer_placeholder = st.empty()
                answer_text = ""
                
                with st.spinner("正在检索并生成回答..."):
                    # 发送流式请求
                    res = requests.post(
                        f"{API_BASE}/api/chat/stream",
                        json=payload,
                        stream=True,
                        timeout=120
                    )
                    
                    if res.status_code == 200:
                        retrieved_info = None
                        for line in res.iter_lines():
                            if line:
                                line_str = line.decode('utf-8')
                                if line_str.startswith('data: '):
                                    try:
                                        import json
                                        data = json.loads(line_str[6:])  # 去掉 "data: " 前缀
                                        
                                        if data.get("type") == "metadata":
                                            # 显示检索到的上下文信息
                                            retrieved_info = data.get("retrieved", [])
                                            if retrieved_info:
                                                with st.expander("🔍 检索到的记忆片段", expanded=False):
                                                    for i, r in enumerate(retrieved_info, 1):
                                                        text = r.get("text", "")
                                                        if text:
                                                            st.markdown(f"**片段 {i}:** {highlight_text(text[:200], query)}")
                                        
                                        elif data.get("type") == "chunk":
                                            # 逐字符累积并显示
                                            answer_text += data.get("content", "")
                                            answer_placeholder.markdown(
                                                f"<div style='background:#e8f4ff;padding:12px;border-radius:8px;white-space:pre-wrap;word-wrap:break-word;'>{answer_text}</div>",
                                                unsafe_allow_html=True
                                            )
                                        
                                        elif data.get("type") == "done":
                                            # 流式输出完成
                                            full_answer = data.get("full_answer", answer_text)
                                            answer_placeholder.markdown(
                                                f"<div style='background:#e8f4ff;padding:12px;border-radius:8px;white-space:pre-wrap;word-wrap:break-word;'>{full_answer}</div>",
                                                unsafe_allow_html=True
                                            )
                                            st.success("✅ 回答完成")
                                    except json.JSONDecodeError:
                                        continue
                                    except Exception as e:
                                        st.warning(f"⚠️ 解析流式数据时出错: {e}")
                    else:
                        st.error(f"❌ 后端错误: {res.status_code}")
            except requests.exceptions.ConnectionError:
                st.error(f"❌ 无法连接到后端服务: {API_BASE}")
                st.info("💡 请确保后端服务正在运行")
            except Exception as e:
                st.error(f"⚠️ 请求失败: {e}")
        
        else:
            # ========== 非流式输出模式（原始方式） ==========
            try:
                payload = {"text": query, "user_id": USER_ID}
                with st.spinner("正在检索并生成回答..."):
                    res = requests.post(f"{API_BASE}/api/chat", json=payload, timeout=120)
                    if res.status_code == 200:
                        data = res.json()
                        ans = data.get("answer", "（无返回结果）")
                        ctxs = data.get("retrieved", [])
                        
                        # 如果answer包含结构化的"智能回复"部分，提取它
                        if ans and ("智能回复：" in ans or "智能回复:" in ans):
                            # 提取智能回复部分（去掉前面的语义、情感部分）
                            import re
                            # 匹配"智能回复："或"智能回复:"之后的完整内容，直到文本结束或遇到新的"语义"/"情感"标题
                            # 使用更宽松的匹配，确保提取完整内容
                            match = re.search(r'智能回复[：:]\s*(.+?)(?=\n\n(?:语义|情感)|$)', ans, re.DOTALL)
                            if not match:
                                # 如果没匹配到，尝试匹配到文本结束
                                match = re.search(r'智能回复[：:]\s*(.+)', ans, re.DOTALL)
                            if match:
                                ans = match.group(1).strip()
                            else:
                                # 如果正则匹配失败，使用简单分割
                                parts = ans.split("智能回复")
                                if len(parts) > 1:
                                    smart_reply = parts[1]
                                    if smart_reply.startswith("：") or smart_reply.startswith(":"):
                                        smart_reply = smart_reply[1:].strip()
                                    # 去掉后续的"语义"、"情感"等部分
                                    for sep in ["\n\n语义", "\n语义", "\n\n情感", "\n情感"]:
                                        if sep in smart_reply:
                                            smart_reply = smart_reply.split(sep)[0]
                                    ans = smart_reply.strip()
                        
                        st.markdown("#### 🤖 智能体回答")
                        st.markdown(f"<div style='background:#e8f4ff;padding:12px;border-radius:8px;white-space:pre-wrap;word-wrap:break-word;'>{ans}</div>", unsafe_allow_html=True)
                        if ctxs:
                            st.markdown("#### 🔍 检索到的记忆片段")
                            for c in ctxs:
                                text = c.get("memory") or c.get("text") or str(c)
                                st.markdown(f"<div style='background:#fafafa;padding:8px;border-radius:6px;margin-bottom:5px'>{highlight_text(text, query)}</div>", unsafe_allow_html=True)
                        else:
                            st.info("未检索到相关记忆。")
                    else:
                        st.error(f"❌ 后端错误: {res.status_code}")
            except Exception as e:
                st.error(f"⚠️ 请求失败: {e}")

# =========================================================
# 默认 QA
# =========================================================
st.markdown("---")
st.subheader("📖 默认常见问题 (QA)")
qa_data = [
    {"问题": "如何使用麦克风语音输入？", "答案": "点击文本框右侧的🎤按钮开始录音，再次点击停止并发送。"},
    {"问题": "如何添加文字、图片内容到记忆库？", "答案": "输入文字或上传图片后点击“发送到智能体”。"},
    {"问题": "如何进行检索问答？", "答案": "在问答区输入问题并点击“发送查询”。"},
    {"问题": "Qwen3_omni 接口无法连接怎么办？", "答案": "系统会自动回退至本地模型或 ModelScope 云推理接口。"}
]
st.table(pd.DataFrame(qa_data))
