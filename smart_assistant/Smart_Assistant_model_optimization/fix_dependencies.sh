#!/bin/bash
# 修复 Qwen3 模型依赖问题

echo "=========================================="
echo "🔧 修复 Qwen3 模型依赖"
echo "=========================================="

echo ""
echo "📦 更新 transformers 到支持 Qwen3 的版本..."
pip install --upgrade "transformers>=4.51.0"

echo ""
echo "📦 更新 tokenizers 到兼容版本..."
pip install "tokenizers>=0.22.0,<=0.23.0"

echo ""
echo "✅ 检查版本..."
python3.11 -c "import transformers, tokenizers; print('transformers:', transformers.__version__); print('tokenizers:', tokenizers.__version__)"

echo ""
echo "✅ 依赖修复完成！"
echo "💡 现在可以重新运行微调训练了"

