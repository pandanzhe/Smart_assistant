#!/bin/bash
# ============================================================
# 启动 Smart_Assistant_chat 所需的服务（Qdrant 和 Neo4j）
# ============================================================

set -e

echo "=========================================="
echo "启动 Smart_Assistant_chat 服务"
echo "=========================================="

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ============================================================
# 1. 检查并启动 Qdrant（端口 6333）
# ============================================================
echo ""
echo "📦 检查 Qdrant 服务（端口 6333）..."

# 检查端口是否被占用
if lsof -Pi :6333 -sTCP:LISTEN -t >/dev/null 2>&1 || nc -zv 127.0.0.1 6333 2>&1 | grep -q "succeeded"; then
    echo "✅ Qdrant 服务已在运行（端口 6333）"
else
    echo "⚠️  Qdrant 服务未运行，正在启动..."
    
    # 检查是否已有名为 qdrant_chat 的容器
    if docker ps -a --format "{{.Names}}" | grep -q "^qdrant_chat$"; then
        echo "   发现已存在的容器 qdrant_chat，正在启动..."
        docker start qdrant_chat
    else
        echo "   创建新的 Qdrant 容器..."
        docker run -d --name qdrant_chat \
          -p 6333:6333 \
          -p 6334:6334 \
          -v "$(pwd)/qdrant_storage:/qdrant/storage" \
          qdrant/qdrant:latest
    fi
    
    # 等待服务启动
    echo "   等待 Qdrant 服务启动..."
    for i in {1..30}; do
        if curl -s http://127.0.0.1:6333/health >/dev/null 2>&1; then
            echo "✅ Qdrant 服务启动成功！"
            break
        fi
        sleep 1
    done
    
    if ! curl -s http://127.0.0.1:6333/health >/dev/null 2>&1; then
        echo "❌ Qdrant 服务启动失败，请检查日志：docker logs qdrant_chat"
        exit 1
    fi
fi

# ============================================================
# 2. 检查并启动 Neo4j（端口 7687）
# ============================================================
echo ""
echo "📦 检查 Neo4j 服务（端口 7687）..."

# 检查端口是否被占用
if nc -zv 127.0.0.1 7687 2>&1 | grep -q "succeeded"; then
    echo "✅ Neo4j 服务已在运行（端口 7687）"
else
    echo "⚠️  Neo4j 服务未运行，正在启动..."
    
    # 检查是否已有名为 neo4j_chat 的容器
    if docker ps -a --format "{{.Names}}" | grep -q "^neo4j_chat$"; then
        echo "   发现已存在的容器 neo4j_chat，正在启动..."
        docker start neo4j_chat
    else
        echo "   创建新的 Neo4j 容器..."
        docker run -d --name neo4j_chat \
          -p 7474:7474 \
          -p 7687:7687 \
          -e NEO4J_AUTH=neo4j/test1234 \
          -e NEO4J_dbms_memory_pagecache_size=1G \
          -e NEO4J_dbms_memory_heap_max__size=1G \
          -v "$(pwd)/neo4j_data:/data" \
          -v "$(pwd)/neo4j_logs:/logs" \
          -v "$(pwd)/neo4j_plugins:/plugins" \
          neo4j:3.5
    fi
    
    # 等待服务启动
    echo "   等待 Neo4j 服务启动..."
    for i in {1..60}; do
        if nc -zv 127.0.0.1 7687 2>&1 | grep -q "succeeded"; then
            echo "✅ Neo4j 服务启动成功！"
            break
        fi
        sleep 1
    done
    
    if ! nc -zv 127.0.0.1 7687 2>&1 | grep -q "succeeded"; then
        echo "❌ Neo4j 服务启动失败，请检查日志：docker logs neo4j_chat"
        exit 1
    fi
fi

# ============================================================
# 3. 验证服务状态
# ============================================================
echo ""
echo "=========================================="
echo "服务状态检查"
echo "=========================================="

# 检查 Qdrant
if curl -s http://127.0.0.1:6333/health >/dev/null 2>&1; then
    echo "✅ Qdrant: http://127.0.0.1:6333 (运行中)"
else
    echo "❌ Qdrant: http://127.0.0.1:6333 (未运行)"
fi

# 检查 Neo4j
if nc -zv 127.0.0.1 7687 2>&1 | grep -q "succeeded"; then
    echo "✅ Neo4j: bolt://127.0.0.1:7687 (运行中)"
else
    echo "❌ Neo4j: bolt://127.0.0.1:7687 (未运行)"
fi

echo ""
echo "=========================================="
echo "✅ 所有服务已就绪！"
echo "=========================================="
echo ""
echo "💡 提示："
echo "   - Qdrant Web UI: http://127.0.0.1:6333/dashboard"
echo "   - Neo4j Browser: http://127.0.0.1:7474"
echo "   - 停止服务: docker stop qdrant_chat neo4j_chat"
echo "   - 查看日志: docker logs qdrant_chat 或 docker logs neo4j_chat"
echo ""

