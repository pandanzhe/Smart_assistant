# ============================================================
# train_lora.py —— 从记忆库微调本地 Qwen 模型 (LoRA)
# ============================================================

import os, json, torch
from transformers import AutoTokenizer, AutoModelForCausalLM, Trainer, TrainingArguments, TrainerCallback
from peft import LoraConfig, get_peft_model
from datasets import load_dataset
import logging

# 配置日志
# 确保日志输出到stdout，并且立即刷新
import sys
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout,  # 明确指定输出到stdout
    force=True  # 强制重新配置（如果之前已经配置过）
)
logger = logging.getLogger(__name__)
# 确保logger的handler也立即刷新
for handler in logger.handlers:
    handler.flush()

# ============ CPU线程数优化 ============ #
# 限制CPU线程数，避免占用所有CPU核心
# 可以通过环境变量 OMP_NUM_THREADS 或 MKL_NUM_THREADS 设置
# 默认使用CPU核心数的一半，但不超过16
import multiprocessing
cpu_count = multiprocessing.cpu_count()
# 如果环境变量已设置，使用环境变量的值；否则使用默认值
max_cpu_threads = int(os.getenv("OMP_NUM_THREADS", min(cpu_count // 2, 16)))
max_cpu_threads = max(1, max_cpu_threads)  # 至少使用1个线程

# 设置PyTorch线程数
torch.set_num_threads(max_cpu_threads)
torch.set_num_interop_threads(max_cpu_threads)

# 设置环境变量（如果未设置）
if "OMP_NUM_THREADS" not in os.environ:
    os.environ["OMP_NUM_THREADS"] = str(max_cpu_threads)
if "MKL_NUM_THREADS" not in os.environ:
    os.environ["MKL_NUM_THREADS"] = str(max_cpu_threads)
if "NUMEXPR_NUM_THREADS" not in os.environ:
    os.environ["NUMEXPR_NUM_THREADS"] = str(max_cpu_threads)

logger.info(f"💻 CPU线程数配置: 总核心数={cpu_count}, 使用线程数={max_cpu_threads}")
logger.info(f"💡 提示: 可通过环境变量 OMP_NUM_THREADS 调整线程数（当前: {max_cpu_threads}）")

# ============ 加载配置文件 ============ #
config_path = os.path.join(os.path.dirname(__file__), "config_lora.json")
with open(config_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)

# ============ 加载基础模型 ============ #
model_name = cfg.get("base_model", "Qwen3-4B")  # 默认使用 Qwen3-4B
# 优先使用环境变量，然后是配置文件，最后是默认路径
local_model_path = os.getenv("QWEN_MODEL_PATH") or cfg.get("local_model_path") or os.getenv("LOCAL_MODEL_PATH", "")

# 如果 local_model_path 为空字符串，尝试使用默认路径
if not local_model_path or local_model_path.strip() == "":
    default_paths = [
        "/home/whuer/data_copilot/Qwen3-4B",
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "Qwen3-4B"),
        os.path.join(os.path.expanduser("~"), "data_copilot", "Qwen3-4B")
    ]
    for default_path in default_paths:
        if os.path.exists(default_path):
            local_model_path = default_path
            logger.info(f"✅ 自动检测到本地模型路径: {local_model_path}")
            break

# 优先使用本地模型路径
if local_model_path and local_model_path.strip() and os.path.exists(local_model_path):
    logger.info(f"✅ 使用本地模型: {local_model_path}")
    model_path = local_model_path
    use_local = True
elif os.path.exists(model_name):
    # 如果 model_name 是本地路径
    logger.info(f"✅ 使用本地模型路径: {model_name}")
    model_path = model_name
    use_local = True
else:
    # 尝试从 huggingface 下载（需要网络）
    logger.warning(f"⚠️  本地模型不存在，尝试从 HuggingFace 下载: {model_name}")
    logger.warning(f"💡 提示：如果网络不可用，请设置 local_model_path 指向本地模型目录")
    logger.warning(f"💡 建议路径: /home/whuer/data_copilot/Qwen3-4B")
    model_path = model_name
    use_local = False

try:
    logger.info(f"📦 正在加载模型: {model_path}")
    
    # 尝试加载 tokenizer（处理可能的 tokenizer 文件问题）
    tokenizer = None
    tokenizer_errors = []
    
    # 方法1: 尝试使用 fast tokenizer
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            model_path, 
            trust_remote_code=True, 
            local_files_only=use_local,
            use_fast=True
        )
        logger.info("✅ Tokenizer 加载成功 (fast)")
    except Exception as e1:
        tokenizer_errors.append(f"Fast tokenizer 失败: {str(e1)}")
        logger.warning(f"⚠️ Fast tokenizer 加载失败，尝试普通 tokenizer...")
        
        # 方法2: 尝试不使用 fast tokenizer
        try:
            tokenizer = AutoTokenizer.from_pretrained(
                model_path, 
                trust_remote_code=True, 
                local_files_only=use_local,
                use_fast=False
            )
            logger.info("✅ Tokenizer 加载成功 (slow)")
        except Exception as e2:
            tokenizer_errors.append(f"Slow tokenizer 失败: {str(e2)}")
            logger.warning(f"⚠️ 普通 tokenizer 也失败，尝试从 vocab.json 构建...")
            
            # 方法3: 尝试从 vocab.json 和 merges.txt 手动构建
            try:
                import os
                vocab_path = os.path.join(model_path, "vocab.json")
                merges_path = os.path.join(model_path, "merges.txt")
                tokenizer_config_path = os.path.join(model_path, "tokenizer_config.json")
                
                if os.path.exists(vocab_path) and os.path.exists(merges_path):
                    # 使用 PreTrainedTokenizerFast 从文件构建
                    from transformers import PreTrainedTokenizerFast
                    tokenizer = PreTrainedTokenizerFast(
                        tokenizer_file=None,  # 不使用 tokenizer.json
                        vocab_file=vocab_path,
                        merges_file=merges_path,
                        tokenizer_config_file=tokenizer_config_path if os.path.exists(tokenizer_config_path) else None
                    )
                    logger.info("✅ Tokenizer 从 vocab.json 和 merges.txt 构建成功")
                else:
                    raise Exception("vocab.json 或 merges.txt 不存在")
            except Exception as e3:
                tokenizer_errors.append(f"手动构建失败: {str(e3)}")
                logger.error("❌ 所有 tokenizer 加载方法都失败了")
                raise Exception(f"Tokenizer 加载失败:\n" + "\n".join(tokenizer_errors))
    
    # 加载模型配置
    from transformers import AutoConfig
    try:
        config = AutoConfig.from_pretrained(
            model_path,
            trust_remote_code=True,
            local_files_only=use_local
        )
        logger.info(f"✅ 模型配置加载成功: {config.model_type}")
    except Exception as config_error:
        logger.warning(f"⚠️ 使用 AutoConfig 加载失败: {config_error}")
        logger.info("💡 尝试直接加载模型...")
        config = None
    
    # ============ 检测设备（GPU/CPU） ============ #
    if torch.cuda.is_available():
        gpu_count = torch.cuda.device_count()
        gpu_name = torch.cuda.get_device_name(0)
        logger.info("=" * 60)
        logger.info(f"🎮 检测到 GPU 设备: {gpu_name}")
        logger.info(f"🎮 GPU 数量: {gpu_count}")
        logger.info(f"🎮 CUDA 版本: {torch.version.cuda}")
        logger.info(f"🎮 将使用 GPU 进行训练")
        logger.info("=" * 60)
        use_gpu = True
    else:
        logger.info("=" * 60)
        logger.warning("⚠️  未检测到 GPU，将使用 CPU 进行训练")
        logger.warning("💡 提示：CPU 训练速度较慢，建议使用 GPU")
        logger.info(f"💻 CPU训练优化: 已限制线程数为 {max_cpu_threads}/{cpu_count}，避免占用所有CPU核心")
        logger.info("💡 如需调整线程数，可设置环境变量: export OMP_NUM_THREADS=8")
        logger.info("=" * 60)
        use_gpu = False
    
    # 加载模型
    try:
        # 根据GPU可用性选择数据类型
        # GPU 使用 float16 节省显存，CPU 使用 float32
        model_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        if torch.cuda.is_available():
            logger.info("💡 使用 float16 加载模型（GPU）")
        else:
            logger.info("💡 使用 float32 加载模型（CPU）")
        
        # 先尝试使用 AutoModelForCausalLM
        model = AutoModelForCausalLM.from_pretrained(
            model_path, 
            dtype=model_dtype,  # 根据设备选择数据类型
            device_map="auto",
            trust_remote_code=True,  # 关键：必须设置为 True 以支持自定义架构
            local_files_only=use_local
        )
        logger.info("✅ 模型加载成功")
        
        # 检查模型实际使用的设备
        if hasattr(model, 'device'):
            actual_device = model.device
            logger.info(f"📱 模型实际加载到设备: {actual_device}")
        elif hasattr(model, 'hf_device_map'):
            # 如果使用 device_map="auto"，检查设备映射
            device_map = model.hf_device_map
            logger.info(f"📱 模型设备映射: {device_map}")
            # 检查是否有GPU设备
            has_gpu_in_map = any('cuda' in str(dev).lower() for dev in device_map.values())
            if has_gpu_in_map:
                logger.info("✅ 模型已加载到 GPU")
            else:
                logger.info("⚠️  模型已加载到 CPU")
    except ValueError as ve:
        if "does not recognize this architecture" in str(ve) or "qwen3" in str(ve).lower():
            logger.warning(f"⚠️ AutoModelForCausalLM 不识别架构，尝试使用 Qwen2 架构...")
            # 尝试将 qwen3 映射为 qwen2（如果架构相似）
            try:
                # 检查是否有自定义模型文件
                import os
                import json
                config_file = os.path.join(model_path, "config.json")
                if os.path.exists(config_file):
                    with open(config_file, "r", encoding="utf-8") as f:
                        config_dict = json.load(f)
                    
                    # 临时修改 model_type 为 qwen2
                    original_model_type = config_dict.get("model_type", "qwen3")
                    if original_model_type == "qwen3":
                        logger.info("💡 尝试将 qwen3 映射为 qwen2...")
                        config_dict["model_type"] = "qwen2"
                        # 保存临时配置
                        temp_config_file = os.path.join(model_path, "config.json.temp")
                        with open(temp_config_file, "w", encoding="utf-8") as f:
                            json.dump(config_dict, f, indent=2)
                        
                        try:
                            model = AutoModelForCausalLM.from_pretrained(
                                model_path, 
                                dtype=model_dtype,  # 使用根据设备选择的数据类型
                                device_map="auto",
                                trust_remote_code=True,
                                local_files_only=use_local,
                                config=AutoConfig.from_dict(config_dict)
                            )
                            logger.info("✅ 模型加载成功（使用 qwen2 映射）")
                        finally:
                            # 恢复原始配置
                            if os.path.exists(temp_config_file):
                                os.remove(temp_config_file)
                    else:
                        raise ve
                else:
                    raise ve
            except Exception as e2:
                logger.error(f"❌ 模型架构映射也失败: {e2}")
                logger.error(f"💡 解决方案：")
                logger.error(f"   1. 更新 transformers 库: pip install --upgrade transformers")
                logger.error(f"   2. 或使用支持 Qwen3 的 transformers 版本（>=4.37.0）")
                logger.error(f"   3. 或使用 Qwen2 模型代替")
                raise
        else:
            raise
except Exception as e:
    logger.error(f"❌ 模型加载失败: {e}")
    logger.error(f"💡 可能的原因：")
    logger.error(f"   1. tokenizer.json 文件损坏或不兼容")
    logger.error(f"   2. tokenizers 库版本不兼容")
    logger.error(f"   3. 模型文件不完整")
    logger.error(f"💡 解决方案：")
    logger.error(f"   1. 尝试更新 tokenizers: pip install --upgrade tokenizers")
    logger.error(f"   2. 或删除 tokenizer.json 让系统重新生成（如果有网络）")
    logger.error(f"   3. 或使用其他模型路径")
    raise

# ============ 应用LoRA配置 ============ #
lora_config = LoraConfig(
    r=cfg.get("r", 8),
    lora_alpha=cfg.get("alpha", 32),
    lora_dropout=cfg.get("dropout", 0.05),
    bias="none",
    target_modules=["q_proj", "v_proj"],
    task_type="CAUSAL_LM",
)
model = get_peft_model(model, lora_config)

# 如果后续会启用gradient_checkpointing，提前准备（在训练参数中会启用）
# 这里先不启用，等TrainingArguments设置后再启用

# ============ 构建数据集 ============ #
# 优先使用环境变量，然后是配置文件，最后是默认路径
data_path = os.getenv("TRAIN_DATA_PATH") or cfg.get("train_data_path", "./data/finetune/mem_finetune.json")

# 清理路径（移除末尾的斜杠，防止被误认为是目录）
data_path = data_path.rstrip("/").rstrip("\\")

# 如果是相对路径，转换为绝对路径（相对于项目根目录）
if data_path and not os.path.isabs(data_path):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(os.path.dirname(script_dir))  # Smart_Assistant_model_optimization
    # 清理路径，移除开头的 "./" 或 "/"
    clean_path = data_path.lstrip("./").lstrip("/")
    data_path = os.path.join(project_root, clean_path)

# 确保路径是字符串格式，并转换为绝对路径
data_path = os.path.abspath(str(data_path))

# 检查路径是否存在
if not os.path.exists(data_path):
    raise FileNotFoundError(
        f"训练数据文件不存在: {data_path}\n"
        f"请检查：\n"
        f"1. 配置文件中的 train_data_path 设置\n"
        f"2. 或使用环境变量 TRAIN_DATA_PATH\n"
        f"3. 或确保文件路径正确"
    )

# 检查是否是文件而不是目录
if os.path.isdir(data_path):
    # 如果是目录，尝试在目录中查找默认文件名
    default_filenames = [
        "mem_finetune.json",
        "data/finetune/mem_finetune.json",
        "finetune/mem_finetune.json"
    ]
    
    found_file = None
    for filename in default_filenames:
        potential_file = os.path.join(data_path, filename)
        if os.path.exists(potential_file) and os.path.isfile(potential_file):
            found_file = potential_file
            logger.warning(f"⚠️ 配置的路径是目录，自动使用目录中的 {filename}")
            break
    
    if found_file:
        data_path = found_file
    else:
        # 尝试在项目根目录下查找
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(script_dir))
        default_path = os.path.join(project_root, "data", "finetune", "mem_finetune.json")
        
        if os.path.exists(default_path) and os.path.isfile(default_path):
            logger.warning(f"⚠️ 配置的路径是目录，自动使用默认路径: {default_path}")
            data_path = default_path
        else:
            raise FileNotFoundError(
                f"训练数据路径是一个目录而不是文件: {data_path}\n"
                f"请检查配置文件中的 train_data_path 设置，应该指向一个 JSON 文件\n"
                f"例如: ./data/finetune/mem_finetune.json\n"
                f"当前配置值: {cfg.get('train_data_path', 'N/A')}"
            )

