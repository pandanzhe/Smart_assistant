# ============================================================
# 微调效果对比前端界面
# ============================================================

import streamlit as st
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel
import requests, os, json

st.set_page_config(page_title="Qwen3_omni 微调效果展示", layout="wide")

st.title("🤖 Qwen3_omni 微调效果对比界面")
st.markdown("比较云端 Qwen3_omni（API）与本地 LoRA 微调模型的回答差异。")

col1, col2 = st.columns(2)
question = col1.text_area("输入你的问题:", "请介绍一下配电网优化控制", height=100)
run_button = col2.button("🚀 发送", use_container_width=True)

option = st.radio("选择模型模式", ["云端 Qwen3_omni", "本地 Fine-tuned LoRA"])

if run_button:
    if option == "云端 Qwen3_omni":
        with st.spinner("调用云端 Qwen3_omni 模型..."):
            resp = requests.post(
                "https://bright-basilisk-2699-8563.east3.casdao.com:2003/chat",
                json={"text": question, "history": []},
                verify=False,
                timeout=60,
            )
            res = resp.json().get("response", "[请求失败]")
            st.subheader("🌩️ 云端 Qwen3_omni 回复")
            st.write(res)

    elif option == "本地 Fine-tuned LoRA":
        with st.spinner("加载本地微调模型..."):
            base_model = "Qwen/Qwen2.5-7B-Instruct"
            adapter_path = "./backend/lora/adapters/latest"
            tokenizer = AutoTokenizer.from_pretrained(base_model)
            model = AutoModelForCausalLM.from_pretrained(
                base_model, torch_dtype=torch.float16, device_map="auto"
            )
            model = PeftModel.from_pretrained(model, adapter_path)
            input_ids = tokenizer(question, return_tensors="pt").to("cuda")
            output = model.generate(**input_ids, max_new_tokens=256)
            answer = tokenizer.decode(output[0], skip_special_tokens=True)
            st.subheader("🧠 本地 Fine-tuned 模型回复")
            st.write(answer)
