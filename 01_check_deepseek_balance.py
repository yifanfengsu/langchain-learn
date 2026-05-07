import json
import os
import urllib.request
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("DEEPSEEK_API_KEY")

if not api_key:
    raise SystemExit("缺少 DEEPSEEK_API_KEY，请先在 .env 里配置。")

req = urllib.request.Request(
    "https://api.deepseek.com/user/balance",
    headers={
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
    },
    method="GET",
)

try:
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
except Exception as exc:
    raise SystemExit(f"查询 DeepSeek 余额失败：{exc}")

print(json.dumps(data, ensure_ascii=False, indent=2))
