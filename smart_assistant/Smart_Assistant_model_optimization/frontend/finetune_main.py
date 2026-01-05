# ============================================================
# 模型微调主界面 - 包含微调触发、实时 loss 显示和效果测试
# ============================================================

import streamlit as st
import requests
import pandas as pd
import time
import os
import json

# 注意：已移除 plotly 图表功能，现在只显示数据表格

# 可选导入：torch 和 transformers（用于模型测试）
try:
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False
    st.warning("⚠️ torch/transformers 未安装，模型测试功能将不可用。请运行: pip install torch transformers peft")

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8668")

st.set_page_config(
    page_title="模型微调系统",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🧠 模型趋优系统")
st.markdown("微调本地 Qwen3模型，实时监控训练过程，并测试微调效果")

# ==================== 侧边栏配置 ====================
with st.sidebar:
    st.header("⚙️ 训练配置")
    
    # 模型路径（固定为 Qwen3-4B）
    # st.info("📦 模型路径: `/home/whuer/data_copilot/Qwen3-4B`")
    
    train_data_path = st.text_input(
        "训练数据路径",
        value="./data/finetune/mem_finetune.json",
        help="训练数据 JSON 文件路径"
    )
    
    # 检查数据文件是否存在
    if train_data_path:
        # 检查相对路径和绝对路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(script_dir)
        abs_path = os.path.join(project_root, train_data_path.lstrip("./"))
        
        if not os.path.exists(train_data_path) and not os.path.exists(abs_path):
            st.warning("⚠️ 训练数据文件不存在！")
            st.info("💡 请先导出记忆数据：")
            st.code("cd Smart_Assistant_model_optimization/backend/scripts\npython export_memories.py", language="bash")
            
            if st.button("📥 一键导出记忆数据", help="自动导出记忆数据到训练文件"):
                try:
                    import subprocess
                    scripts_dir = os.path.join(project_root, "backend", "scripts")
                    result = subprocess.run(
                        ["python", "export_memories.py"],
                        cwd=scripts_dir,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    if result.returncode == 0:
                        st.success("✅ 记忆数据导出成功！")
                        st.rerun()
                    else:
                        st.error(f"❌ 导出失败: {result.stderr}")
                except Exception as e:
                    st.error(f"❌ 导出失败: {str(e)}")
        else:
            st.success("✅ 训练数据文件存在")
    
    col1, col2 = st.columns(2)
    epochs = col1.number_input("训练轮数", min_value=1, max_value=10, value=3)
    batch_size = col2.number_input("批次大小", min_value=1, max_value=8, value=1)
    
    learning_rate = st.slider("学习率", min_value=1e-5, max_value=1e-2, value=1e-4, format="%.5f")
    
    st.markdown("---")
    st.markdown("### 📊 LoRA 参数")
    col1, col2 = st.columns(2)
    r = col1.number_input("LoRA rank (r)", min_value=1, max_value=64, value=8)
    alpha = col2.number_input("LoRA alpha", min_value=1, max_value=128, value=32)
    dropout = st.slider("Dropout", min_value=0.0, max_value=0.5, value=0.05, step=0.01)

# ==================== 主界面 ====================
tab1, tab2, tab3 = st.tabs(["🚀 开始微调", "📊 训练监控", "🧪 效果测试"])

# ==================== Tab 1: 开始微调 ====================
with tab1:
    st.header("🚀 启动微调训练")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("""
        ### 训练配置
        - **训练数据**: 从记忆库导出的问答对
        - **微调方法**: LoRA (Low-Rank Adaptation)
        """)
    
    with col2:
        if st.button("🎯 开始微调", type="primary", use_container_width=True, help="点击开始微调训练"):
            try:
                payload = {
                    "base_model": "Qwen3-4B",
                    "local_model_path": os.getenv("QWEN_MODEL_PATH") or os.getenv("LOCAL_MODEL_PATH") or "",
                    "train_data_path": train_data_path,
                    "epochs": epochs,
                    "batch_size": batch_size,
                    "learning_rate": learning_rate,
                    "r": r,
                    "alpha": alpha,
                    "dropout": dropout
                }
                
                with st.spinner("正在启动训练任务..."):
                    response = requests.post(
                        f"{API_BASE}/train_lora",
                        json=payload,
                        timeout=10
                    )
                
                if response.status_code == 200:
                    result = response.json()
                    st.success(f"✅ {result.get('message', '训练任务已启动')}")
                    st.info(f"📁 输出目录: {result.get('output_dir', 'N/A')}")
                    st.session_state['training_started'] = True
                    st.rerun()
                else:
                    st.error(f"❌ 启动失败: {response.status_code}")
                    try:
                        st.json(response.json())
                    except:
                        st.text(response.text)
                        
            except requests.exceptions.ConnectionError:
                st.error(f"❌ 无法连接到后端服务: {API_BASE}")
                st.info("💡 请确保后端服务正在运行：")
                st.code("cd backend/lora\nuvicorn lora_api:app --host 0.0.0.0 --port 8668 --reload", language="bash")
            except Exception as e:
                st.error(f"❌ 请求失败: {str(e)}")
    
    # 显示当前训练状态
    st.markdown("---")
    st.subheader("📊 当前训练状态")
    
    try:
        status_response = requests.get(f"{API_BASE}/training_status", timeout=5)
        if status_response.status_code == 200:
            status_data = status_response.json()
            
            col1, col2, col3 = st.columns(3)
            
            status = status_data.get("status", "unknown")
            is_training = status_data.get("is_training", False)
            
            if status == "training":
                col1.metric("训练状态", "🔄 训练中", delta="进行中")
            elif status == "completed":
                col1.metric("训练状态", "✅ 已完成", delta="成功")
            else:
                col1.metric("训练状态", "⏸️ 空闲", delta="等待中")
            
            training_time = status_data.get("training_time", 0)
            if training_time:
                col2.metric("训练时间", f"{training_time:.1f} 秒", delta=None)
            else:
                col2.metric("训练时间", "N/A", delta=None)
            
            if status_data.get("error"):
                col3.metric("错误", "❌ 有错误", delta="失败")
                st.error(f"❌ 训练错误: {status_data['error']}")
            else:
                col3.metric("错误", "✅ 无错误", delta=None)
        else:
            st.warning("⚠️ 无法获取训练状态")
    except:
        st.warning("⚠️ 后端服务未连接")

# ==================== Tab 2: 训练监控 ====================
with tab2:
    st.header("📊 训练监控 - 实时 Loss 显示")
    
    # 自动刷新选项
    auto_refresh = st.checkbox("🔄 自动刷新（每3秒）", value=True)
    
    # 手动刷新按钮
    if st.button("🔄 手动刷新", use_container_width=True):
        st.rerun()
    
    # 获取训练状态
    try:
        status_response = requests.get(f"{API_BASE}/training_status", timeout=5)
        if status_response.status_code == 200:
            status_data = status_response.json()
            
            is_training = status_data.get("is_training", False)
            
            if is_training:
                st.info("🔄 训练正在进行中...")
            elif status_data.get("metrics"):
                st.success("✅ 训练已完成")
            else:
                st.info("💡 暂无训练记录，请先启动训练")
            
            # 显示基本指标
            metrics = status_data.get("metrics")
            if metrics:
                st.markdown("### 📈 训练指标")
                
                col1, col2, col3, col4 = st.columns(4)
                
                final_loss = metrics.get("final_loss")
                if final_loss:
                    col1.metric("最终损失 (Loss)", f"{final_loss:.4f}")
                
                col2.metric("训练样本数", metrics.get("total_samples", "N/A"))
                col3.metric("训练轮数", metrics.get("total_epochs", "N/A"))
                
                samples_per_second = metrics.get("samples_per_second")
                if samples_per_second:
                    col4.metric("训练速度", f"{samples_per_second:.2f} 样本/秒")
                
                # 详细指标
                detailed_metrics = metrics.get("detailed_metrics", {})
                if detailed_metrics:
                    st.markdown("### 📊 训练过程 Loss 数据")
                    
                    # Loss 数据
                    losses = detailed_metrics.get("losses", [])
                    if losses:
                        df_losses = pd.DataFrame(losses)
                        
                        # 显示最终 loss
                        if len(df_losses) > 0:
                            final_loss_value = df_losses.iloc[-1]['loss']
                            st.markdown(f"#### ✅ 最终 Loss: **{final_loss_value:.6f}**")
                        
                        # 按轮次分组显示 loss 数据
                        st.markdown("#### 📋 每轮每步 Loss 详情")
                        
                        # 按轮次分组
                        for epoch in sorted(df_losses['epoch'].unique()):
                            epoch_data = df_losses[df_losses['epoch'] == epoch]
                            st.markdown(f"**第 {int(epoch)} 轮 (Epoch {int(epoch)})**")
                            
                            # 显示该轮的所有步数和loss
                            epoch_display = epoch_data[['step', 'epoch', 'loss']].copy()
                            epoch_display['epoch'] = epoch_display['epoch'].apply(lambda x: f"{int(x)}")
                            epoch_display['step'] = epoch_display['step'].apply(lambda x: f"Step {x}")
                            epoch_display = epoch_display.rename(columns={'step': '步数', 'epoch': '轮次', 'loss': 'Loss值'})
                            
                            # 显示为表格
                            st.dataframe(epoch_display, use_container_width=True, hide_index=True)
                            
                            # 显示该轮的平均loss和最小loss
                            col1, col2 = st.columns(2)
                            col1.metric(f"第 {int(epoch)} 轮平均 Loss", f"{epoch_data['loss'].mean():.6f}")
                            col2.metric(f"第 {int(epoch)} 轮最小 Loss", f"{epoch_data['loss'].min():.6f}")
                            
                            st.markdown("---")
                        
                        # 完整数据表格（可展开查看）
                        with st.expander("📋 完整 Loss 数据表格", expanded=False):
                            df_display = df_losses[['step', 'epoch', 'loss']].copy()
                            df_display = df_display.rename(columns={
                                'step': '步数 (Step)',
                                'epoch': '轮次 (Epoch)',
                                'loss': 'Loss值'
                            })
                            st.dataframe(df_display, use_container_width=True, hide_index=True)
            
            # 如果正在训练，显示实时 loss
            if is_training:
                st.markdown("### 🔄 实时训练日志")
                st.info("训练正在进行中，Loss 值会实时更新...")
                
                # 尝试读取训练指标文件
                metrics_file = "./backend/lora/adapters/training_metrics.json"
                if os.path.exists(metrics_file):
                    try:
                        with open(metrics_file, "r", encoding="utf-8") as f:
                            live_metrics = json.load(f)
                        
                        detailed = live_metrics.get("detailed_metrics", {})
                        losses = detailed.get("losses", [])
                        
                        if losses:
                            st.markdown("#### 📊 实时 Loss 数据（按轮次和步数）")
                            
                            df_realtime = pd.DataFrame(losses)
                            
                            # 按轮次分组显示
                            current_epoch = int(df_realtime['epoch'].iloc[-1]) if len(df_realtime) > 0 else 0
                            st.markdown(f"**当前训练到第 {current_epoch} 轮**")
                            
                            # 显示最近20个step的数据
                            recent_data = df_realtime.tail(20)
                            recent_display = recent_data[['step', 'epoch', 'loss']].copy()
                            recent_display = recent_display.rename(columns={
                                'step': '步数 (Step)',
                                'epoch': '轮次 (Epoch)',
                                'loss': 'Loss值'
                            })
                            st.dataframe(recent_display, use_container_width=True, hide_index=True)
                            
                            # 显示当前轮的统计信息
                            if len(df_realtime) > 0:
                                current_epoch_data = df_realtime[df_realtime['epoch'] == current_epoch]
                                if len(current_epoch_data) > 0:
                                    col1, col2, col3 = st.columns(3)
                                    col1.metric("当前 Loss", f"{current_epoch_data['loss'].iloc[-1]:.6f}")
                                    col2.metric(f"第 {int(current_epoch)} 轮步数", len(current_epoch_data))
                                    col3.metric(f"第 {int(current_epoch)} 轮平均 Loss", f"{current_epoch_data['loss'].mean():.6f}")
                            
                            # 显示所有轮次的统计
                            st.markdown("#### 📈 各轮次统计")
                            epoch_stats = []
                            for epoch in sorted(df_realtime['epoch'].unique()):
                                epoch_data = df_realtime[df_realtime['epoch'] == epoch]
                                epoch_stats.append({
                                    '轮次': int(epoch),
                                    '步数': len(epoch_data),
                                    '平均Loss': f"{epoch_data['loss'].mean():.6f}",
                                    '最小Loss': f"{epoch_data['loss'].min():.6f}",
                                    '最大Loss': f"{epoch_data['loss'].max():.6f}",
                                    '最新Loss': f"{epoch_data['loss'].iloc[-1]:.6f}"
                                })
                            
                            if epoch_stats:
                                st.dataframe(pd.DataFrame(epoch_stats), use_container_width=True, hide_index=True)
                    except Exception as e:
                        st.warning(f"⚠️ 读取实时指标失败: {e}")
        
        else:
            st.error(f"❌ 获取状态失败: {status_response.status_code}")
    
    except requests.exceptions.ConnectionError:
        st.error(f"❌ 无法连接到后端服务: {API_BASE}")
        st.info("💡 请确保后端服务正在运行")
    except Exception as e:
        st.error(f"❌ 发生错误: {str(e)}")
    
    # 自动刷新逻辑
    if auto_refresh and is_training:
        time.sleep(3)
        st.rerun()

# ==================== Tab 3: 效果测试 ====================
with tab3:
    st.header("🧪 测试微调效果")
    
    st.markdown("""
    对比微调前后的模型回答效果：
    - **微调前**: 使用原始 Qwen3模型
    - **微调后**: 使用微调后的 Qwen3+ LoRA adapter
    """)
    
    # 测试问题输入
    test_question = st.text_area(
        "输入测试问题:",
        value="请介绍一下配电网优化控制",
        height=100,
        help="输入你想要测试的问题"
    )
    
    col1, col2 = st.columns(2)
    
    with col1:
        test_before = st.button("🔍 测试微调前", use_container_width=True)
    
    with col2:
        test_after = st.button("🎯 测试微调后", use_container_width=True, type="primary")
    
    # 测试微调前
    if test_before:
        if not HAS_TORCH:
            st.error("❌ 模型测试功能需要安装 torch 和 transformers。请运行: pip install torch transformers peft")
        else:
            with st.spinner("加载原始模型并生成回答..."):
                try:
                    base_model_path = os.getenv("QWEN_MODEL_PATH") or os.getenv("LOCAL_MODEL_PATH") or ""
                    if not base_model_path:
                        st.error("❌ 未设置模型路径！请设置环境变量 QWEN_MODEL_PATH 或 LOCAL_MODEL_PATH")
                        st.stop()
                    tokenizer = AutoTokenizer.from_pretrained(
                        base_model_path,
                        trust_remote_code=True,
                        local_files_only=True
                    )
                    model = AutoModelForCausalLM.from_pretrained(
                        base_model_path,
                        torch_dtype=torch.float16,
                        device_map="auto",
                        trust_remote_code=True,
                        local_files_only=True
                    )
                    
                    input_ids = tokenizer(test_question, return_tensors="pt").to("cuda" if torch.cuda.is_available() else "cpu")
                    output = model.generate(**input_ids, max_new_tokens=256, temperature=0.7)
                    answer = tokenizer.decode(output[0], skip_special_tokens=True)
                    
                    # 移除输入部分，只显示生成的回答
                    if test_question in answer:
                        answer = answer.replace(test_question, "").strip()
                    
                    st.subheader("📝 微调前模型回答")
                    st.markdown(f"<div style='background:#f0f0f0;padding:15px;border-radius:8px;white-space:pre-wrap;'>{answer}</div>", unsafe_allow_html=True)
                    
                except Exception as e:
                    st.error(f"❌ 测试失败: {str(e)}")
    
    # 测试微调后
    if test_after:
        if not HAS_TORCH:
            st.error("❌ 模型测试功能需要安装 torch 和 transformers。请运行: pip install torch transformers peft")
        else:
            adapter_path = "./backend/lora/adapters/latest"
            
            if not os.path.exists(adapter_path):
                st.error("❌ 微调模型不存在！请先完成微调训练。")
            else:
                with st.spinner("加载微调模型并生成回答..."):
                    try:
                        base_model_path = os.getenv("QWEN_MODEL_PATH") or os.getenv("LOCAL_MODEL_PATH") or ""
                        if not base_model_path:
                            st.error("❌ 未设置模型路径！请设置环境变量 QWEN_MODEL_PATH 或 LOCAL_MODEL_PATH")
                            st.stop()
                        tokenizer = AutoTokenizer.from_pretrained(
                            base_model_path,
                            trust_remote_code=True,
                            local_files_only=True
                        )
                        model = AutoModelForCausalLM.from_pretrained(
                            base_model_path,
                            torch_dtype=torch.float16,
                            device_map="auto",
                            trust_remote_code=True,
                            local_files_only=True
                        )
                        model = PeftModel.from_pretrained(model, adapter_path)
                        
                        input_ids = tokenizer(test_question, return_tensors="pt").to("cuda" if torch.cuda.is_available() else "cpu")
                        output = model.generate(**input_ids, max_new_tokens=256, temperature=0.7)
                        answer = tokenizer.decode(output[0], skip_special_tokens=True)
                        
                        # 移除输入部分
                        if test_question in answer:
                            answer = answer.replace(test_question, "").strip()
                        
                        st.subheader("🎯 微调后模型回答")
                        st.markdown(f"<div style='background:#e8f4ff;padding:15px;border-radius:8px;white-space:pre-wrap;'>{answer}</div>", unsafe_allow_html=True)
                        
                        # 保存对比结果
                        st.session_state['test_after_answer'] = answer
                        
                    except Exception as e:
                        st.error(f"❌ 测试失败: {str(e)}")
                        st.info("💡 提示：请确保已完成微调训练，且模型文件存在")
    
    # 显示对比
    if 'test_after_answer' in st.session_state and test_after:
        st.markdown("---")
        st.subheader("📊 对比分析")
        st.info("💡 对比微调前后的回答，评估微调效果")

