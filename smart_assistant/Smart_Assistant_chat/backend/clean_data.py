#!/usr/bin/env python3
"""
清空 Qdrant 和 Neo4j 数据库脚本
用法：python clean_data.py [--all] [--no-confirm]
  --all: 清空所有集合（默认只清空 memories 集合）
  --no-confirm: 非交互式模式，直接删除（危险！）

注意：请确保在 data_copilot 环境中运行此脚本
"""

import os
import sys

# 检查必要的依赖
try:
    from qdrant_client import QdrantClient
except ImportError:
    print("❌ 错误：未找到 qdrant-client 模块")
    print("💡 请确保在 data_copilot 环境中运行此脚本：")
    print("   conda activate data_copilot")
    print("   或")
    print("   pip install qdrant-client")
    sys.exit(1)

try:
    from neo4j import GraphDatabase
except ImportError:
    print("❌ 错误：未找到 neo4j 模块")
    print("💡 请确保在 data_copilot 环境中运行此脚本：")
    print("   conda activate data_copilot")
    print("   或")
    print("   pip install neo4j")
    sys.exit(1)

# 配置（与 backend.py 保持一致）
QDRANT_HOST = os.getenv("QDRANT_HOST", "127.0.0.1")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "memories")

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "test1234")

# 解析命令行参数
CLEAR_ALL = "--all" in sys.argv
NO_CONFIRM = "--no-confirm" in sys.argv

def clear_qdrant():
    """清空 Qdrant 向量数据库"""
    print("=" * 60)
    if CLEAR_ALL:
        print("🗑️  开始清空 Qdrant 所有集合")
    else:
        print(f"🗑️  开始清空 Qdrant 集合: {QDRANT_COLLECTION}")
    print("=" * 60)
    print(f"📡 Qdrant 地址: {QDRANT_HOST}:{QDRANT_PORT}\n")
    
    try:
        qdrant = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        
        if CLEAR_ALL:
            # 获取所有集合
            collections = qdrant.get_collections()
            collection_names = [c.name for c in collections.collections]
            
            if not collection_names:
                print("⚠️  Qdrant 中没有集合")
                return
            
            print(f"📋 找到 {len(collection_names)} 个集合: {', '.join(collection_names)}")
            
            # 显示集合信息
            print("\n集合列表:")
            for i, name in enumerate(collection_names, 1):
                try:
                    info = qdrant.get_collection(name)
                    print(f"  {i}. {name} (点数: {info.points_count})")
                except:
                    print(f"  {i}. {name}")
            
            # 询问用户确认（除非是 --no-confirm 模式）
            if not NO_CONFIRM:
                print("\n⚠️  警告：这将删除所有集合！")
                confirm = input("❓ 确认删除所有集合？(yes/no): ").strip().lower()
                if confirm != "yes":
                    print("❌ 操作已取消")
                    return
            
            # 删除所有集合
            deleted_count = 0
            for collection_name in collection_names:
                try:
                    qdrant.delete_collection(collection_name)
                    print(f"✅ 已删除集合: {collection_name}")
                    deleted_count += 1
                except Exception as e:
                    print(f"❌ 删除集合 {collection_name} 失败: {str(e)}")
            
            print(f"\n✅ 成功删除 {deleted_count}/{len(collection_names)} 个集合")
        else:
            # 只清空 memories 集合
            try:
                info = qdrant.get_collection(QDRANT_COLLECTION)
                point_count = info.points_count
                print(f"📊 集合 '{QDRANT_COLLECTION}' 当前有 {point_count} 个数据点")
                
                if point_count == 0:
                    print("⚠️  集合中已无数据")
                    return
                
                # 询问用户确认（除非是 --no-confirm 模式）
                if not NO_CONFIRM:
                    print(f"\n⚠️  警告：这将删除集合 '{QDRANT_COLLECTION}' 中的所有数据！")
                    confirm = input("❓ 确认删除？(yes/no): ").strip().lower()
                    if confirm != "yes":
                        print("❌ 操作已取消")
                        return
                
                # 删除集合并重新创建
                qdrant.delete_collection(QDRANT_COLLECTION)
                print(f"✅ 已删除集合: {QDRANT_COLLECTION}")
                
                # 重新创建集合（保持原有配置）
                from qdrant_client.http import models
                qdrant.create_collection(
                    collection_name=QDRANT_COLLECTION,
                    vectors_config=models.VectorParams(size=1024, distance=models.Distance.COSINE)
                )
                print(f"✅ 已重新创建集合: {QDRANT_COLLECTION} (空集合)")
                
            except Exception as e:
                if "doesn't exist" in str(e) or "not found" in str(e):
                    print(f"⚠️  集合 '{QDRANT_COLLECTION}' 不存在")
                else:
                    raise
        
    except Exception as e:
        print(f"❌ 清空 Qdrant 失败: {str(e)}")
        raise

def clear_neo4j():
    """清空 Neo4j 知识图谱数据库"""
    print("\n" + "=" * 60)
    print("🗑️  开始清空 Neo4j 知识图谱数据库")
    print("=" * 60)
    print(f"📡 Neo4j 地址: {NEO4J_URI}\n")
    
    try:
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
        with driver.session() as session:
            # 获取节点和关系数量
            result = session.run("MATCH (n) RETURN count(n) as count")
            node_count = result.single()["count"]
            
            result = session.run("MATCH ()-[r]->() RETURN count(r) as count")
            rel_count = result.single()["count"]
            
            print(f"📊 当前数据统计:")
            print(f"  - 节点数: {node_count}")
            print(f"  - 关系数: {rel_count}")
            
            if node_count == 0 and rel_count == 0:
                print("⚠️  Neo4j 中已无数据")
                return
            
            # 询问用户确认（除非是 --no-confirm 模式）
            if not NO_CONFIRM:
                print("\n⚠️  警告：这将删除所有节点和关系！")
                confirm = input("❓ 确认删除所有节点和关系？(yes/no): ").strip().lower()
                if confirm != "yes":
                    print("❌ 操作已取消")
                    return
            
            # 删除所有节点和关系
            session.run("MATCH (n) DETACH DELETE n")
            print("✅ 已清空 Neo4j 所有节点与关系")
        
        driver.close()
        
    except Exception as e:
        print(f"❌ 清空 Neo4j 失败: {str(e)}")
        raise

def main():
    """主函数"""
    print("=" * 60)
    print("🧹 数据清理工具")
    print("=" * 60)
    print("此工具将清空 Qdrant 和 Neo4j 数据库中的所有数据")
    print("⚠️  请谨慎操作！\n")
    
    # 清空 Qdrant
    clear_qdrant()
    
    # 清空 Neo4j
    clear_neo4j()
    
    print("\n" + "=" * 60)
    print("✅ 数据清理完成")
    print("=" * 60)

if __name__ == "__main__":
    main()
