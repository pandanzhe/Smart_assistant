# ============================================================
# lora_api.py —— 模型驱优（LoRA微调）API接口
# ============================================================
import os, json, subprocess, threading, logging
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, Dict, List
from datetime import datetime
import time

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    from qdrant_client import QdrantClient
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False

app = FastAPI(
    title="LoRA Fine-tuning API",
    description="模型驱优（LoRA微调）功能接口",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 允许前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# ============ 训练状态管理 ============ #
training_status = {
    "is_training": False,
    "start_time": None,
    "metrics": None,
    "error": None
}

# ============ 请求数据模型 ============ #
class FinetuneRequest(BaseModel):
    base_model: str = "Qwen3-4B"  # 默认使用 Qwen3-4B（如果未设置 local_model_path）
    local_model_path: Optional[str] = None  # 优先使用本地模型路径（可通过环境变量 QWEN_MODEL_PATH 或 LOCAL_MODEL_PATH 设置）
    train_data_path: str = "./data/finetune/mem_finetune.json"
    output_dir: str = "./backend/lora/adapters"
    epochs: int = 3
    batch_size: int = 1
    accum_steps: int = 8
    learning_rate: float = 1e-4
    r: int = 8
    alpha: int = 32
    dropout: float = 0.05
    max_length: int = 1024

# ============ 响应数据模型 ============ #
class FinetuneResponse(BaseModel):
    status: str
    message: str
    output_dir: Optional[str] = None
    task_id: Optional[str] = None

class TrainingMetricsResponse(BaseModel):
    status: str
    is_training: bool
    metrics: Optional[Dict] = None
    error: Optional[str] = None
    training_time: Optional[float] = None

class MetricsDetail(BaseModel):
    """训练指标详情"""
    losses: List[Dict]
    learning_rates: List[Dict]
    final_loss: Optional[float] = None
    training_time: Optional[float] = None
    total_samples: Optional[int] = None
    total_epochs: Optional[int] = None

class ExportMemoriesRequest(BaseModel):
    """导出记忆数据集请求"""
    user_id: str = "user001"
    qdrant_url: str = "http://127.0.0.1:6333"
    collection: str = "memories"
    limit: int = 500
    output_path: Optional[str] = None  # 如果为None，使用默认路径

class ExportMemoriesResponse(BaseModel):
    """导出记忆数据集响应"""
    status: str
    message: str
    output_path: str
    sample_count: int
    file_size: Optional[int] = None

# ============ 后台任务启动器 ============ #
def run_lora_training(config_path: str):
    """在独立线程中执行LoRA训练"""
    global training_status
    try:
        training_status["is_training"] = True
        training_status["start_time"] = time.time()
        training_status["error"] = None
        
        # 获取脚本所在目录
        script_dir = os.path.dirname(os.path.abspath(__file__))
        train_script = os.path.join(script_dir, "train_lora.py")
        
        # 使用 Popen 实时输出日志，而不是 capture_output
        # 这样可以在终端实时看到训练过程中的 loss 打印
        import sys
        print(f"🚀 启动训练脚本: {train_script}", flush=True)
        print(f"📂 工作目录: {os.path.dirname(script_dir)}", flush=True)
        process = subprocess.Popen(
            ["python", "-u", train_script],  # -u 参数：无缓冲输出
            cwd=os.path.dirname(script_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # 将stderr合并到stdout
            text=True,
            bufsize=1,  # 行缓冲
            universal_newlines=True,
            env=dict(os.environ, PYTHONUNBUFFERED="1")  # 确保Python无缓冲
        )
        print("✅ 训练进程已启动，开始读取输出...", flush=True)
        
        # 实时打印输出
        output_lines = []
        import sys
        try:
            # 使用iter逐行读取，确保实时输出
            for line in iter(process.stdout.readline, ''):
                if not line:
                    if process.poll() is not None:
                        break
                    continue
                line = line.rstrip('\n\r')
                if line:  # 只打印非空行
                    # 直接输出到stderr，避免被其他程序捕获
                    sys.stderr.write(line + '\n')
                    sys.stderr.flush()
                    # 同时也输出到stdout（用于API日志）
                    print(line, flush=True)
                    output_lines.append(line)
        except Exception as read_error:
            logger.error(f"读取训练输出时出错: {read_error}")
            import traceback
            traceback.print_exc()
        
        # 等待进程完成
        returncode = process.wait()
        
        if returncode == 0:
            # 读取训练指标
            metrics_file = os.path.join(
                script_dir,
                "adapters",
                "training_metrics.json"
            )
            if os.path.exists(metrics_file):
                with open(metrics_file, "r", encoding="utf-8") as f:
                    training_status["metrics"] = json.load(f)
            
            training_status["is_training"] = False
            training_time = time.time() - training_status["start_time"]
            training_status["training_time"] = training_time
            print("✅ LoRA训练完成")
        else:
            training_status["is_training"] = False
            error_output = "\n".join(output_lines[-50:])  # 只保存最后50行作为错误信息
            training_status["error"] = error_output
            print(f"❌ LoRA训练失败 (返回码: {returncode})")
            print("最后50行输出:")
            print(error_output)
    except Exception as e:
        training_status["is_training"] = False
        training_status["error"] = str(e)
        print(f"❌ LoRA训练异常: {e}")

# ============ 主API接口 ============ #
@app.post("/train_lora", response_model=FinetuneResponse, summary="启动LoRA微调")
async def train_lora(request: FinetuneRequest):
    """
    启动 LoRA 微调训练
    
    - **base_model**: HuggingFace 模型名称（如果未设置 local_model_path）
    - **local_model_path**: 本地模型路径（优先使用，避免网络下载）
    - **train_data_path**: 训练数据文件路径
    - **epochs**: 训练轮数
    - **batch_size**: 批次大小
    - **learning_rate**: 学习率
    """
    if training_status["is_training"]:
        raise HTTPException(status_code=400, detail="训练任务正在进行中，请等待完成")
    
    # 检查训练数据文件
    train_data_path = request.train_data_path
    if not os.path.exists(train_data_path):
        # 尝试相对路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(script_dir))
        abs_path = os.path.join(project_root, train_data_path.lstrip("./"))
        
        if os.path.exists(abs_path):
            train_data_path = abs_path
        else:
            # 提供详细的错误信息和解决方案
            error_msg = f"训练数据文件不存在: {request.train_data_path}\n\n"
            error_msg += "💡 解决方案：\n"
            error_msg += "1. 先导出记忆数据：\n"
            error_msg += "   cd Smart_Assistant_model_optimization/backend/scripts\n"
            error_msg += "   python export_memories.py\n\n"
            error_msg += "2. 或者手动指定正确的数据文件路径"
            raise HTTPException(status_code=404, detail=error_msg)
    
    # 更新配置中的训练数据路径（使用绝对路径）
    config_dict = request.dict()
    config_dict["train_data_path"] = train_data_path  # 使用解析后的路径
    
    # 如果 local_model_path 为空，尝试使用默认路径
    if not config_dict.get("local_model_path") or config_dict.get("local_model_path", "").strip() == "":
        default_paths = [
            "/home/whuer/data_copilot/Qwen3-4B",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "Qwen3-4B"),
        ]
        for default_path in default_paths:
            if os.path.exists(default_path):
                config_dict["local_model_path"] = default_path
                break
    
    # 保存配置
    cfg_path = os.path.join(os.path.dirname(__file__), "config_lora.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(config_dict, f, ensure_ascii=False, indent=4)
    
    # 确定 output_dir（用于后续读取训练指标）
    output_dir = request.output_dir or config_dict.get("output_dir", "./backend/lora/adapters")
    if not os.path.isabs(output_dir):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_dir = os.path.join(script_dir, output_dir.lstrip("./"))
    
    # 保存 output_dir 到 training_status，方便后续读取训练指标
    training_status["output_dir"] = output_dir
    
    # 启动后台训练任务
    task_id = f"train_{int(time.time())}"
    thread = threading.Thread(target=run_lora_training, args=(cfg_path,))
    thread.daemon = True
    thread.start()
    
    return FinetuneResponse(
        status="started",
        message="✅ LoRA微调任务已启动，请使用 /training_status 接口查看训练进度",
        output_dir=output_dir,
        task_id=task_id
    )

@app.get("/training_status", response_model=TrainingMetricsResponse, summary="获取训练状态")
async def get_training_status():
    """
    获取训练状态和指标
    
    返回当前训练状态、损失值、学习率等指标
    训练过程中会实时读取 training_metrics.json 文件获取最新的loss数据
    """
    training_time = None
    if training_status["start_time"] and not training_status["is_training"]:
        training_time = time.time() - training_status["start_time"]
    elif training_status["start_time"] and training_status["is_training"]:
        training_time = time.time() - training_status["start_time"]
    
    # 如果正在训练，尝试读取实时的训练指标文件
    current_metrics = training_status.get("metrics")
    if training_status["is_training"]:
        # 尝试多个可能的路径
        possible_paths = [
            os.path.join(os.path.dirname(__file__), "adapters", "training_metrics.json"),
            os.path.join(os.path.dirname(__file__), "..", "..", "backend", "lora", "adapters", "training_metrics.json"),
            os.path.join(os.path.dirname(__file__), "training_metrics.json"),
        ]
        
        # 从训练状态中获取output_dir（如果存在）
        if training_status.get("output_dir"):
            possible_paths.insert(0, os.path.join(training_status["output_dir"], "training_metrics.json"))
        
        metrics_file = None
        for path in possible_paths:
            abs_path = os.path.abspath(path)
            if os.path.exists(abs_path):
                metrics_file = abs_path
                break
        
        # 尝试读取实时指标文件
        if metrics_file and os.path.exists(metrics_file):
            try:
                with open(metrics_file, "r", encoding="utf-8") as f:
                    live_metrics = json.load(f)
                
                # 训练过程中保存的格式可能是两种：
                # 1. 训练中：{"losses": [...], "learning_rates": [...], "steps": [...]}
                # 2. 训练完成：{"training_completed": true, "detailed_metrics": {...}, ...}
                
                # 判断格式
                if "detailed_metrics" in live_metrics:
                    # 训练完成后的格式
                    losses = live_metrics.get("detailed_metrics", {}).get("losses", [])
                    learning_rates = live_metrics.get("detailed_metrics", {}).get("learning_rates", [])
                    final_loss = live_metrics.get("final_loss")
                    total_samples = live_metrics.get("total_samples")
                    total_epochs = live_metrics.get("total_epochs")
                    training_time_from_file = live_metrics.get("training_time")
                    samples_per_second = live_metrics.get("samples_per_second")
                else:
                    # 训练过程中的格式
                    losses = live_metrics.get("losses", [])
                    learning_rates = live_metrics.get("learning_rates", [])
                    final_loss = losses[-1].get("loss") if losses else None
                    total_samples = None
                    total_epochs = None
                    training_time_from_file = training_time
                    samples_per_second = None
                
                # 构建detailed_metrics结构
                detailed_metrics = {
                    "losses": losses,
                    "learning_rates": learning_rates
                }
                
                # 更新当前metrics
                current_metrics = {
                    "final_loss": final_loss,
                    "total_samples": total_samples,
                    "total_epochs": total_epochs,
                    "training_time": training_time_from_file or training_time,
                    "samples_per_second": samples_per_second,
                    "detailed_metrics": detailed_metrics
                }
            except Exception as e:
                # 如果读取失败，使用缓存的metrics
                pass
    
    return TrainingMetricsResponse(
        status="training" if training_status["is_training"] else ("completed" if training_status["metrics"] else "idle"),
        is_training=training_status["is_training"],
        metrics=current_metrics,
        error=training_status.get("error"),
        training_time=training_time
    )

@app.get("/training_metrics", response_model=MetricsDetail, summary="获取详细训练指标")
async def get_training_metrics():
    """
    获取详细的训练指标
    
    返回训练过程中的损失曲线、学习率变化等
    """
    metrics_file = os.path.join(
        os.path.dirname(__file__),
        "adapters",
        "training_metrics.json"
    )
    
    if not os.path.exists(metrics_file):
        raise HTTPException(status_code=404, detail="训练指标文件不存在，可能训练尚未完成")
    
    try:
        with open(metrics_file, "r", encoding="utf-8") as f:
            metrics = json.load(f)
        
        detailed_metrics = metrics.get("detailed_metrics", {})
        return MetricsDetail(
            losses=detailed_metrics.get("losses", []),
            learning_rates=detailed_metrics.get("learning_rates", []),
            final_loss=metrics.get("final_loss"),
            training_time=metrics.get("training_time"),
            total_samples=metrics.get("total_samples"),
            total_epochs=metrics.get("total_epochs")
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取训练指标失败: {str(e)}")

@app.post("/export_memories", response_model=ExportMemoriesResponse, summary="从记忆中导出数据集")
async def export_memories(request: ExportMemoriesRequest):
    """
    从 Qdrant 记忆库导出样本，生成 LoRA 微调数据
    
    - **user_id**: 用户ID，默认为 "user001"
    - **qdrant_url**: Qdrant 服务地址，默认为 "http://127.0.0.1:6333"
    - **collection**: 集合名称，默认为 "memories"
    - **limit**: 导出样本数量上限，默认为 500
    - **output_path**: 输出文件路径，如果为None，使用默认路径 `./data/finetune/mem_finetune.json`
    """
    if not QDRANT_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Qdrant客户端未安装，请运行: pip install qdrant-client"
        )
    
    try:
        # 确定输出路径
        if request.output_path is None:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(os.path.dirname(script_dir))
            output_path = os.path.join(project_root, "data", "finetune", "mem_finetune.json")
        else:
            output_path = request.output_path
            if not os.path.isabs(output_path):
                # 相对路径，转换为绝对路径
                script_dir = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(os.path.dirname(script_dir))
                output_path = os.path.join(project_root, output_path.lstrip("./"))
        
        # 确保输出目录存在
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # 检查文件是否已存在（用于日志提示）
        file_exists = os.path.exists(output_path)
        if file_exists:
            logger.info(f"⚠️ 输出文件已存在，将被覆盖: {output_path}")
        
        # 连接 Qdrant
        client = QdrantClient(url=request.qdrant_url)
        
        # 从 Qdrant 获取记忆数据
        logger.info(f"🔍 正在从 Qdrant 获取记忆数据: collection={request.collection}, user_id={request.user_id}, limit={request.limit}")
        points = []
        try:
            points = client.scroll(
                collection_name=request.collection,
                scroll_filter={
                    "must": [{"key": "user_id", "match": {"value": request.user_id}}],
                },
                limit=request.limit,
                with_payload=True,
            )[0]
            logger.info(f"📊 从 Qdrant 获取到 {len(points)} 条原始数据")
        except Exception as e:
            logger.warning(f"⚠️ 从 Qdrant 获取数据失败: {e}")
            # 如果指定的集合不存在，尝试查找其他集合
            try:
                collections = client.get_collections()
                logger.info(f"🔍 查找其他可用集合...")
                for coll in collections.collections:
                    if coll.name != request.collection:
                        logger.info(f"  尝试集合: {coll.name}")
                        try:
                            # 尝试从其他集合读取（不筛选 user_id，因为可能没有这个字段）
                            temp_points = client.scroll(
                                collection_name=coll.name,
                                limit=request.limit,
                                with_payload=True,
                            )[0]
                            if temp_points:
                                points = temp_points
                                logger.info(f"✅ 从集合 '{coll.name}' 获取到 {len(points)} 条数据")
                                break
                        except Exception as e2:
                            logger.debug(f"  集合 '{coll.name}' 读取失败: {e2}")
                            continue
            except Exception as e2:
                logger.error(f"❌ 查找其他集合失败: {e2}")
        
        # 如果从 Qdrant 没有获取到数据，尝试从本地文件读取
        if not points:
            logger.warning(f"⚠️ 未从 Qdrant 获取到数据，尝试从本地文件读取...")
            # 尝试读取 10_samples.json
            script_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(os.path.dirname(script_dir))
            local_data_path = os.path.join(project_root, "data", "finetune", "10_samples.json")
            if os.path.exists(local_data_path):
                try:
                    with open(local_data_path, "r", encoding="utf-8") as f:
                        local_data = json.load(f)
                    logger.info(f"✅ 从本地文件读取到 {len(local_data)} 条数据: {local_data_path}")
                    # 直接使用本地数据
                    dataset = local_data
                    with open(output_path, "w", encoding="utf-8") as f:
                        json.dump(dataset, f, ensure_ascii=False, indent=2)
                    file_size = os.path.getsize(output_path)
                    return ExportMemoriesResponse(
                        status="success",
                        message=f"✅ 从本地文件读取 {len(dataset)} 条数据",
                        output_path=output_path,
                        sample_count=len(dataset),
                        file_size=file_size
                    )
                except Exception as e:
                    logger.error(f"❌ 读取本地文件失败: {e}")
            
            # 如果本地文件也没有，创建示例数据
            logger.warning(f"⚠️ 未找到任何数据，将创建示例数据")
            # 如果没有找到记忆，创建示例数据
            example_data = [
                {
                    "instruction": "请介绍一下配电网优化控制",
                    "output": "配电网优化控制通过调节电压和无功功率，确保电网稳定运行。主要包括：1) 电压控制：维持电压在允许范围内；2) 无功补偿：通过电容器、电抗器等设备调节无功功率；3) 负荷平衡：合理分配负荷，避免过载；4) 故障处理：快速隔离故障，恢复供电。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                },
                {
                    "instruction": "什么是智能电网",
                    "output": "智能电网是集成了先进传感、通信、控制技术的现代化电力系统。它能够：1) 实时监测电网状态；2) 自动优化运行；3) 支持分布式能源接入；4) 提高供电可靠性和效率；5) 实现需求响应和负荷管理。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                },
                {
                    "instruction": "配电网络的主要组成部分有哪些",
                    "output": "配电网络主要由以下部分组成：1) 配电线路：中压和低压线路，负责电能传输；2) 配电变压器：将中压转换为低压；3) 开关设备：断路器、隔离开关等，用于控制和保护；4) 配电室：安装设备的场所；5) 用户接入点：连接终端用户的接口。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                }
            ]
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(example_data, f, ensure_ascii=False, indent=2)
            
            file_size = os.path.getsize(output_path)
            return ExportMemoriesResponse(
                status="success",
                message=f"⚠️ 未找到用户 {request.user_id} 的记忆数据，已创建示例数据",
                output_path=output_path,
                sample_count=len(example_data),
                file_size=file_size
            )
        
        # 转换数据格式
        dataset = []
        skipped_count = 0
        skipped_reasons = {}
        
        for idx, p in enumerate(points):
            payload = p.payload or {}
            
            # 优先检查是否有 question 和 answer 字段（QA格式）
            question = payload.get("question", "")
            answer = payload.get("answer", "")
            
            if question and answer:
                # 如果有 question 和 answer 字段，直接使用
                dataset.append({
                    "instruction": str(question).strip(),
                    "output": str(answer).strip(),
                    "source": payload.get("source", "memory"),
                    "created_at": payload.get("created_at", datetime.now().isoformat())
                })
                logger.debug(f"✅ 成功处理第 {idx+1} 条数据（QA格式）: instruction={question[:30]}...")
                continue
            
            # 尝试多种可能的字段名获取文本
            text = (
                payload.get("memory", "") or 
                payload.get("content", "") or 
                payload.get("text", "") or
                payload.get("data", "") or
                str(payload.get("value", ""))
            )
            
            # 放宽过滤条件：从5个字符降到3个字符
            if not text or len(str(text).strip()) < 3:
                skipped_count += 1
                reason = "文本为空或太短"
                if not text:
                    reason = "未找到文本字段"
                skipped_reasons[reason] = skipped_reasons.get(reason, 0) + 1
                logger.debug(f"⚠️ 跳过第 {idx+1} 条数据: {reason}, payload keys: {list(payload.keys())}")
                continue
            
            text = str(text).strip()
            
            # 解析文本，尝试提取问题和答案
            instruction = ""
            output = ""
            
            # 情况1: 包含 "问题：" 和 "答案：" 的格式
            if "问题：" in text and "答案：" in text:
                parts = text.split("答案：", 1)
                if len(parts) == 2:
                    question_part = parts[0].replace("问题：", "").strip()
                    answer_part = parts[1].strip()
                    instruction = question_part
                    output = answer_part
                else:
                    # 只有问题部分
                    instruction = text.replace("问题：", "").strip()
                    output = ""  # 需要生成答案
            # 情况2: 包含 "文本：" 前缀（多模态输入）
            elif "文本：" in text:
                parts = text.split("文本：", 1)
                if len(parts) == 2:
                    content = parts[1].strip()
                    # 检查是否包含问题和答案
                    if "问题：" in content and "答案：" in content:
                        qa_parts = content.split("答案：", 1)
                        instruction = qa_parts[0].replace("问题：", "").strip()
                        output = qa_parts[1].strip() if len(qa_parts) > 1 else ""
                    else:
                        # 只有文本内容，作为问题
                        instruction = content
                        output = ""  # 需要生成答案
                else:
                    instruction = text.replace("文本：", "").strip()
                    output = ""
            # 情况3: 包含中文冒号分隔符
            elif "：" in text:
                parts = text.split("：", 1)
                if len(parts) == 2:
                    prefix = parts[0].strip()
                    content = parts[1].strip()
                    # 如果前缀是 "文本"、"问题" 等，去掉前缀
                    if prefix in ["文本", "问题", "内容"]:
                        instruction = content
                        output = ""  # 需要生成答案
                    else:
                        instruction = prefix
                        output = content
                else:
                    instruction = text
                    output = ""
            # 情况4: 包含问号（可能是问题）
            elif "？" in text or "?" in text:
                if "？" in text:
                    parts = text.split("？", 1)
                else:
                    parts = text.split("?", 1)
                instruction = parts[0].strip() + ("？" if "？" in text else "?")
                output = parts[1].strip() if len(parts) > 1 else ""
            # 情况5: 纯文本，判断是否为问题
            else:
                # 如果文本以疑问词开头或包含疑问词，可能是问题
                question_keywords = ["什么", "如何", "为什么", "怎么", "哪些", "介绍", "说明", "解释", "是", "有"]
                question_endings = ["？", "?", "是什么", "有哪些", "如何", "怎么"]
                
                # 检查是否是问题
                is_question = (
                    any(text.startswith(kw) for kw in question_keywords) or
                    any(text.endswith(ending) for ending in question_endings) or
                    ("？" in text or "?" in text) or
                    len(text) < 30  # 短文本通常是问题
                )
                
                if is_question:
                    # 这是问题，但没有答案，跳过（因为微调需要完整的问答对）
                    skipped_count += 1
                    reason = "只有问题没有答案"
                    skipped_reasons[reason] = skipped_reasons.get(reason, 0) + 1
                    logger.debug(f"⚠️ 跳过第 {idx+1} 条数据: {reason}, 问题={text[:50]}...")
                    continue
                else:
                    # 长文本，可能是答案，但需要对应的问题
                    # 这种情况下，我们无法确定问题，所以也跳过
                    skipped_count += 1
                    reason = "无法确定问题和答案的对应关系"
                    skipped_reasons[reason] = skipped_reasons.get(reason, 0) + 1
                    logger.debug(f"⚠️ 跳过第 {idx+1} 条数据: {reason}, 文本={text[:50]}...")
                    continue
            
            # 如果没有答案，跳过这条数据（因为微调需要问答对）
            if not output:
                skipped_count += 1
                reason = "缺少答案内容"
                skipped_reasons[reason] = skipped_reasons.get(reason, 0) + 1
                logger.debug(f"⚠️ 跳过第 {idx+1} 条数据: {reason}, instruction={instruction[:30]}...")
                continue
            
            # 确保instruction和output都不为空
            if not instruction:
                instruction = "请回答以下问题"
            
            dataset.append({
                "instruction": instruction,
                "output": output,
                "source": payload.get("source", "memory"),
                "created_at": payload.get("created_at", datetime.now().isoformat())
            })
            logger.debug(f"✅ 成功处理第 {idx+1} 条数据: instruction={instruction[:30]}..., output长度={len(output)}")
        
        logger.info(f"📊 数据转换完成: 原始数据 {len(points)} 条, 成功转换 {len(dataset)} 条, 跳过 {skipped_count} 条")
        if skipped_count > 0:
            logger.warning(f"⚠️ 跳过的数据原因统计: {skipped_reasons}")
        
        if len(dataset) == 0:
            # 如果没有找到有效的记忆样本，创建示例数据
            example_data = [
                {
                    "instruction": "请介绍一下配电网优化控制",
                    "output": "配电网优化控制通过调节电压和无功功率，确保电网稳定运行。主要包括：1) 电压控制：维持电压在允许范围内；2) 无功补偿：通过电容器、电抗器等设备调节无功功率；3) 负荷平衡：合理分配负荷，避免过载；4) 故障处理：快速隔离故障，恢复供电。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                },
                {
                    "instruction": "什么是智能电网",
                    "output": "智能电网是集成了先进传感、通信、控制技术的现代化电力系统。它能够：1) 实时监测电网状态；2) 自动优化运行；3) 支持分布式能源接入；4) 提高供电可靠性和效率；5) 实现需求响应和负荷管理。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                },
                {
                    "instruction": "配电网络的主要组成部分有哪些",
                    "output": "配电网络主要由以下部分组成：1) 配电线路：中压和低压线路，负责电能传输；2) 配电变压器：将中压转换为低压；3) 开关设备：断路器、隔离开关等，用于控制和保护；4) 配电室：安装设备的场所；5) 用户接入点：连接终端用户的接口。",
                    "source": "example",
                    "created_at": datetime.now().isoformat()
                }
            ]
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(example_data, f, ensure_ascii=False, indent=2)
            
            file_size = os.path.getsize(output_path)
            return ExportMemoriesResponse(
                status="success",
                message=f"⚠️ 未找到用户 {request.user_id} 的有效记忆样本（可能记忆文本太短或格式不符合要求），已创建示例数据。建议：1) 使用智能助手生成更多记忆数据；2) 确保记忆文本长度大于5个字符",
                output_path=output_path,
                sample_count=len(example_data),
                file_size=file_size
            )
        
        # 保存数据集（如果文件已存在，会被覆盖）
        file_existed = os.path.exists(output_path)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        
        file_size = os.path.getsize(output_path)
        
        # 根据是否覆盖已有文件，返回不同的消息
        if file_existed:
            message = f"✅ 成功重新生成数据集，已覆盖原有文件，导出 {len(dataset)} 条记忆样本"
        else:
            message = f"✅ 成功导出 {len(dataset)} 条记忆样本"
        
        # 添加详细信息
        if len(points) > len(dataset):
            message += f"（从 {len(points)} 条原始数据中筛选）"
            if skipped_count > 0:
                message += f"，跳过 {skipped_count} 条无效数据"
        
        logger.info(f"数据集已保存: {output_path}, 样本数: {len(dataset)}, 文件大小: {file_size} bytes")
        logger.info(f"数据统计: 原始数据 {len(points)} 条, 成功转换 {len(dataset)} 条, 跳过 {skipped_count} 条")
        
        return ExportMemoriesResponse(
            status="success",
            message=message,
            output_path=output_path,
            sample_count=len(dataset),
            file_size=file_size
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"导出记忆数据失败: {str(e)}"
        )

@app.get("/health", summary="健康检查")
async def health_check():
    """健康检查接口"""
    return {
        "status": "ok",
        "service": "LoRA Fine-tuning API"
    }

# ============ 启动命令 ============ #
# uvicorn backend.lora.lora_api:app --reload --port 8668
