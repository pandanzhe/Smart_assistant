#!/usr/bin/env python3
"""
快速添加示例文档到向量数据库
用法：python add_data.py
"""
import sys
import os

# 添加当前目录到 Python 路径，以便导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from qdrant_utils import QdrantHandler

# 示例文档
docs = [
    {
        "text": "信通公司科技项目启动会将在2025年9月2号召开",
        "metadata": {"filename": "文件1", "category": "项目通知", "source": "示例数据"}
    },
    {
        "text": "南网科技项目启动会将在2025年10月6号召开",
        "metadata": {"filename": "文件2", "category": "项目通知", "source": "示例数据"}
    },
    {
        "text": "工业落地项目启动会将在2025年11月3号召开",
        "metadata": {"filename": "文件3", "category": "项目通知", "source": "示例数据"}
    }
]

if __name__ == "__main__":
    print("=" * 60)
    print("🚀 开始添加示例文档到向量数据库")
    print("=" * 60)
    
    try:
        qdrant = QdrantHandler()
        print("✅ 连接 Qdrant 成功\n")
    except Exception as e:
        print(f"❌ 连接 Qdrant 失败: {e}")
        print("💡 请确保 Qdrant 服务正在运行（端口 6336）")
        exit(1)
    
    # 检查集合信息
    info = qdrant.get_collection_info()
    print(f"📊 当前集合: {info.get('name', 'unknown')}, 文档数: {info.get('points_count', 0)}\n")
    
    # 添加文档
    success_count = 0
    for i, doc in enumerate(docs, 1):
        try:
            qdrant.add_document(
                doc_text=doc["text"],
                metadata=doc["metadata"]
            )
            print(f"✅ [{i}/{len(docs)}] 已添加: {doc['text'][:50]}...")
            success_count += 1
        except Exception as e:
            print(f"❌ [{i}/{len(docs)}] 添加失败: {str(e)}")
    
    # 最终统计
    print("\n" + "=" * 60)
    print(f"📊 添加完成: 成功 {success_count}/{len(docs)} 个")
    
    # 显示更新后的集合信息
    info = qdrant.get_collection_info()
    print(f"📊 当前集合文档数: {info.get('points_count', 0)}")
    print("=" * 60)



# cd intelligent_retrieval/backend
# python add_data.py