# 检查文件扩展名
if not data_path.endswith('.json'):
    logger.warning(f"⚠️ 训练数据文件不是 JSON 格式: {data_path}")

logger.info(f"📂 加载训练数据: {data_path}")

# 加载数据集 - 使用多种方式尝试，避免版本兼容性问题
# 某些版本的 datasets 库对路径格式有不同要求
try:
    # 方法1：直接使用绝对路径字符串（最常见的方式）
    raw_dataset = load_dataset("json", data_files=data_path)["train"]
    logger.info("✅ 使用字符串路径加载数据集成功")
except (TypeError, ValueError, AttributeError) as e:
    logger.warning(f"⚠️ 字符串格式加载失败: {e}")
    try:
        # 方法2：使用列表格式
        raw_dataset = load_dataset("json", data_files=[data_path])["train"]
        logger.info("✅ 使用列表格式加载数据集成功")
    except Exception as e2:
        logger.warning(f"⚠️ 列表格式也失败: {e2}")
        try:
            # 方法3：使用 pathlib.Path 对象
            from pathlib import Path
            path_obj = Path(data_path)
            raw_dataset = load_dataset("json", data_files=str(path_obj))["train"]
            logger.info("✅ 使用 Path 对象加载数据集成功")
        except Exception as e3:
            # 方法4：手动读取 JSON 文件并创建数据集
            logger.warning(f"⚠️ Path 对象也失败，尝试手动加载: {e3}")
            import json
            
            # 再次确认是文件而不是目录
            if os.path.isdir(data_path):
                raise FileNotFoundError(
                    f"训练数据路径是目录而不是文件: {data_path}\n"
                    f"请检查配置文件中的 train_data_path 设置，应该指向一个 JSON 文件"
                )
            
            # 检查文件是否存在且可读
            if not os.path.isfile(data_path):
                raise FileNotFoundError(f"训练数据文件不存在或无法访问: {data_path}")
            
            try:
                with open(data_path, 'r', encoding='utf-8') as f:
                    data_list = json.load(f)
                
                # 验证数据格式
                if not isinstance(data_list, list):
                    raise ValueError(f"JSON 文件应该包含一个列表，但得到: {type(data_list)}")
                
                if len(data_list) == 0:
                    raise ValueError("训练数据列表为空，请确保 JSON 文件中包含至少一条数据")
                
                # 创建简单的数据集结构
                from datasets import Dataset
                raw_dataset = Dataset.from_list(data_list)
                logger.info(f"✅ 使用手动加载方式成功，加载了 {len(data_list)} 条数据")
            except json.JSONDecodeError as json_err:
                raise ValueError(f"JSON 文件格式错误: {json_err}\n文件路径: {data_path}")
            except Exception as file_err:
                raise FileNotFoundError(f"读取训练数据文件失败: {file_err}\n文件路径: {data_path}")

