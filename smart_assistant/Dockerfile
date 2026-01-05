# Smart_Assistant 通用后端镜像（支持多子项目）
FROM python:3.11-slim

ARG TORCH_VERSION=2.6.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 可配置的 PyPI 源（构建时可用 --build-arg PIP_INDEX_URL=... 覆盖）
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}
ENV PIP_ROOT_USER_ACTION=ignore

# 基础系统依赖：git（安装 BLIP）、ffmpeg（Whisper/音频处理）、libsndfile1（音频解码）
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    ffmpeg \
    libsndfile1 \
    # OpenCV/easyocr 运行期常见依赖，防止后续导入报错
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
 && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ninja-build cmake && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN mkdir -p /app/Smart_Assistant

# 拷贝 Smart_Assistant 全部源码（便于选择不同子项目）
COPY . /app/Smart_Assistant

# 升级 pip
RUN python -m pip install --no-cache-dir --upgrade pip

# 预装 CPU 版 PyTorch，避免默认轮子过大或 CUDA 初始化问题
RUN pip install --no-cache-dir torch==${TORCH_VERSION} --index-url https://download.pytorch.org/whl/cpu

# 安装与 torch 匹配的视觉/音频库（CPU 版），修复 torchvision 算子缺失
# 说明：torch==${TORCH_VERSION} 为 2.6.0，对应 torchvision==0.21.0、torchaudio==2.6.0
RUN pip install --no-cache-dir torchvision==0.21.0 torchaudio==${TORCH_VERSION} --index-url https://download.pytorch.org/whl/cpu

# 安装各子项目依赖（按实际存在的 requirements.txt）
RUN python -m pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_chat/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_common_QA/backend/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_blurred_retrieval/backend/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_intelligent_retrieval/backend/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_model_optimization/backend/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_monitor/requirements.txt && \
    pip install --no-cache-dir -r /app/Smart_Assistant/Smart_Assistant_vision/backend/requirements.txt 

# 入口脚本
# RUN git clone https://github.com/salesforce/BLIP.git /app/Smart_Assistant/Smart_Assistant_vision/backend/BLIP


# 暴露常用端口（具体启动由入口脚本决定）：
# 8000（chat/common_QA/blurred/intelligent）、8668（model_optimization）、9000（monitor）、8090（vision）
EXPOSE 8000  8002 8003 8004 8668 9000 8090

RUN chmod +x /app/Smart_Assistant/start_all.sh
CMD ["/bin/sh", "/app/Smart_Assistant/start_all.sh"]
