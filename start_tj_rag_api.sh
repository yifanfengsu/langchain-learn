#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${TJ_RAG_APP_DIR:-$HOME/ai-labs/langchain-chain-monitor-lab}"
HOST="${TJ_RAG_HOST:-0.0.0.0}"
PORT="${TJ_RAG_PORT:-8100}"

cd "$APP_DIR"

if [[ ! -f ".venv/bin/activate" ]]; then
  echo "[FAIL] missing virtualenv: $APP_DIR/.venv"
  exit 1
fi

source .venv/bin/activate

python - <<'PY'
from pathlib import Path
from dotenv import dotenv_values

cfg = dotenv_values(".env")

required_keys = [
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_MODEL",
    "PROJECT_NAME",
    "PROJECT_ROOT",
    "CHROMA_DIR",
    "LOCAL_EMBEDDING_MODEL",
]

missing = [key for key in required_keys if not cfg.get(key)]
if missing:
    raise SystemExit(f"[FAIL] .env missing required keys: {missing}")

if cfg.get("DEEPSEEK_MODEL") != "deepseek-chat":
    raise SystemExit(
        f"[FAIL] DEEPSEEK_MODEL must be deepseek-chat for tool/RAG stability, got: {cfg.get('DEEPSEEK_MODEL')}"
    )

project_root = Path(cfg["PROJECT_ROOT"]).expanduser()
if not project_root.exists():
    raise SystemExit(f"[FAIL] PROJECT_ROOT does not exist: {project_root}")

chroma_dir = Path(cfg.get("CHROMA_DIR", "./chroma_project")).expanduser()
if not chroma_dir.exists():
    raise SystemExit(f"[FAIL] CHROMA_DIR does not exist: {chroma_dir}. Run python 04_index_project.py first.")

required_files = [
    "api.py",
    "project_rag_guarded.py",
    "storage_audit.py",
    "23_call_api_text.py",
    "20_check_api_contract.py",
    "24_smoke_check.py",
]

missing_files = [name for name in required_files if not Path(name).exists()]
if missing_files:
    raise SystemExit(f"[FAIL] missing required files: {missing_files}")

masked_key = cfg["DEEPSEEK_API_KEY"][:6] + "..." + cfg["DEEPSEEK_API_KEY"][-4:]

print("[OK] preflight passed")
print(f"[OK] PROJECT_NAME={cfg.get('PROJECT_NAME')}")
print(f"[OK] PROJECT_ROOT={project_root}")
print(f"[OK] CHROMA_DIR={chroma_dir}")
print(f"[OK] DEEPSEEK_MODEL={cfg.get('DEEPSEEK_MODEL')}")
print(f"[OK] DEEPSEEK_API_KEY={masked_key}")
PY

python -m py_compile api.py project_rag_guarded.py storage_audit.py 23_call_api_text.py 20_check_api_contract.py 24_smoke_check.py

echo "[OK] Python compile check passed"
echo "[OK] starting API on ${HOST}:${PORT}"

exec uvicorn api:app --host "$HOST" --port "$PORT"
