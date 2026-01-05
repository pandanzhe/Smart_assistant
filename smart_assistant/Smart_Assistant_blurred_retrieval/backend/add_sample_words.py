#!/usr/bin/env python3
"""
批量添加示例模糊词到词库
用法：python add_sample_words.py
"""

import requests
import json
import time
import os

# API 地址
API_BASE = os.getenv("API_BASE", "http://localhost:8000")

# 十组典型的模糊词组
SAMPLE_WORDS = [
    {
        "word": "电解槽",
        "synonyms": ["电解装置", "电解反应槽", "电解设备", "电解容器"]
    },
    {
        "word": "铝电解槽",
        "synonyms": ["铝电解槽体", "铝电解槽设备", "铝电解反应器", "铝电解容器"]
    },
    {
        "word": "强化学习",
        "synonyms": ["增强学习", "RL", "Reinforcement Learning", "强化学习算法"]
    },
    {
        "word": "深度学习",
        "synonyms": ["深度神经网络", "DNN", "Deep Learning", "深度神经网络模型"]
    },
    {
        "word": "机器学习",
        "synonyms": ["ML", "Machine Learning", "机器智能", "自动学习"]
    },
    {
        "word": "自然语言处理",
        "synonyms": ["NLP", "自然语言理解", "文本处理", "语言智能"]
    },
    {
        "word": "向量数据库",
        "synonyms": ["向量存储", "向量检索库", "嵌入数据库", "相似度搜索库"]
    },
    {
        "word": "知识图谱",
        "synonyms": ["知识网络", "实体关系图", "KG", "知识库图谱"]
    },
    {
        "word": "人工智能",
        "synonyms": ["AI", "Artificial Intelligence", "机器智能", "智能系统"]
    },
    {
        "word": "数据挖掘",
        "synonyms": ["数据发现", "Data Mining", "知识发现", "数据分析"]
    }
]


def add_word(word: str, synonyms: list) -> bool:
    """添加单个模糊词"""
    url = f"{API_BASE}/add_word"
    payload = {
        "word": word,
        "synonyms": synonyms
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()
        print(f"✅ 成功添加: {word} (近义词: {', '.join(synonyms)})")
        return True
    except requests.exceptions.RequestException as e:
        print(f"❌ 添加失败: {word} - {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_data = e.response.json()
                print(f"   错误详情: {error_data}")
            except:
                print(f"   响应内容: {e.response.text}")
        return False


def main():
    """主函数：批量添加模糊词"""
    print("=" * 60)
    print("🚀 开始批量添加模糊词到词库")
    print("=" * 60)
    print(f"📡 API 地址: {API_BASE}\n")
    
    # 检查 API 是否可用
    try:
        health_url = f"{API_BASE}/health"
        response = requests.get(health_url, timeout=5)
        if response.status_code == 200:
            print(f"✅ 后端服务连接正常\n")
        else:
            print(f"⚠️  后端服务响应异常: {response.status_code}\n")
    except requests.exceptions.RequestException as e:
        print(f"❌ 无法连接到后端服务: {str(e)}")
        print(f"   请确保后端服务已启动在 {API_BASE}\n")
        return
    
    # 批量添加
    success_count = 0
    fail_count = 0
    
    for i, word_data in enumerate(SAMPLE_WORDS, 1):
        print(f"[{i}/{len(SAMPLE_WORDS)}] 正在添加: {word_data['word']}")
        if add_word(word_data['word'], word_data['synonyms']):
            success_count += 1
        else:
            fail_count += 1
        time.sleep(0.5)  # 避免请求过快
    
    # 统计结果
    print("\n" + "=" * 60)
    print("📊 添加完成统计")
    print("=" * 60)
    print(f"✅ 成功: {success_count} 个")
    print(f"❌ 失败: {fail_count} 个")
    print(f"📝 总计: {len(SAMPLE_WORDS)} 个")
    print("=" * 60)


if __name__ == "__main__":
    main()

