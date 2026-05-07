import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:8100"


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def ok(message: str) -> None:
    print(f"[OK] {message}")


def check_api_alive() -> None:
    try:
        with urllib.request.urlopen(BASE_URL + "/health", timeout=10) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
    except urllib.error.URLError as exc:
        fail(f"API is not reachable: {exc}")
    except Exception as exc:
        fail(f"API health check failed: {type(exc).__name__}: {exc}")

    if data.get("ok") is not True:
        fail(f"/health returned unexpected payload: {data}")

    ok("API /health is alive")


def run_command(command: list[str], timeout: int = 420) -> str:
    print(f"\n$ {' '.join(command)}")

    proc = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )

    output = proc.stdout or ""

    if proc.returncode != 0:
        print(output)
        fail(f"command failed with returncode={proc.returncode}: {' '.join(command)}")

    return output


def require_text(text: str, snippets: list[str], name: str) -> None:
    missing = [snippet for snippet in snippets if snippet not in text]

    if missing:
        print(f"\n===== {name} output preview =====")
        print(text[:3000])
        fail(f"{name} missing snippets: {missing}")

    ok(f"{name} output contains required snippets")


def check_api_contract() -> None:
    output = run_command(["python", "20_check_api_contract.py"], timeout=600)

    require_text(
        output,
        [
            "/health contract passed",
            "/ask-brief contract passed",
            "/storage-audit/brief contract passed",
            "/ask-text contract passed",
            "/storage-audit/text contract passed",
            "ALL CONTRACT CHECKS PASSED",
        ],
        "20_check_api_contract.py",
    )


def check_cli_health() -> None:
    output = run_command(["python", "23_call_api_text.py", "health"], timeout=60)

    require_text(
        output,
        [
            '"ok":true',
            '"service":"trade-journal-rag-api"',
        ],
        "CLI health",
    )


def check_cli_ask() -> None:
    output = run_command(
        [
            "python",
            "23_call_api_text.py",
            "ask",
            "这个交易日志网站是什么技术栈？请基于项目文件回答。",
        ],
        timeout=600,
    )

    Path("smoke_cli_ask_output.txt").write_text(output, encoding="utf-8")

    require_text(
        output,
        [
            "【RAG 问答｜trade-journal】",
            "问题：",
            "回答：",
            "来源：",
            "Token：",
        ],
        "CLI ask",
    )


def check_cli_storage_audit() -> None:
    output = run_command(
        ["python", "23_call_api_text.py", "storage-audit"],
        timeout=600,
    )

    Path("smoke_cli_storage_audit_output.txt").write_text(output, encoding="utf-8")

    require_text(
        output,
        [
            "【存储审计｜trade-journal】",
            "localStorage：存在直接证据",
            "IndexedDB：当前扫描范围内未发现直接证据",
            "后端 API / 网络请求：当前扫描范围内未发现直接证据",
            "证据来源：",
            "Token：",
        ],
        "CLI storage-audit",
    )


def check_router_help() -> None:
    output = run_command(
        ["python", "26_telegram_command_router.py", "/tj", "help"],
        timeout=60,
    )

    require_text(
        output,
        [
            "【trade-journal RAG 命令帮助】",
            "/tj health",
            "/tj ask <问题>",
            "/tj storage-audit",
        ],
        "Router help",
    )


def check_router_health() -> None:
    output = run_command(
        ["python", "26_telegram_command_router.py", "/tj", "health"],
        timeout=60,
    )

    require_text(
        output,
        [
            "【RAG API 状态】",
            "ok=True",
            "service=trade-journal-rag-api",
            "base_url=http://127.0.0.1:8100",
        ],
        "Router health",
    )


def check_router_ask() -> None:
    output = run_command(
        [
            "python",
            "26_telegram_command_router.py",
            "/tj",
            "ask",
            "这个交易日志网站是什么技术栈？请基于项目文件回答。",
        ],
        timeout=600,
    )

    Path("smoke_router_ask_output.txt").write_text(output, encoding="utf-8")

    require_text(
        output,
        [
            "【RAG 问答｜trade-journal】",
            "问题：",
            "回答：",
            "来源：",
            "Token：",
        ],
        "Router ask",
    )


def check_router_storage_audit() -> None:
    output = run_command(
        ["python", "26_telegram_command_router.py", "/tj", "storage-audit"],
        timeout=600,
    )

    Path("smoke_router_storage_audit_output.txt").write_text(output, encoding="utf-8")

    require_text(
        output,
        [
            "【存储审计｜trade-journal】",
            "localStorage：存在直接证据",
            "IndexedDB：当前扫描范围内未发现直接证据",
            "后端 API / 网络请求：当前扫描范围内未发现直接证据",
            "Token：",
        ],
        "Router storage-audit",
    )


def main() -> None:
    print("=== Trade Journal RAG Smoke Check ===")
    print(f"BASE_URL={BASE_URL}")
    print("注意：本脚本会调用 DeepSeek API，运行时会产生少量 token 消耗。")

    check_api_alive()
    check_api_contract()

    check_cli_health()
    check_cli_ask()
    check_cli_storage_audit()

    check_router_help()
    check_router_health()
    check_router_ask()
    check_router_storage_audit()

    print("\nALL SMOKE CHECKS PASSED")


if __name__ == "__main__":
    main()
