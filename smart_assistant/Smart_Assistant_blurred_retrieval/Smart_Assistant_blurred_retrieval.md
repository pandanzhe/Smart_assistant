# Smart Assistant Blurred Retrieval - 模糊检索系统

## 📋 项目简介

基于 Qdrant 向量数据库和 BGE-M3 嵌入模型的模糊词检索系统，支持模糊词查询、添加和删除功能。

## 📚 文档导航

- [API 完整文档](API_DOCUMENTATION.md) - 详细的 API 接口说明和使用示例
- [项目 README](Smart_Assistant_blurred_retrieval.md) - 项目配置和使用说明

## 🚀 快速开始

### 方式一：使用 Docker Compose（推荐）

```bash
# 1️⃣ 切换到项目根目录
cd ~/data_copilot/Smart_Assistant_blurred_retrieval

# 2️⃣ 构建镜像
sudo docker compose build

# 3️⃣ 启动所有服务
sudo docker compose up -d

# 4️⃣ 查看容器状态
sudo docker ps

# 5️⃣ 初始化数据库（首次运行时）
sudo docker exec -it blurred_backend python -m backend.qdrant_init
```

访问地址：
- 前端界面：http://localhost:8501
- 后端 API：http://localhost:8000
- **API 文档**：
  - Swagger UI: http://localhost:8000/docs
  - ReDoc: http://localhost:8000/redoc
- Qdrant 管理界面：http://localhost:6335

### 方式二：本地运行

```bash
# 1️⃣ 启动 Qdrant（如果未启动）
# 注意：使用端口 6335，避免与交互助手的 Qdrant（6333/6334）冲突

# 如果容器已存在，先检查并处理：
# 检查容器状态
sudo docker ps -a | grep qdrant_blurred_lib

# 方案 A：如果容器已存在但端口不对，删除旧容器后重新创建
sudo docker stop qdrant_blurred_lib  # 停止容器
sudo docker rm qdrant_blurred_lib    # 删除容器
sudo docker run -d --name qdrant_blurred_lib -p 6335:6333 qdrant/qdrant:v1.10.0

# 方案 B：如果容器已存在且正在运行，检查端口是否正确
sudo docker ps | grep qdrant_blurred_lib
# 如果端口正确（6335:6333），直接使用即可
# 如果端口不对，使用方案 A 重新创建

# 方案 C：如果容器已停止，直接启动它
sudo docker start qdrant_blurred_lib

# 2️⃣ 启动后端
cd backend
pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# 3️⃣ 启动前端（新终端）
cd frontend
pip install streamlit pandas requests
streamlit run app.py --server.port 8502
```

## ⚙️ 配置说明

### 环境变量

- `QDRANT_URL`: Qdrant 服务地址（默认：Docker 环境使用 `http://qdrant:6333`，本地使用 `http://localhost:6335`）
- `MODEL_PATH`: BGE-M3 模型路径（默认：`/home/whuer/data_copilot/bge-m3`）
- `API_BASE`: 前端访问后端的地址（默认：`http://localhost:8000`）

### 批量添加示例模糊词

系统提供了脚本用于批量添加示例模糊词到词库：

```bash
# 确保后端服务已启动（http://localhost:8000）

# 方式一：直接运行脚本
cd backend
python add_sample_words.py

# 方式二：指定 API 地址
API_BASE=http://localhost:8000 python add_sample_words.py
```

脚本会添加十组典型的模糊词组，包括：
- 电解槽、铝电解槽（工业术语）
- 强化学习、深度学习、机器学习（AI 术语）
- 自然语言处理、向量数据库、知识图谱（技术术语）
- 人工智能、数据挖掘（通用术语）

每组包含主词和多个近义词组，方便测试模糊检索功能。

### API 测试

系统提供了完整的 API 测试脚本：

```bash
# 确保后端服务已启动（http://localhost:8000）

# 运行测试脚本
cd backend
python test_api.py

# 或指定 API 地址
API_BASE=http://localhost:8000 python test_api.py
```

测试脚本会测试所有 API 接口，包括：
- 健康检查
- 模糊词检索
- 添加模糊词
- 删除模糊词
- 错误处理

### ⚠️ 端口配置说明

为了避免与交互助手（Smart_Assistant_chat）的 Qdrant 冲突：
- **交互助手**：容器名 `qdrant`，端口 `6333` 和 `6334`
- **模糊检索系统**：容器名 `qdrant_blurred_lib`，端口 `6335`（外部）/ `6333`（内部）

### 集合名称

统一使用 `blurred_retrieval` 作为 Qdrant 集合名称。

## 🔧 已修复的问题

