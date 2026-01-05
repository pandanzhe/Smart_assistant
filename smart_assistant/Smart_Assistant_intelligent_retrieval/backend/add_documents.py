#!/usr/bin/env python3
"""
添加文档到向量数据库的脚本
支持添加文本文件和批量文本内容

用法：
    # 添加单个文本文件
    python add_documents.py --file /path/to/document.txt
    
    # 添加多个文本文件
    python add_documents.py --file file1.txt file2.txt
    
    # 添加目录下所有文本文件
    python add_documents.py --dir /path/to/documents/
    
    # 交互式添加文本
    python add_documents.py --interactive
"""

import argparse
import os
import sys
from pathlib import Path
from typing import List

# 添加当前目录到 Python 路径，以便导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from qdrant_utils import QdrantHandler

def add_text_file(file_path: str, qdrant: QdrantHandler):
    """添加单个文本文件"""
    try:
        # 处理相对路径和绝对路径
        file_path = Path(file_path)
        
        # 如果是相对路径且文件不存在，尝试在当前目录查找
        if not file_path.is_absolute() and not file_path.exists():
            # 尝试使用当前工作目录
            current_dir = Path.cwd()
            potential_path = current_dir / file_path
            if potential_path.exists():
                file_path = potential_path
            else:
                # 尝试使用脚本所在目录
                script_dir = Path(__file__).parent
                potential_path = script_dir / file_path
                if potential_path.exists():
                    file_path = potential_path
        
        if not file_path.exists():
            print(f"❌ 文件不存在: {file_path}")
            print(f"💡 提示：")
            print(f"   - 当前工作目录: {Path.cwd()}")
            print(f"   - 脚本所在目录: {Path(__file__).parent}")
            print(f"   - 请使用绝对路径或确保文件在当前目录")
            return False
        
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read().strip()
        
        if not text:
            print(f"⚠️  文件为空: {file_path}")
            return False
        
        qdrant.add_document(
            doc_text=text,
            metadata={
                "filename": file_path.name,
                "file_path": str(file_path),
                "file_type": "text",
                "source": "script"
            }
        )
        
        print(f"✅ 已添加: {file_path.name} ({len(text)} 字符)")
        return True
    except Exception as e:
        print(f"❌ 添加文件失败 {file_path}: {str(e)}")
        return False

def add_directory(dir_path: str, qdrant: QdrantHandler, extensions: List[str] = None):
    """添加目录下所有文本文件"""
    if extensions is None:
        extensions = ['.txt', '.md', '.py', '.js', '.html', '.css']
    
    # 处理相对路径和绝对路径
    dir_path = Path(dir_path)
    
    # 如果是相对路径且目录不存在，尝试在当前目录查找
    if not dir_path.is_absolute() and (not dir_path.exists() or not dir_path.is_dir()):
        current_dir = Path.cwd()
        potential_path = current_dir / dir_path
        if potential_path.exists() and potential_path.is_dir():
            dir_path = potential_path
        else:
            script_dir = Path(__file__).parent
            potential_path = script_dir / dir_path
            if potential_path.exists() and potential_path.is_dir():
                dir_path = potential_path
    
    if not dir_path.exists() or not dir_path.is_dir():
        print(f"❌ 目录不存在: {dir_path}")
        print(f"💡 提示：")
        print(f"   - 当前工作目录: {Path.cwd()}")
        print(f"   - 脚本所在目录: {Path(__file__).parent}")
        print(f"   - 请使用绝对路径或确保目录存在")
        return
    
    success_count = 0
    fail_count = 0
    
    for file_path in dir_path.rglob('*'):
        if file_path.is_file() and file_path.suffix in extensions:
            if add_text_file(str(file_path), qdrant):
                success_count += 1
            else:
                fail_count += 1
    
    print(f"\n📊 统计: 成功 {success_count} 个, 失败 {fail_count} 个")

def interactive_add(qdrant: QdrantHandler):
    """交互式添加文本"""
    print("=" * 60)
    print("📝 交互式添加文档")
    print("=" * 60)
    print("输入文本内容（输入 'END' 结束）:\n")
    
    lines = []
    while True:
        line = input()
        if line.strip() == 'END':
            break
        lines.append(line)
    
    text = '\n'.join(lines).strip()
    if not text:
        print("⚠️  文本为空，未添加")
        return
    
    # 询问元数据
    filename = input("\n文件名（可选，直接回车跳过）: ").strip() or "手动输入"
    tags = input("标签（可选，用逗号分隔）: ").strip()
    
    metadata = {
        "filename": filename,
        "file_type": "text",
        "source": "interactive"
    }
    
    if tags:
        metadata["tags"] = [tag.strip() for tag in tags.split(',')]
    
    qdrant.add_document(doc_text=text, metadata=metadata)
    print(f"✅ 已添加文档: {filename} ({len(text)} 字符)")

def main():
    parser = argparse.ArgumentParser(
        description="添加文档到向量数据库",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 添加单个文件
  python add_documents.py --file document.txt
  
  # 添加多个文件
  python add_documents.py --file file1.txt file2.txt
  
  # 添加目录下所有文本文件
  python add_documents.py --dir /path/to/documents/
  
  # 交互式添加
  python add_documents.py --interactive
        """
    )
    
    parser.add_argument(
        '--file',
        nargs='+',
        help='要添加的文本文件路径（可多个）'
    )
    parser.add_argument(
        '--dir',
        help='要添加的目录路径（递归添加所有文本文件）'
    )
    parser.add_argument(
        '--interactive',
        action='store_true',
        help='交互式添加文本'
    )
    
    args = parser.parse_args()
    
    # 初始化 Qdrant
    print("🔗 正在连接 Qdrant...")
    try:
        qdrant = QdrantHandler()
        print("✅ 连接成功")
    except Exception as e:
        print(f"❌ 连接 Qdrant 失败: {e}")
        print("💡 请确保 Qdrant 服务正在运行（端口 6336）")
        sys.exit(1)
    
    # 检查集合信息
    info = qdrant.get_collection_info()
    print(f"📊 当前集合: {info.get('name', 'unknown')}, 文档数: {info.get('points_count', 0)}\n")
    
    # 执行添加操作
    if args.interactive:
        interactive_add(qdrant)
    elif args.dir:
        add_directory(args.dir, qdrant)
    elif args.file:
        success_count = 0
        fail_count = 0
        
        print(f"\n📂 当前工作目录: {Path.cwd()}")
        print(f"📝 准备添加 {len(args.file)} 个文件\n")
        
        for i, file_path in enumerate(args.file, 1):
            print(f"[{i}/{len(args.file)}] 处理: {file_path}")
            if add_text_file(file_path, qdrant):
                success_count += 1
            else:
                fail_count += 1
        
        print(f"\n📊 统计: 成功 {success_count} 个, 失败 {fail_count} 个")
        
        # 显示最终集合信息
        if success_count > 0:
            info = qdrant.get_collection_info()
            print(f"📊 当前集合文档数: {info.get('points_count', 0)}")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()

