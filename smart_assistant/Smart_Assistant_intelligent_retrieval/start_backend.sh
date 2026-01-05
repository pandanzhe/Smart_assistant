#!/bin/bash
# 启动智能检索系统后端服务

echo "=========================================="
echo "🚀 启动智能检索系统后端服务"
echo "=========================================="

# 检查端口是否被占用
if lsof -i :8000 > /dev/null 2>&1; then
    echo "⚠️  端口 8000 已被占用"
    echo ""
    echo "占用端口的进程："
    lsof -i :8000 | grep LISTEN
    echo ""
    read -p "是否要停止占用端口的进程？(y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        PID=$(lsof -ti :8000)
        if [ ! -z "$PID" ]; then
            kill $PID
            sleep 2
            echo "✅ 已停止进程 $PID"
        fi
    else
        echo "💡 可以使用其他端口启动："
        echo "   uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload"
        exit 1
    fi
fi

# 切换到 backend 目录
cd "$(dirname "$0")/backend" || exit 1

# 启动服务
echo ""
echo "📡 启动后端服务（端口 8000）..."
echo "💡 API 文档: http://127.0.0.1:8000/docs"
echo ""

uvicorn main:app --host 0.0.0.0 --port 8000 --reload

