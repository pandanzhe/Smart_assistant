# 智能检索系统使用说明

## 📋 概述

智能检索系统是一个基于 Qdrant 向量数据库的文档检索服务，提供文档检索、文档上传等功能。

**重要**：本系统使用独立的 Qdrant 实例（端口 6336），避免与其他系统冲突。

## 🚀 快速开始

### 1️⃣ 启动 Qdrant（端口 6336）

```bash
# 使用 Docker 启动 Qdrant（端口 6336，避免与其他系统冲突）
sudo docker run -d --name qdrant_intelligent_retrieval \
  -p 6336:6333 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant:v1.10.0
```

**注意**：使用端口 `6336`，避免与其他系统冲突：
- `Smart_Assistant_chat`: 6333
- `Smart_Assistant_blurred_retrieval`: 6335
- `Smart_Assistant_intelligent_retrieval`: 6336


################################################前提  启动云端的Qwen3—omni API服务#####################

# 4.  （前提需要登陆云端服务器  启动Qwen3-API 服务）
ssh: 账号ssh root@u3ssh.casdao.com -p 58449
密码TUhaxh4RrhbliRszHoJ9
进入Qwen3_omni文件  然后激活vllm虚拟环境 进入vllm文件夹 打开Qwen3_omni_API_readme.md文件  前面两行命令启动



### 2️⃣ 初始化数据

```bash
cd Smart_Assistant_intelligent_retrieval/backend

# 方式1：添加示例文档（推荐）
python add_data.py

# 方式2：使用通用脚本添加文档
python add_documents.py --file document.txt
python add_documents.py --dir /path/to/documents/
python add_documents.py --interactive

# 方式3：批量添加 PDF 文件
python add_pdf_data.py
```




### 3️⃣ 启动后端服务

```bash
cd Smart_Assistant_intelligent_retrieval/backend
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

后端服务启动后：
- API 地址: `http://127.0.0.1:8000`
- API 文档: `http://127.0.0.1:8000/docs` (Swagger UI)
- ReDoc 文档: `http://127.0.0.1:8000/redoc`

### 4️⃣ 启动前端界面

在新终端窗口中：

```bash
cd Smart_Assistant_intelligent_retrieval/frontend
streamlit run app.py --server.port 8503
```

前端界面会在浏览器中自动打开，默认地址：`http://localhost:8503`

## 📚 工具脚本说明

### `add_data.py` - 快速添加示例文档

```bash
python add_data.py
```

添加预定义的示例文档到向量数据库。

### `add_documents.py` - 通用文档添加脚本

```bash
# 添加单个文件
python add_documents.py --file document.txt

# 添加多个文件
python add_documents.py --file file1.txt file2.txt

# 添加目录下所有文本文件
python add_documents.py --dir /path/to/documents/

# 交互式添加文本
python add_documents.py --interactive
```

### `add_pdf_data.py` - 批量添加 PDF 文件

```bash
python add_pdf_data.py
```

从指定目录批量读取 PDF 文件并提取文本内容。

## 🔧 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `QDRANT_HOST` | `localhost` | Qdrant 主机地址 |
| `QDRANT_PORT` | `6336` | Qdrant 端口 |
| `API_BASE` | `http://127.0.0.1:8000` | API 地址（前端使用） |

## 📖 详细文档

- **API 文档**: 查看 `API_DOCUMENTATION.md`
- **API 交互式文档**: 访问 `http://127.0.0.1:8000/docs`

## ⚠️ 注意事项

1. **端口冲突**: 确保 Qdrant 使用端口 6336，避免与其他系统冲突
2. **数据持久化**: Qdrant 数据存储在 `qdrant_storage` 目录
3. **嵌入模型**: 首次运行时会自动下载 `all-MiniLM-L6-v2` 模型
4. **文件大小**: PDF 文件建议不超过 100MB

## 🐛 故障排查

### 无法连接到 Qdrant

1. 检查 Qdrant 服务是否运行：`docker ps | grep qdrant`
2. 检查端口是否正确：`netstat -tlnp | grep 6336`

### 搜索无结果

确保已使用 `add_data.py` 或 `add_documents.py` 添加文档到数据库。

