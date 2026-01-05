#!/bin/bash
# ============================================================
# 检查 Smart_Assistant_chat 所需的服务状态
# ============================================================

echo "=========================================="
echo "检查服务状态"
echo "=========================================="

# 检查 Qdrant（端口 6333）
echo ""
echo "📦 Qdrant 服务（端口 6333）:"
if curl -s http://127.0.0.1:6333/health >/dev/null 2>&1; then
    echo "   ✅ 运行中"
    echo "   📊 状态: $(curl -s http://127.0.0.1:6333/health | head -1)"
    echo "   🔗 Web UI: http://127.0.0.1:6333/dashboard"
    
    # 检查容器
    if docker ps --format "{{.Names}}" | grep -q "qdrant"; then
        echo "   🐳 容器: $(docker ps --format "{{.Names}}\t{{.Status}}" | grep qdrant)"
    fi
else
    echo "   ❌ 未运行"
    echo "   💡 启动命令: ./start_services.sh"
fi

# 检查 Neo4j（端口 7687）
echo ""
echo "📦 Neo4j 服务（端口 7687）:"
if nc -zv 127.0.0.1 7687 2>&1 | grep -q "succeeded"; then
    echo "   ✅ 运行中"
    echo "   🔗 Bolt: bolt://127.0.0.1:7687"
    echo "   🔗 Browser: http://127.0.0.1:7474"
    
    # 检查容器
    if docker ps --format "{{.Names}}" | grep -q "neo4j"; then
        echo "   🐳 容器: $(docker ps --format "{{.Names}}\t{{.Status}}" | grep neo4j)"
    fi
else
    echo "   ❌ 未运行"
    echo "   💡 启动命令: ./start_services.sh"
fi

# 显示所有相关容器
echo ""
echo "=========================================="
echo "相关 Docker 容器:"
echo "=========================================="
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}" | grep -E "qdrant|neo4j|NAME" || echo "没有找到相关容器"

echo ""

