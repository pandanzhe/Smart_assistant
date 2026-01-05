#!/usr/bin/env python3
# backend/add_pdf_data.py
"""
批量添加 PDF 文件到向量数据库
"""
import sys
import os
from pathlib import Path

# 添加当前目录到 Python 路径，以便导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 可选导入 PyMuPDF
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    print("❌ PyMuPDF 未安装，无法处理 PDF 文件")
    print("💡 安装命令: pip install PyMuPDF")
    sys.exit(1)

from qdrant_utils import QdrantHandler

def extract_text_from_pdf(pdf_path):
    """按页提取 PDF 文本内容"""
    doc = fitz.open(pdf_path)
    all_text = []
    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if text:
            all_text.append((page_num, text))
    return all_text

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="添加 PDF 文件到向量数据库")
    parser.add_argument(
        '--file',
        help='单个 PDF 文件路径'
    )
    parser.add_argument(
        '--dir',
        help='PDF 文件目录路径（批量处理）'
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("📘 添加 PDF 文件到向量数据库")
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
    
    success_count = 0
    fail_count = 0
    
    if args.file:
        # 处理单个文件
        pdf_file = Path(args.file)
        if not pdf_file.exists():
            print(f"❌ 文件不存在: {pdf_file}")
            print(f"💡 当前工作目录: {Path.cwd()}")
            exit(1)
        
        print(f"📘 正在处理文件: {pdf_file.name}")
        try:
            pages = extract_text_from_pdf(pdf_file)
            for page_num, text in pages:
                qdrant.add_document(
                    doc_text=text,
                    metadata={
                        "filename": pdf_file.name,
                        "page_number": page_num,
                        "file_path": str(pdf_file.absolute()),
                        "file_type": "pdf",
                        "source": "script"
                    }
                )
            print(f"✅ {pdf_file.name} 已导入 {len(pages)} 页")
            success_count = 1
        except Exception as e:
            print(f"❌ 处理失败: {e}")
            fail_count = 1
    
    elif args.dir:
        # 批量处理目录
        pdf_dir = Path(args.dir)
        if not pdf_dir.exists() or not pdf_dir.is_dir():
            print(f"❌ 目录不存在: {pdf_dir}")
            exit(1)
        
        pdf_files = list(pdf_dir.glob("*.pdf"))
        if not pdf_files:
            print(f"⚠️  目录中没有找到 PDF 文件: {pdf_dir}")
            exit(0)
        
        print(f"📂 找到 {len(pdf_files)} 个 PDF 文件\n")
        
        for pdf_file in pdf_files:
            print(f"📘 [{success_count + fail_count + 1}/{len(pdf_files)}] 正在处理: {pdf_file.name}")
            try:
                pages = extract_text_from_pdf(pdf_file)
                for page_num, text in pages:
                    qdrant.add_document(
                        doc_text=text,
                        metadata={
                            "filename": pdf_file.name,
                            "page_number": page_num,
                            "file_path": str(pdf_file.absolute()),
                            "file_type": "pdf",
                            "source": "script"
                        }
                    )
                print(f"✅ {pdf_file.name} 已导入 {len(pages)} 页")
                success_count += 1
            except Exception as e:
                print(f"❌ {pdf_file.name} 处理失败: {e}")
                fail_count += 1
    
    else:
        # 交互式输入
        pdf_file_input = input("请输入 PDF 文件路径（绝对路径或相对路径）: ").strip()
        if not pdf_file_input:
            print("❌ 未输入文件路径")
            exit(1)
        
        pdf_file = Path(pdf_file_input)
        if not pdf_file.is_absolute():
            # 尝试相对路径
            current_dir = Path.cwd()
            potential_path = current_dir / pdf_file
            if potential_path.exists():
                pdf_file = potential_path
            else:
                script_dir = Path(__file__).parent
                potential_path = script_dir / pdf_file
                if potential_path.exists():
                    pdf_file = potential_path
        
        if not pdf_file.exists():
            print(f"❌ 文件不存在: {pdf_file}")
            print(f"💡 当前工作目录: {Path.cwd()}")
            exit(1)
        
        print(f"\n📘 正在处理文件: {pdf_file.name}")
        try:
            pages = extract_text_from_pdf(pdf_file)
            for page_num, text in pages:
                qdrant.add_document(
                    doc_text=text,
                    metadata={
                        "filename": pdf_file.name,
                        "page_number": page_num,
                        "file_path": str(pdf_file.absolute()),
                        "file_type": "pdf",
                        "source": "script"
                    }
                )
            print(f"✅ {pdf_file.name} 已导入 {len(pages)} 页")
            success_count = 1
        except Exception as e:
            print(f"❌ 处理失败: {e}")
            fail_count = 1
    
    # 显示统计
    print("\n" + "=" * 60)
    print(f"📊 处理完成: 成功 {success_count} 个, 失败 {fail_count} 个")
    
    if success_count > 0:
        info = qdrant.get_collection_info()
        print(f"📊 当前集合文档数: {info.get('points_count', 0)}")
    print("=" * 60)


# cd intelligent_retrieval/backend
# python add_pdf_data.py