# 处理数据集：将 instruction 和 output 格式化为模型输入
def preprocess_function(examples):
    # 格式化文本：将 instruction 和 output 组合成训练格式
    # 当 batched=True 时，examples 是字典，键是列名，值是列表
    instructions = examples.get("instruction", [])
    outputs = examples.get("output", [])
    
    texts = []
    for instruction, output in zip(instructions, outputs):
        text = f"### 指令:\n{instruction}\n\n### 回答:\n{output}"
        texts.append(text)
    
    # Tokenize
    model_inputs = tokenizer(
        texts,
        truncation=True,
        padding="max_length",  # 使用 max_length 填充到相同长度
        max_length=cfg.get("max_length", 1024),
        return_tensors=None  # 返回列表而不是 tensor
    )
    
    # 创建 labels（用于语言模型训练，labels 就是 input_ids 的副本）
    model_inputs["labels"] = [ids.copy() for ids in model_inputs["input_ids"]]
    
    return model_inputs

# 应用预处理
dataset = raw_dataset.map(
    preprocess_function,
    batched=True,
    remove_columns=raw_dataset.column_names,  # 移除原始列，只保留处理后的字段
    desc="处理训练数据"
)

# ============ 数据量检查和警告 ============ #
dataset_size = len(dataset)
logger.info(f"📊 数据集大小: {dataset_size} 条样本")