1. ✅ 添加了缺失的 `/add_word` 和 `/delete_word` 接口
2. ✅ 修复了前端 KeyError: 'message' 错误，添加了完整的错误处理
3. ✅ 统一了 Qdrant 端口配置（外部端口：6335，避免与交互助手的 6333/6334 冲突）
4. ✅ 统一了集合名称（使用 `blurred_retrieval`）
5. ✅ 修复了 Docker Compose 配置（启动命令、环境变量、模型路径）
6. ✅ 改进了模型路径检测逻辑，支持 Docker 和本地环境
7. ✅ 确保 Qdrant 容器名和端口与交互助手不冲突（容器名：`qdrant_blurred_lib`，端口：6335）



## 📡 API 接口文档

> **完整 API 文档请查看**: [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
> 
> 启动服务后，也可以访问：
> - Swagger UI: http://localhost:8000/docs
> - ReDoc: http://localhost:8000/redoc

### 快速参考

#### 1. 模糊检索接口

**接口地址：** `POST /search`

**功能描述：** 输入查询词后，检索数据库中语义最接近的模糊词与近义词组

**请求示例：**
```json
{
  "query": "电解槽",
  "top_k": 5
}
```

**响应示例：**
```json
{
  "result": [
    {
      "模糊词": "铝电解槽",
      "近义词组": ["铝电解槽体", "铝电解槽设备"],
      "相似度": 0.9654
    },
    {
      "模糊词": "电解槽",
      "近义词组": ["电解装置", "电解反应槽"],
      "相似度": 0.9127
    }
  ]
}
```

### 2. 添加模糊词接口

**接口地址：** `POST /add_word`

**功能描述：** 添加新的模糊词及其近义词组

**请求示例：**
```json
{
  "word": "电解槽",
  "synonyms": ["电解装置", "电解反应槽"]
}
```

**响应示例：**
```json
{
  "message": "成功添加模糊词: 电解槽",
  "point_id": "uuid-string"
}
```

### 3. 删除模糊词接口

**接口地址：** `POST /delete_word`

**功能描述：** 删除指定的模糊词

**请求示例：**
```json
{
  "word": "电解槽"
}
```

**响应示例：**
```json
{
  "message": "成功删除模糊词: 电解槽"
}
```

### 4. 健康检查接口

**接口地址：** `GET /health`

**功能描述：** 检查服务状态和集合信息

**响应示例：**
```json
{
  "status": "ok",
  "collection": "blurred_retrieval"
}
```

## 📊 数据库信息

- **集合名称：** `blurred_retrieval`
- **向量维度：** 1024
- **距离度量：** COSINE
- **Qdrant 端口：** 6335（外部）/ 6333（内部）
- **容器名称：** `qdrant_blurred_lib`（与交互助手的 `qdrant` 不同）

## 🔧 故障排查

### 问题 1：容器名称冲突

**错误信息：**
```
Error response from daemon: Conflict. The container name "/qdrant_blurred_lib" is already in use
```

**原因：** 容器名 `qdrant_blurred_lib` 已被占用（可能是之前创建的旧容器）

**解决方案：**

```bash
# 1️⃣ 检查容器状态
sudo docker ps -a | grep qdrant_blurred_lib

# 2️⃣ 如果容器正在运行，检查端口是否正确
sudo docker ps | grep qdrant_blurred_lib
# 查看端口映射，应该是 6335:6333

# 3️⃣ 根据情况选择处理方式：

# 方案 A：容器已停止或端口不对，删除后重新创建
sudo docker stop qdrant_blurred_lib    # 停止容器（如果在运行）
sudo docker rm qdrant_blurred_lib      # 删除容器
sudo docker run -d --name qdrant_blurred_lib -p 6335:6333 qdrant/qdrant:v1.10.0

# 方案 B：容器已停止但端口正确，直接启动
sudo docker start qdrant_blurred_lib

# 方案 C：容器正在运行且端口正确，无需操作
# 直接使用即可
```

### 问题 2：端口已被占用

**错误信息：**
```
Error response from daemon: Bind for 0.0.0.0:6335 failed: port is already allocated
```

**解决方案：**

```bash
# 查找占用 6335 端口的进程
sudo lsof -i :6335
# 或
sudo netstat -tlnp | grep 6335

# 如果确实是旧的 qdrant_blurred_lib 容器，删除它
sudo docker stop qdrant_blurred_lib
sudo docker rm qdrant_blurred_lib
```

### 问题 3：Docker Compose 启动失败

**解决方案：**

```bash
# 停止并删除所有相关容器
sudo docker compose down

# 删除旧容器（如果存在）
sudo docker stop qdrant_blurred_lib blurred_backend blurred_frontend 2>/dev/null
sudo docker rm qdrant_blurred_lib blurred_backend blurred_frontend 2>/dev/null

# 重新构建并启动
sudo docker compose up -d --build
```


