#!/bin/sh
set -e
cd /app/Smart_Assistant
if [ -f ./.env ]; then
  set -a
  . ./.env
  set +a
fi
HOST="${HOST:-0.0.0.0}"
CHAT_PORT="${CHAT_PORT:-8000}"
COMMON_QA_PORT="${COMMON_QA_PORT:-8002}"
BLURRED_PORT="${BLURRED_PORT:-8003}"
IR_PORT="${IR_PORT:-8004}"
MODEL_OPT_PORT="${MODEL_OPT_PORT:-8668}"
MONITOR_PORT="${MONITOR_PORT:-9000}"
VISION_PORT="${VISION_PORT:-8090}"
QDRANT_HOST="${QDRANT_HOST:-smart-qdrant}"
QDRANT_PORT="${QDRANT_PORT:-6333}"
NEO4J_URI="${NEO4J_URI:-bolt://smart-neo4j:7687}"
BGE_M3_PATH="${BGE_M3_PATH:-}"
EMBEDDING_MODEL_PATH="${EMBEDDING_MODEL_PATH:-$BGE_M3_PATH}"
BLURRED_QDRANT_URL="${BLURRED_QDRANT_URL:-http://smart-qdrant:6333}"
( cd Smart_Assistant_chat/backend && uvicorn backend:app --host "$HOST" --port "$CHAT_PORT" --root-path /chat ) &
( cd Smart_Assistant_common_QA && uvicorn backend.main:app --host "$HOST" --port "$COMMON_QA_PORT" --root-path /qa ) &
( cd Smart_Assistant_blurred_retrieval && QDRANT_URL="$BLURRED_QDRANT_URL" uvicorn backend.main:app --host "$HOST" --port "$BLURRED_PORT" --root-path /blurred ) &
( cd Smart_Assistant_intelligent_retrieval && uvicorn backend.main:app --host "$HOST" --port "$IR_PORT" --root-path /ir ) &
( cd Smart_Assistant_model_optimization/backend/lora && uvicorn lora_api:app --host "$HOST" --port "$MODEL_OPT_PORT" --root-path /lora ) &
( cd Smart_Assistant_monitor/backend && uvicorn monitor_api:app --host "$HOST" --port "$MONITOR_PORT" --root-path /monitor ) &
( cd Smart_Assistant_vision/backend && uvicorn graph_api:app --host "$HOST" --port "$VISION_PORT" --root-path /vision ) &
wait