# 数据量检查和建议
if dataset_size < 10:
    logger.warning("=" * 60)
    logger.warning("⚠️  警告：训练数据量较少！")
    logger.warning(f"   当前数据量: {dataset_size} 条")
    logger.warning("   建议：")
    logger.warning("   1. 至少准备 10-50 条高质量样本以获得基本效果")
    logger.warning("   2. 理想情况下准备 100+ 条样本以获得更好效果")
    logger.warning("   3. 如果数据量少，建议：")
    logger.warning("      - 增加训练轮次 (epochs) 让模型充分学习")
    logger.warning("      - 降低学习率 (learning_rate) 避免过拟合")
    logger.warning("      - 使用较小的 batch_size 和 gradient_accumulation_steps")
    logger.warning("=" * 60)
    
    # 如果数据量非常少（<5条），给出更具体的建议
    if dataset_size < 5:
        logger.warning("💡 数据量极少，建议：")
        logger.warning("   - 考虑使用数据增强技术（如文本改写、同义词替换）")
        logger.warning("   - 或者先收集更多数据再开始训练")
        logger.warning("   - 当前配置下训练可能很快过拟合")
    
    # 询问是否继续（在非交互模式下自动继续）
    logger.info("📌 将继续使用当前数据进行训练，但效果可能有限")
