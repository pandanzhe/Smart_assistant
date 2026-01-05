import os
import sys
import subprocess
from pathlib import Path
from time import sleep


def load_env(env_path: Path) -> dict:
    env = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def main():
    root = Path(__file__).resolve().parent
    host = os.getenv("HOST", "0.0.0.0")

    # 加载 .env（位于 Smart_Assistant 目录）
    env_file = root / ".env"
    file_env = load_env(env_file)
    print(f"[INFO] 读取 .env: {env_file} ({'found' if file_env else 'empty/not found'})")

    # 为每个子服务设定唯一端口，避免重复冲突
    default_ports = {
        "Smart_Assistant_chat": 8000,
        "Smart_Assistant_common_QA": 8002,
        "Smart_Assistant_blurred_retrieval": 8003,
        "Smart_Assistant_intelligent_retrieval": 8004,
        "Smart_Assistant_model_optimization": 8668,
        "Smart_Assistant_monitor": 9000,
        "Smart_Assistant_vision": 8090,
    }

    services = [
        {
            "name": "Smart_Assistant_chat",
            "workdir": root / "Smart_Assistant_chat" / "backend",
            "module": "backend:app",
            "port": int(file_env.get("CHAT_PORT", default_ports["Smart_Assistant_chat"]))
        },
        {
            "name": "Smart_Assistant_common_QA",
            "workdir": root / "Smart_Assistant_common_QA",
            "module": "backend.main:app",
            "port": int(file_env.get("COMMON_QA_PORT", default_ports["Smart_Assistant_common_QA"]))
        },
        {
            "name": "Smart_Assistant_blurred_retrieval",
            "workdir": root / "Smart_Assistant_blurred_retrieval",
            "module": "backend.main:app",
            "port": int(file_env.get("BLURRED_PORT", default_ports["Smart_Assistant_blurred_retrieval"]))
        },
        {
            "name": "Smart_Assistant_intelligent_retrieval",
            "workdir": root / "Smart_Assistant_intelligent_retrieval",
            "module": "backend.main:app",
            "port": int(file_env.get("IR_PORT", default_ports["Smart_Assistant_intelligent_retrieval"]))
        },
        {
            "name": "Smart_Assistant_model_optimization",
            "workdir": root / "Smart_Assistant_model_optimization" / "backend" / "lora",
            "module": "lora_api:app",
            "port": int(file_env.get("MODEL_OPT_PORT", default_ports["Smart_Assistant_model_optimization"]))
        },
        {
            "name": "Smart_Assistant_monitor",
            "workdir": root / "Smart_Assistant_monitor" / "backend",
            "module": "monitor_api:app",
            "port": int(file_env.get("MONITOR_PORT", default_ports["Smart_Assistant_monitor"]))
        },
        {
            "name": "Smart_Assistant_vision",
            "workdir": root / "Smart_Assistant_vision" / "backend",
            "module": "graph_api:app",
            "port": int(file_env.get("VISION_PORT", default_ports["Smart_Assistant_vision"]))
        },
    ]

    procs = []

    for svc in services:
        workdir = svc["workdir"]
        if not workdir.is_dir():
            print(f"[WARN] 跳过，工作目录不存在: {workdir}")
            continue

        # 每个服务的隔离环境变量（从 .env 注入），避免冲突
        child_env = os.environ.copy()

        # 全局模型路径（如 bge-m3）
        if "BGE_M3_PATH" in file_env:
            child_env["BGE_M3_PATH"] = file_env["BGE_M3_PATH"]
            child_env["EMBEDDING_MODEL_PATH"] = file_env["BGE_M3_PATH"]

        # 针对不同服务的数据库连接设置
        name = svc["name"]
        if name == "Smart_Assistant_chat":
            # 统一连接到 docker 网络中的 qdrant 服务
            child_env["QDRANT_HOST"] = file_env.get("CHAT_QDRANT_HOST", "qdrant")
            child_env["QDRANT_PORT"] = file_env.get("CHAT_QDRANT_PORT", "6333")
            child_env["NEO4J_URI"] = file_env.get("CHAT_NEO4J_URI", file_env.get("NEO4J_URI", "bolt://smart-neo4j:7687"))
        elif name == "Smart_Assistant_common_QA":
            child_env["QDRANT_HOST"] = file_env.get("COMMON_QA_QDRANT_HOST", "qdrant")
            child_env["QDRANT_PORT"] = file_env.get("COMMON_QA_QDRANT_PORT", "6333")
        elif name == "Smart_Assistant_blurred_retrieval":
            # 让模块内自动判断 Docker 环境；显式设置为服务名以避免 127.0.0.1 连接拒绝
            child_env["QDRANT_URL"] = file_env.get("BLURRED_QDRANT_URL", "http://qdrant:6333")
        elif name == "Smart_Assistant_intelligent_retrieval":
            child_env["QDRANT_HOST"] = file_env.get("IR_QDRANT_HOST", "qdrant")
            child_env["QDRANT_PORT"] = file_env.get("IR_QDRANT_PORT", "6333")
        elif name == "Smart_Assistant_vision":
            child_env["NEO4J_URI"] = file_env.get("VISION_NEO4J_URI", file_env.get("NEO4J_URI", "bolt://smart-neo4j:7687"))

        port = svc["port"]
        module = svc["module"]

        print(f"[INFO] 启动 {name} -> {workdir} | {host}:{port} | {module}")
        cmd = [sys.executable, "-m", "uvicorn", module, "--host", host, "--port", str(port)]
        if os.getenv("RELOAD", "false").lower() in {"1", "true", "yes"}:
            cmd.append("--reload")

        procs.append(subprocess.Popen(cmd, cwd=str(workdir), env=child_env))

    if not procs:
        print("[ERROR] 未启动任何服务，请检查目录结构")
        sys.exit(1)

    print(f"[INFO] 共启动 {len(procs)} 个服务。按 Ctrl+C 可停止。")
    try:
        # 简单保活循环
        while True:
            sleep(1)
            # 可选：检测子进程是否退出
            for p in list(procs):
                if p.poll() is not None:
                    print(f"[WARN] 子进程退出，code={p.returncode}")
                    procs.remove(p)
            if not procs:
                print("[INFO] 所有子进程已退出")
                break
    except KeyboardInterrupt:
        print("\n[INFO] 收到中断信号，正在停止所有服务...")
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    main()