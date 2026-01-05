#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 Qdrant 记忆库导出样本，生成 LoRA 微调数据 mem_finetune.json
--------------------------------------------------------------
功能：
  1. 连接本地 Qdrant；
  2. 读取 collection "memories" 中的用户历史对话；
  3. 转换为 {"instruction": "...", "output": "..."} 格式；
  4. 保存为 ./data/finetune/mem_finetune.json。

运行：
  python scripts/export_memories.py
"""

import os
import json
from datetime import datetime
from qdrant_client import QdrantClient

# ==========================
# 连接配置
# ==========================
QDRANT_URL = "http://127.0.0.1:6333"
COLLECTION = "memories"
USER_ID = "user001"   # 可根据需要修改

# 输出路径：相对于项目根目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))
OUTPUT_PATH = os.path.join(PROJECT_ROOT, "data", "finetune", "mem_finetune.json")
LIMIT = 500  # 导出样本数量上限

# ==========================
# 主函数
# ==========================
def export_memories():
    client = QdrantClient(url=QDRANT_URL)
    if not os.path.exists(os.path.dirname(OUTPUT_PATH)):
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    print(f"📦 Connecting Qdrant at {QDRANT_URL} ...")
    points = client.scroll(
        collection_name=COLLECTION,
        scroll_filter={
            "must": [{"key": "user_id", "match": {"value": USER_ID}}],
        },
        limit=LIMIT,
        with_payload=True,
    )[0]

    if not points:
        print("⚠️ No memory found for user:", USER_ID)
        return

    dataset = []
    for p in points:
        payload = p.payload or {}
        text = payload.get("memory", "")
        if not text or len(text.strip()) < 5:
            continue

        # 拆分成 instruction + output（粗略匹配）
        if "：" in text:
            parts = text.split("：", 1)
            instruction = parts[0].replace("文本", "").strip()
            output = parts[1].strip()
        else:
            instruction = text[:50]
            output = text

        dataset.append({
            "instruction": instruction,
            "output": output,
            "source": payload.get("source", "memory"),
            "created_at": payload.get("created_at", datetime.now().isoformat())
        })

    if len(dataset) == 0:
        print("⚠️ No valid memory samples found, creating example data...")
        _create_example_data()
    else:
        with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        print(f"✅ Exported {len(dataset)} memory samples to {OUTPUT_PATH}")


def _create_example_data():
    """创建示例训练数据"""
    example_data = [
        {
            "instruction": "请介绍一下配电网优化控制",
            "output": "配电网优化控制通过调节电压和无功功率，确保电网稳定运行。主要包括：1) 电压控制：维持电压在允许范围内；2) 无功补偿：通过电容器、电抗器等设备调节无功功率；3) 负荷平衡：合理分配负荷，避免过载；4) 故障处理：快速隔离故障，恢复供电。",
            "source": "example",
            "created_at": datetime.now().isoformat()
        },
        {
            "instruction": "什么是智能电网",
            "output": "智能电网是集成了先进传感、通信、控制技术的现代化电力系统。它能够：1) 实时监测电网状态；2) 自动优化运行；3) 支持分布式能源接入；4) 提高供电可靠性和效率；5) 实现需求响应和负荷管理。",
            "source": "example",
            "created_at": datetime.now().isoformat()
        },
        {
            "instruction": "配电网络的主要组成部分有哪些",
            "output": "配电网络主要由以下部分组成：1) 配电线路：中压和低压线路，负责电能传输；2) 配电变压器：将中压转换为低压；3) 开关设备：断路器、隔离开关等，用于控制和保护；4) 配电室：安装设备的场所；5) 用户接入点：连接终端用户的接口。",
            "source": "example",
            "created_at": datetime.now().isoformat()
        }
    ]
    
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(example_data, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Created {len(example_data)} example samples at {OUTPUT_PATH}")
    print("💡 提示：这些是示例数据，建议先使用 Smart_Assistant_chat 生成真实的记忆数据")


# ==========================
# 程序入口
# ==========================
if __name__ == "__main__":
    export_memories()