elif dataset_size < 50:
    logger.info("💡 数据量适中，建议增加更多样本以获得更好效果")
else:
    logger.info("✅ 数据量充足，可以开始训练")

def collate_fn(batch):
    """数据整理函数：将批次数据转换为 tensor"""
    # 提取 input_ids, attention_mask, labels
    input_ids = []
    attention_mask = []
    labels = []
    
    for item in batch:
        input_ids.append(item["input_ids"])
        # 如果 attention_mask 存在则使用，否则创建全1的mask
        if "attention_mask" in item:
            attention_mask.append(item["attention_mask"])
        else:
            attention_mask.append([1] * len(item["input_ids"]))
        labels.append(item["labels"])
    
    # 找到最大长度
    max_length = max(len(ids) for ids in input_ids)
    
    # 确保 pad_token_id 存在
    pad_token_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    
    # 填充到相同长度
    padded_input_ids = []
    padded_attention_mask = []
    padded_labels = []
    
    for ids, mask, label in zip(input_ids, attention_mask, labels):
        pad_length = max_length - len(ids)
        padded_input_ids.append(ids + [pad_token_id] * pad_length)
        padded_attention_mask.append(mask + [0] * pad_length)
        padded_labels.append(label + [-100] * pad_length)  # -100 表示忽略的 token
    
    return {
        "input_ids": torch.tensor(padded_input_ids, dtype=torch.long),
        "attention_mask": torch.tensor(padded_attention_mask, dtype=torch.long),
        "labels": torch.tensor(padded_labels, dtype=torch.long)
    }

