# ============================================================
# 微调训练监控前端界面
# ============================================================

import streamlit as st
import requests
import pandas as pd
import time
import os

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8668")

st.set_page_config(
    page_title="模型微调训练监控",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🧠 模型微调训练监控")
st.markdown("监控 LoRA 微调训练过程，查看每轮每步的 Loss 数据")

# ==================== 侧边栏 ====================
with st.sidebar:
    st.header("⚙️ 训练配置")
    
    # 训练参数配置
    local_model_path = st.text_input(
        "本地模型路径（可选）",
        value="",
        help="如果设置了本地模型路径，将优先使用本地模型，避免网络下载"
    )
    
    base_model = st.text_input(
        "基础模型（HuggingFace）",
        value="Qwen/Qwen2.5-7B-Instruct",
        help="如果未设置本地模型路径，将从 HuggingFace 下载此模型"
    )
    
    train_data_path = st.text_input(
        "训练数据路径",
        value="./data/finetune/mem_finetune.json",
        help="训练数据 JSON 文件路径"
    )
    
    col1, col2 = st.columns(2)
    epochs = col1.number_input("训练轮数", min_value=1, max_value=10, value=3)
    batch_size = col2.number_input("批次大小", min_value=1, max_value=8, value=1)
    
    learning_rate = st.slider("学习率", min_value=1e-5, max_value=1e-2, value=1e-4, format="%.5f")
    
    if st.button("🚀 开始训练", type="primary", use_container_width=True):
        try:
            payload = {
                "base_model": base_model,
                "local_model_path": local_model_path if local_model_path else None,
                "train_data_path": train_data_path,
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": learning_rate
            }
            
            response = requests.post(f"{API_BASE}/train_lora", json=payload, timeout=10)
            if response.status_code == 200:
                st.success("✅ 训练任务已启动！")
                st.json(response.json())
            else:
                st.error(f"❌ 启动失败: {response.status_code}")
                st.json(response.json())
        except Exception as e:
            st.error(f"❌ 请求失败: {str(e)}")
    
    st.markdown("---")
    if st.button("🔄 刷新状态", use_container_width=True):
        st.rerun()

# ==================== 主界面 ====================
st.markdown("### 📊 训练状态")

# 自动刷新
auto_refresh = st.checkbox("自动刷新（每5秒）", value=True)

# 获取训练状态
try:
    status_response = requests.get(f"{API_BASE}/training_status", timeout=5)
    if status_response.status_code == 200:
        status_data = status_response.json()
        
        # 显示状态卡片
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
        else:
            col3.metric("错误", "✅ 无错误", delta=None)
        
        # 显示错误信息
        if status_data.get("error"):
            st.error(f"❌ 训练错误: {status_data['error']}")
        
        # 显示基本指标
        metrics = status_data.get("metrics")
        if metrics:
            st.markdown("### 📈 训练指标")
            
            # 最终损失
            final_loss = metrics.get("final_loss")
            if final_loss:
                st.metric("最终损失 (Loss)", f"{final_loss:.4f}")
            
            # 训练统计
            col1, col2, col3 = st.columns(3)
            col1.metric("训练样本数", metrics.get("total_samples", "N/A"))
            col2.metric("训练轮数", metrics.get("total_epochs", "N/A"))
            samples_per_second = metrics.get("samples_per_second")
            if samples_per_second:
                col3.metric("训练速度", f"{samples_per_second:.2f} 样本/秒")
            
            # 详细指标
            detailed_metrics = metrics.get("detailed_metrics", {})
            if detailed_metrics:
                st.markdown("### 📊 训练过程 Loss 数据")
                
                # 损失数据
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
        else:
            if is_training:
                st.info("🔄 训练正在进行中，请稍候...")
            else:
                st.info("💡 暂无训练指标，请先启动训练任务")
    
    else:
        st.error(f"❌ 获取状态失败: {status_response.status_code}")

except requests.exceptions.ConnectionError:
    st.error(f"❌ 无法连接到后端服务: {API_BASE}")
    st.info("💡 请确保后端服务正在运行：")
    st.code("cd backend/lora\nuvicorn lora_api:app --host 0.0.0.0 --port 8668 --reload", language="bash")
except Exception as e:
    st.error(f"❌ 发生错误: {str(e)}")

# 自动刷新逻辑
if auto_refresh and status_data.get("is_training", False):
    time.sleep(5)
    st.rerun()

