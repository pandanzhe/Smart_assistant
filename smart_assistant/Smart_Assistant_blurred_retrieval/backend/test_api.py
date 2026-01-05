#!/usr/bin/env python3
"""
模糊检索助手 API 测试脚本
用法：python test_api.py
"""

import requests
import json
import time
import os
from typing import Dict, Any

API_BASE = os.getenv("API_BASE", "http://localhost:8000")


def print_section(title: str):
    """打印分隔线"""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def test_health_check():
    """测试健康检查接口"""
    print_section("1. 健康检查接口")
    
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        response.raise_for_status()
        data = response.json()
        print(f"✅ 服务状态: {data.get('status')}")
        print(f"✅ 集合名称: {data.get('collection')}")
        return True
    except requests.exceptions.RequestException as e:
        print(f"❌ 健康检查失败: {str(e)}")
        return False


def test_search():
    """测试模糊词检索接口"""
    print_section("2. 模糊词检索接口")
    
    test_cases = [
        {"query": "电解槽", "top_k": 5},
        {"query": "强化学习", "top_k": 3},
        {"query": "深度学习", "top_k": 3},
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n测试用例 {i}: {test_case['query']}")
        try:
            response = requests.post(
                f"{API_BASE}/search",
                json=test_case,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("result"):
                print(f"  ✅ 找到 {len(data['result'])} 个匹配结果:")
                for idx, item in enumerate(data["result"], 1):
                    print(f"    {idx}. {item['模糊词']} (相似度: {item['相似度']})")
                    print(f"       近义词: {', '.join(item['近义词组'][:3])}")
            else:
                print(f"  ⚠️  未找到匹配结果: {data.get('message', '')}")
        except requests.exceptions.RequestException as e:
            print(f"  ❌ 请求失败: {str(e)}")


def test_add_word():
    """测试添加模糊词接口"""
    print_section("3. 添加模糊词接口")
    
    test_words = [
        {
            "word": "测试词1",
            "synonyms": ["测试同义词1", "测试同义词2"]
        },
        {
            "word": "测试词2",
            "synonyms": ["测试同义词3"]
        }
    ]
    
    for word_data in test_words:
        print(f"\n添加: {word_data['word']}")
        try:
            response = requests.post(
                f"{API_BASE}/add_word",
                json=word_data,
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            print(f"  ✅ {data.get('message')}")
            print(f"  📝 Point ID: {data.get('point_id')}")
        except requests.exceptions.RequestException as e:
            print(f"  ❌ 添加失败: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_data = e.response.json()
                    print(f"     错误详情: {error_data.get('detail', '')}")
                except:
                    pass


def test_delete_word():
    """测试删除模糊词接口"""
    print_section("4. 删除模糊词接口")
    
    test_words = ["测试词1", "测试词2"]
    
    for word in test_words:
        print(f"\n删除: {word}")
        try:
            response = requests.post(
                f"{API_BASE}/delete_word",
                json={"word": word},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            print(f"  ✅ {data.get('message')}")
        except requests.exceptions.RequestException as e:
            print(f"  ❌ 删除失败: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                try:
                    error_data = e.response.json()
                    print(f"     错误详情: {error_data.get('detail', '')}")
                except:
                    pass


def test_error_handling():
    """测试错误处理"""
    print_section("5. 错误处理测试")
    
    # 测试空查询词
    print("\n测试空查询词:")
    try:
        response = requests.post(
            f"{API_BASE}/search",
            json={"query": "", "top_k": 5},
            timeout=10
        )
        print(f"  状态码: {response.status_code}")
        if response.status_code != 200:
            print(f"  ✅ 正确返回错误状态码")
    except Exception as e:
        print(f"  ❌ 测试失败: {str(e)}")
    
    # 测试无效参数
    print("\n测试无效参数 (top_k > 100):")
    try:
        response = requests.post(
            f"{API_BASE}/search",
            json={"query": "测试", "top_k": 200},
            timeout=10
        )
        print(f"  状态码: {response.status_code}")
        if response.status_code == 422:
            print(f"  ✅ 正确返回验证错误")
    except Exception as e:
        print(f"  ❌ 测试失败: {str(e)}")


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 模糊检索助手 API 测试")
    print("=" * 60)
    print(f"📡 API 地址: {API_BASE}\n")
    
    # 检查服务是否可用
    if not test_health_check():
        print("\n❌ 无法连接到后端服务，请确保服务已启动")
        print(f"   启动命令: uvicorn backend.main:app --host 0.0.0.0 --port 8000")
        return
    
    # 执行测试
    test_search()
    test_add_word()
    test_delete_word()
    test_error_handling()
    
    # 总结
    print_section("测试完成")
    print("✅ 所有测试执行完成")
    print(f"📚 查看 API 文档: {API_BASE}/docs")
    print(f"📖 查看 ReDoc: {API_BASE}/redoc")


if __name__ == "__main__":
    main()