# ============ 训练指标记录 ============ #
class TrainingMetricsCallback(TrainerCallback):
    """训练指标回调，记录 loss 等指标"""
    def __init__(self, metrics_file=None):
        super().__init__()
        if metrics_file:
            self.metrics_file = metrics_file
        else:
            # 使用与 train_lora.py 中相同的 output_dir 逻辑
            output_dir = os.getenv("OUTPUT_DIR") or cfg.get("output_dir", "./backend/lora/adapters")
            # 如果是相对路径，转换为绝对路径（相对于脚本所在目录）
            if output_dir and not os.path.isabs(output_dir):
                script_dir = os.path.dirname(os.path.abspath(__file__))
                output_dir = os.path.join(script_dir, output_dir.lstrip("./"))
            self.metrics_file = os.path.join(output_dir, "training_metrics.json")
        self.metrics = {
            "epochs": [],
            "losses": [],
            "learning_rates": [],
            "steps": []
        }
        self.last_saved_step = -1  # 记录上次保存的step，避免重复保存
    
    def _save_metrics(self):
        """保存指标到文件"""
        import sys
        try:
            os.makedirs(os.path.dirname(self.metrics_file), exist_ok=True)
            # 保存时包含完整的指标结构，方便前端读取
            metrics_to_save = {
                "losses": self.metrics.get("losses", []),
                "learning_rates": self.metrics.get("learning_rates", []),
                "steps": self.metrics.get("steps", []),
                "epochs": self.metrics.get("epochs", [])
            }
            with open(self.metrics_file, "w", encoding="utf-8") as f:
                json.dump(metrics_to_save, f, indent=2, ensure_ascii=False)
                f.flush()  # 强制刷新到磁盘
                os.fsync(f.fileno())  # 确保写入磁盘
            print(f"💾 训练指标已保存: {self.metrics_file} (losses: {len(metrics_to_save['losses'])})", file=sys.stderr, flush=True)
        except Exception as e:
            error_msg = f"❌ 保存训练指标失败: {e}"
            logger.error(error_msg)
            print(error_msg, file=sys.stderr, flush=True)
    
    def on_log(self, args, state, control, logs=None, **kwargs):
        """记录训练日志 - 每个logging_steps调用一次"""
        import sys
        step = state.global_step
        epoch = state.epoch
        
        # 调试信息：每次on_log被调用都打印
        debug_msg = f"🔔 on_log 被调用: Step {step}, Epoch {epoch:.4f}, logs keys: {list(logs.keys()) if logs else 'None'}"
        print(debug_msg, file=sys.stderr, flush=True)
        
        if logs:
            # 记录loss
            if "loss" in logs:
                loss_value = float(logs["loss"])
                self.metrics["losses"].append({
                    "step": step,
                    "epoch": epoch,
                    "loss": loss_value
                })
                # 立即打印loss，并强制刷新
                loss_msg = f"📊 Step {step}, Epoch {epoch:.4f}, Loss: {loss_value:.6f}"
                logger.info(loss_msg)
                # 同时输出到stderr和stdout，确保能看到
                print(loss_msg, file=sys.stderr, flush=True)
                print(loss_msg, file=sys.stdout, flush=True)
                sys.stdout.flush()
                sys.stderr.flush()
                
                # 立即保存指标文件
                if step != self.last_saved_step:
                    self._save_metrics()
                    self.last_saved_step = step
                    print(f"💾 已保存训练指标到: {self.metrics_file}", file=sys.stderr, flush=True)
            else:
                # 即使没有loss，也打印其他信息
                other_logs = {k: v for k, v in logs.items() if k != "loss"}
                if other_logs:
                    print(f"📝 Step {step}, 其他日志: {other_logs}", file=sys.stderr, flush=True)
            
            # 记录学习率
            if "learning_rate" in logs:
                self.metrics["learning_rates"].append({
                    "step": step,
                    "epoch": epoch,
                    "learning_rate": float(logs["learning_rate"])
                })
            
            # 记录step
            if step not in self.metrics["steps"]:
                self.metrics["steps"].append(step)
            
            # 每次有新的loss时都保存（确保前端能实时看到）
            if "loss" in logs and step != self.last_saved_step:
                self._save_metrics()
                self.last_saved_step = step
    
    def on_step_end(self, args, state, control, **kwargs):
        """每个训练step结束时调用 - 确保即使没有日志也记录进度"""
        import sys
        step = state.global_step
        epoch = state.epoch
        
        # 调试信息：每个step结束都打印
        print(f"✅ Step {step} 结束, Epoch {epoch:.4f}", file=sys.stderr, flush=True)
        
        # 如果这个step还没有loss记录，至少记录step信息
        if step not in self.metrics["steps"]:
            self.metrics["steps"].append(step)
            # 每个step都保存，确保前端能实时看到
            self._save_metrics()

# ============ 训练参数 ============ #
# 输出目录：优先使用环境变量，然后是配置文件，最后是默认路径
output_dir = os.getenv("OUTPUT_DIR") or cfg.get("output_dir", "./backend/lora/adapters")

# 如果是相对路径，转换为绝对路径（相对于脚本所在目录）
if output_dir and not os.path.isabs(output_dir):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, output_dir.lstrip("./"))

os.makedirs(output_dir, exist_ok=True)

# 检查 tensorboard 是否可用
try:
    import tensorboard
    HAS_TENSORBOARD = True
except ImportError:
    HAS_TENSORBOARD = False
    logger.warning("⚠️ tensorboard 未安装，将不使用 tensorboard 日志记录")
    logger.info("💡 提示：安装 tensorboard 可查看训练可视化: pip install tensorboard")

# 根据数据量自动调整训练参数
dataset_size = len(dataset)
base_epochs = cfg.get("epochs", 3)
base_lr = cfg.get("learning_rate", 1e-4)
base_batch_size = cfg.get("batch_size", 1)
base_accum_steps = cfg.get("accum_steps", 8)

