import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("TJ_RAG_API_BASE_URL", "http://127.0.0.1:8100").rstrip("/")
MAX_TEXT_CHARS = int(os.getenv("TJ_ROUTER_MAX_TEXT_CHARS", "3800"))


def clip_text(text: str, max_chars: int = MAX_TEXT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "\n\n... [已截断]"


def http_get(path: str, timeout: int = 180) -> tuple[int, str]:
    url = BASE_URL + path
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, body
    except urllib.error.URLError as exc:
        return 0, f"请求失败：{exc}"


def http_post(path: str, payload: dict, timeout: int = 240) -> tuple[int, str]:
    url = BASE_URL + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, body
    except urllib.error.URLError as exc:
        return 0, f"请求失败：{exc}"


def help_text() -> str:
    return """【trade-journal RAG 命令帮助】

可用命令：

/tj health
检查 RAG API 是否在线。

/tj ask <问题>
基于 trade-journal 项目源码进行 RAG 问答。
示例：
/tj ask 这个交易日志网站是什么技术栈？

/tj storage-audit
审计 trade-journal 的数据存储方式。

说明：
- ask 会调用 /ask-text
- storage-audit 会调用 /storage-audit/text
- 当前脚本只做本地模拟，后续再接 Telegram / Hermes
"""


def handle_health() -> str:
    status, body = http_get("/health", timeout=30)

    if status != 200:
        return f"【RAG API 状态】\n状态：异常\nHTTP={status}\n{body}"

    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return f"【RAG API 状态】\n状态：异常\n返回不是 JSON：\n{body}"

    return (
        "【RAG API 状态】\n"
        f"ok={data.get('ok')}\n"
        f"service={data.get('service')}\n"
        f"base_url={BASE_URL}"
    )


def handle_ask(question: str) -> str:
    question = question.strip()

    if len(question) < 2:
        return "【参数错误】/tj ask 后面需要跟问题。"

    if len(question) > 2000:
        return "【参数错误】问题过长，请控制在 2000 字以内。"

    status, body = http_post("/ask-text", {"question": question}, timeout=240)

    if status != 200:
        return f"【RAG 问答失败】\nHTTP={status}\n{body}"

    return clip_text(body)


def handle_storage_audit() -> str:
    status, body = http_get("/storage-audit/text", timeout=240)

    if status != 200:
        return f"【存储审计失败】\nHTTP={status}\n{body}"

    return clip_text(body)


def dispatch(raw_message: str) -> str:
    raw_message = raw_message.strip()

    if not raw_message:
        return help_text()

    if raw_message in {"/help", "help", "/tj", "/tj help", "tj help"}:
        return help_text()

    if raw_message.startswith("/tj "):
        payload = raw_message[len("/tj "):].strip()
    elif raw_message.startswith("tj "):
        payload = raw_message[len("tj "):].strip()
    else:
        return (
            "【未知命令】\n"
            "当前只支持 /tj 命令。\n\n"
            + help_text()
        )

    if not payload:
        return help_text()

    parts = payload.split(maxsplit=1)
    command = parts[0].strip().lower()
    rest = parts[1].strip() if len(parts) > 1 else ""

    if command == "health":
        return handle_health()

    if command == "ask":
        return handle_ask(rest)

    if command in {"storage-audit", "storage", "audit"}:
        return handle_storage_audit()

    return (
        f"【未知 /tj 子命令】{command}\n\n"
        + help_text()
    )


def main() -> None:
    raw_message = " ".join(sys.argv[1:]).strip()

    if not raw_message:
        raw_message = sys.stdin.read().strip()

    print(dispatch(raw_message))


if __name__ == "__main__":
    main()
