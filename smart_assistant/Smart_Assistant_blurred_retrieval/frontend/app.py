# frontend/app.py
import streamlit as st
import requests
import pandas as pd
import os

# API 地址：优先使用环境变量，Docker 环境使用容器名，本地使用 localhost
API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(page_title="模糊词库检索系统", layout="centered")
st.title("🔍 模糊检索系统 ")

# ===================== 查询 =====================
st.header("🔹 查询模糊词")
query = st.text_input("请输入检索词")
if st.button("查询"):
    if query:
        try:
            payload = {"query": query, "top_k": 5}
            res = requests.post(f"{API_BASE}/search", json=payload, timeout=10)
            res.raise_for_status()
            data = res.json()
            if data.get("result"):
                st.dataframe(pd.DataFrame(data["result"]))
            else:
                st.warning(data.get("message", "未检索到结果。"))
        except requests.exceptions.RequestException as e:
            st.error(f"请求失败: {str(e)}")
        except Exception as e:
            st.error(f"处理失败: {str(e)}")

# ===================== 添加 =====================
st.header("🟢 添加模糊词")
word = st.text_input("模糊词（主词）", key="add_word")
synonyms = st.text_input("近义词组（以英文逗号分隔）", key="add_synonyms")

if st.button("添加"):
    if word:
        try:
            payload = {"word": word, "synonyms": [s.strip() for s in synonyms.split(",") if s.strip()]}
            res = requests.post(f"{API_BASE}/add_word", json=payload, timeout=10)
            res.raise_for_status()
            data = res.json()
            st.success(data.get("message", "添加成功"))
        except requests.exceptions.RequestException as e:
            st.error(f"请求失败: {str(e)}")
        except Exception as e:
            st.error(f"处理失败: {str(e)}")
    else:
        st.warning("请输入模糊词")

# ===================== 删除 =====================
st.header("🔴 删除模糊词")
del_word = st.text_input("要删除的模糊词", key="delete_word")
if st.button("删除"):
    if del_word:
        try:
            res = requests.post(f"{API_BASE}/delete_word", json={"word": del_word}, timeout=10)
            res.raise_for_status()
            data = res.json()
            st.warning(data.get("message", "删除成功"))
        except requests.exceptions.RequestException as e:
            st.error(f"请求失败: {str(e)}")
        except Exception as e:
            st.error(f"处理失败: {str(e)}")
    else:
        st.warning("请输入要删除的模糊词")