# 如果数据量很少，自动调整参数以避免过拟合
if dataset_size < 10:
    # 数据量少时：增加epochs，降低学习率
    adjusted_epochs = max(base_epochs, 10)  # 至少10个epoch（数据少需要更多轮次）
    adjusted_lr = base_lr * 0.5  # 降低学习率避免过拟合
    
    # 检查GPU显存，如果显存充足（>=12G），可以保持较大的batch_size
    if torch.cuda.is_available():
        gpu_memory_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        if gpu_memory_gb >= 12:
            # 显存充足时，保持配置的batch_size，甚至可以稍微增加
            adjusted_batch_size = min(base_batch_size, 4)  # 最多4，避免过大
            adjusted_accum_steps = max(base_accum_steps // 2, 2)  # 适当减少累积步数
            logger.info(f"💾 检测到显存充足 ({gpu_memory_gb:.1f}G)，使用较大batch_size")
        else:
            # 显存较小时，使用较小batch
            adjusted_batch_size = 1
            adjusted_accum_steps = min(base_accum_steps, 4)
            logger.info(f"💾 显存较小 ({gpu_memory_gb:.1f}G)，使用较小batch_size")
    else:
        # CPU训练，使用最小batch
        adjusted_batch_size = 1
        adjusted_accum_steps = min(base_accum_steps, 4)
    
    logger.info("🔧 检测到数据量较少，自动调整训练参数：")
    logger.info(f"   Epochs: {base_epochs} → {adjusted_epochs}")
    logger.info(f"   Learning Rate: {base_lr} → {adjusted_lr:.6f}")
    logger.info(f"   Batch Size: {base_batch_size} → {adjusted_batch_size}")
    logger.info(f"   Gradient Accumulation: {base_accum_steps} → {adjusted_accum_steps}")
else:
    adjusted_epochs = base_epochs
    adjusted_lr = base_lr
    adjusted_batch_size = base_batch_size
    adjusted_accum_steps = base_accum_steps

# 根据GPU可用性决定是否使用fp16
# fp16 只能在 GPU 上使用，CPU 不支持
use_fp16 = torch.cuda.is_available()
if not use_fp16:
    logger.info("💡 CPU 训练：禁用 fp16（CPU 不支持 fp16）")

# 显存优化：根据max_length和batch_size自动调整
max_length = cfg.get("max_length", 1024)
# 如果max_length很大（>1024）或batch_size较大，启用gradient_checkpointing
use_gradient_checkpointing = False
if torch.cuda.is_available():
    gpu_memory_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    # 如果max_length > 1024 或 batch_size >= 2，启用gradient checkpointing节省显存
    if max_length > 1024 or adjusted_batch_size >= 2:
        use_gradient_checkpointing = True
        logger.info("💾 启用 gradient_checkpointing 以节省显存")
        logger.info(f"   Max Length: {max_length}, Batch Size: {adjusted_batch_size}")
    else:
        logger.info("💾 显存充足，不使用 gradient_checkpointing")

args = TrainingArguments(
    per_device_train_batch_size=adjusted_batch_size,
    gradient_accumulation_steps=adjusted_accum_steps,
    num_train_epochs=adjusted_epochs,
    learning_rate=adjusted_lr,
    fp16=use_fp16,  # 只在 GPU 上启用 fp16
    gradient_checkpointing=use_gradient_checkpointing,  # 显存优化：用时间换显存
    logging_steps=1,  # 每个step都输出日志，确保loss能实时显示
    logging_first_step=True,  # 第一个step也输出日志
    logging_nan_inf_filter=False,  # 不过滤NaN和Inf，方便调试
    output_dir=output_dir,
    save_strategy="epoch",
    report_to="tensorboard" if HAS_TENSORBOARD else None,  # 如果 tensorboard 可用则使用
    load_best_model_at_end=False,
    logging_dir=os.path.join(output_dir, "logs"),
    save_total_limit=2,  # 只保留最近2个检查点
    remove_unused_columns=False,  # 不自动移除未使用的列（因为我们已经在 map 中处理了）
    dataloader_pin_memory=False,  # 如果使用 CPU，禁用 pin_memory
    dataloader_num_workers=0 if not torch.cuda.is_available() else 2,  # CPU训练时使用0个worker，GPU训练时使用2个
)

# ============ 初始化指标记录 ============ #
# 使用与 output_dir 一致的路径
metrics_file_path = os.path.join(output_dir, "training_metrics.json")
metrics_callback = TrainingMetricsCallback(metrics_file=metrics_file_path)
logger.info(f"📊 训练指标将保存至: {metrics_file_path}")

# ============ 启动训练 ============ #
logger.info("=" * 60)
logger.info("🚀 开始 LoRA 微调训练")
logger.info("=" * 60)
logger.info(f"📊 训练数据: {len(dataset)} 条样本")
logger.info(f"📊 训练参数: epochs={adjusted_epochs}, batch_size={adjusted_batch_size}, lr={adjusted_lr:.2e}")
logger.info(f"📊 梯度累积步数: {adjusted_accum_steps}")
logger.info(f"📊 Max Length: {max_length}")
logger.info(f"📊 Gradient Checkpointing: {use_gradient_checkpointing}")
logger.info("=" * 60)

# 如果启用了gradient_checkpointing，在模型上启用
if use_gradient_checkpointing:
    if hasattr(model, 'gradient_checkpointing_enable'):
        model.gradient_checkpointing_enable()
        logger.info("✅ 模型已启用 gradient_checkpointing")
    elif hasattr(model, 'base_model') and hasattr(model.base_model, 'gradient_checkpointing_enable'):
        model.base_model.gradient_checkpointing_enable()
        logger.info("✅ 基础模型已启用 gradient_checkpointing")
    else:
        logger.warning("⚠️  模型不支持 gradient_checkpointing，可能仍会占用较多显存")

# 显存使用情况检查和OOM风险评估
if torch.cuda.is_available():
    torch.cuda.empty_cache()  # 清理缓存
    gpu_memory_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    allocated = torch.cuda.memory_allocated(0) / (1024**3)
    reserved = torch.cuda.memory_reserved(0) / (1024**3)
    
    logger.info("=" * 60)
    logger.info("💾 GPU 显存状态:")
    logger.info(f"   总显存: {gpu_memory_gb:.2f} GB")
    logger.info(f"   已分配: {allocated:.2f} GB")
    logger.info(f"   已保留: {reserved:.2f} GB")
    logger.info(f"   可用显存: {gpu_memory_gb - reserved:.2f} GB")
    logger.info("=" * 60)
    
    # OOM风险评估
    estimated_memory = reserved + (adjusted_batch_size * max_length * 0.001)  # 粗略估算
    if estimated_memory > gpu_memory_gb * 0.9:
        logger.warning("=" * 60)
        logger.warning("⚠️  OOM 风险警告！")
        logger.warning(f"   估算显存需求: {estimated_memory:.2f} GB")
        logger.warning(f"   可用显存: {gpu_memory_gb:.2f} GB")
        logger.warning("   建议措施:")
        logger.warning("   1. 降低 batch_size（当前: {})".format(adjusted_batch_size))
        logger.warning("   2. 降低 max_length（当前: {})".format(max_length))
        logger.warning("   3. 确保已启用 gradient_checkpointing")
        logger.warning("=" * 60)
    else:
        logger.info(f"✅ 显存充足，预计不会OOM（估算需求: {estimated_memory:.2f} GB）")

trainer = Trainer(
    model=model,
    args=args,
    data_collator=collate_fn,
    train_dataset=dataset,
    callbacks=[metrics_callback],
)

# 训练
logger.info("🚀 开始执行 trainer.train()...")
logger.info("💡 提示：CPU训练速度较慢，第一个step可能需要较长时间")
import sys
sys.stdout.flush()  # 确保输出立即刷新
train_history = trainer.train()

# ============ 保存训练指标 ============ #
final_metrics = {
    "training_completed": True,
    "total_epochs": cfg.get("epochs", 3),
    "total_samples": len(dataset),
    "final_loss": float(train_history.metrics.get("train_loss", 0.0)) if hasattr(train_history, 'metrics') else None,
    "training_time": train_history.metrics.get("train_runtime", 0.0) if hasattr(train_history, 'metrics') else None,
    "samples_per_second": train_history.metrics.get("train_samples_per_second", 0.0) if hasattr(train_history, 'metrics') else None,
    "detailed_metrics": metrics_callback.metrics
}

metrics_file = os.path.join(output_dir, "training_metrics.json")
with open(metrics_file, "w", encoding="utf-8") as f:
    json.dump(final_metrics, f, indent=2, ensure_ascii=False)

logger.info("=" * 60)
logger.info("✅ 训练完成")
logger.info(f"📊 最终 Loss: {final_metrics.get('final_loss', 'N/A')}")
logger.info(f"⏱️  训练时间: {final_metrics.get('training_time', 'N/A'):.2f} 秒" if final_metrics.get('training_time') else "⏱️  训练时间: N/A")
logger.info(f"📈 训练指标已保存至: {metrics_file}")
logger.info("=" * 60)

# ============ 保存适配器 ============ #
save_dir = os.path.join(output_dir, "latest")
os.makedirs(save_dir, exist_ok=True)
model.save_pretrained(save_dir)
tokenizer.save_pretrained(save_dir)  # 同时保存 tokenizer
logger.info(f"✅ LoRA adapter 已保存至: {save_dir}")
