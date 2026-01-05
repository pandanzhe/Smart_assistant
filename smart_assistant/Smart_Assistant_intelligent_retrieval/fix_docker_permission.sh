#!/bin/bash
# Docker 权限修复脚本
# 将当前用户添加到 docker 组，解决 "permission denied" 错误

echo "=========================================="
echo "🔧 Docker 权限修复脚本"
echo "=========================================="
echo ""

# 检查是否以 root 运行
if [ "$EUID" -eq 0 ]; then 
   echo "❌ 请不要使用 sudo 运行此脚本"
   exit 1
fi

# 获取当前用户名
USERNAME=$(whoami)

echo "📋 当前用户: $USERNAME"
echo ""

# 检查用户是否已在 docker 组
if groups | grep -q docker; then
    echo "✅ 用户已在 docker 组中"
    echo "💡 如果仍然无法使用，请尝试重新登录或运行: newgrp docker"
    exit 0
fi

echo "⚠️  用户不在 docker 组中"
echo ""

# 添加用户到 docker 组
echo "🔨 正在添加用户到 docker 组..."
echo "💡 需要输入 sudo 密码"

sudo usermod -aG docker $USERNAME

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ 用户已添加到 docker 组"
    echo ""
    echo "=========================================="
    echo "📝 重要提示："
    echo "=========================================="
    echo "1. 需要重新登录或运行以下命令使更改生效："
    echo "   newgrp docker"
    echo ""
    echo "2. 或者直接注销并重新登录系统"
    echo ""
    echo "3. 验证是否生效："
    echo "   docker ps"
    echo ""
    echo "=========================================="
else
    echo ""
    echo "❌ 添加失败，请手动运行："
    echo "   sudo usermod -aG docker $USERNAME"
    exit 1
fi

