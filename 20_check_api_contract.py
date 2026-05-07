import json
import sys
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8100"


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    sys.exit(1)


def ok(message: str) -> None:
    print(f"[OK] {message}")


def get_response(path: str, timeout: int = 180) -> tuple[int, bytes, str]:
    url = BASE_URL + path

    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            content_type = resp.headers.get("content-type", "")
            return resp.status, resp.read(), content_type
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        fail(f"GET {path} HTTPError status={exc.code}, detail={detail}")
    except urllib.error.URLError as exc:
        fail(f"GET {path} failed: {exc}")


def post_response(path: str, payload: dict, timeout: int = 180) -> tuple[int, bytes, str]:
    url = BASE_URL + path
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("content-type", "")
            return resp.status, resp.read(), content_type
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        fail(f"POST {path} HTTPError status={exc.code}, detail={detail}")
    except urllib.error.URLError as exc:
        fail(f"POST {path} failed: {exc}")


def get_json(path: str) -> dict:
    status, body, _content_type = get_response(path)

    if status != 200:
        fail(f"GET {path} returned status={status}")

    try:
        return json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"GET {path} returned invalid JSON: {exc}")


def post_json(path: str, payload: dict) -> dict:
    status, body, _content_type = post_response(path, payload)

    if status != 200:
        fail(f"POST {path} returned status={status}")

    try:
        return json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"POST {path} returned invalid JSON: {exc}")


def get_text(path: str) -> str:
    status, body, content_type = get_response(path)

    if status != 200:
        fail(f"GET {path} returned status={status}")

    text = body.decode("utf-8", errors="replace")

    if not text.strip():
        fail(f"GET {path} returned empty text")

    if "application/json" in content_type:
        fail(f"GET {path} returned JSON content-type, expected plain text. content_type={content_type}")

    return text


def post_text(path: str, payload: dict) -> str:
    status, body, content_type = post_response(path, payload)

    if status != 200:
        fail(f"POST {path} returned status={status}")

    text = body.decode("utf-8", errors="replace")

    if not text.strip():
        fail(f"POST {path} returned empty text")

    if "application/json" in content_type:
        fail(f"POST {path} returned JSON content-type, expected plain text. content_type={content_type}")

    return text


def require_keys(data: dict, keys: list[str], name: str) -> None:
    missing = [key for key in keys if key not in data]

    if missing:
        fail(f"{name} missing keys: {missing}")

    ok(f"{name} contains required keys: {keys}")


def require_text_contains(text: str, snippets: list[str], name: str) -> None:
    missing = [snippet for snippet in snippets if snippet not in text]

    if missing:
        fail(f"{name} missing text snippets: {missing}")

    ok(f"{name} contains required text snippets")


def check_health() -> None:
    data = get_json("/health")

    require_keys(data, ["ok", "service"], "/health")

    if data["ok"] is not True:
        fail("/health ok is not true")

    ok("/health contract passed")


def check_ask_brief() -> None:
    data = post_json(
        "/ask-brief",
        {"question": "这个交易日志网站是什么技术栈？请基于项目文件回答。"},
    )

    require_keys(
        data,
        [
            "ok",
            "type",
            "project",
            "question",
            "answer",
            "sources",
            "source_count",
            "usage_metadata",
        ],
        "/ask-brief",
    )

    if data["ok"] is not True:
        fail("/ask-brief ok is not true")

    if data["type"] != "rag_brief":
        fail(f"/ask-brief type unexpected: {data['type']}")

    if not isinstance(data["answer"], str) or len(data["answer"]) < 50:
        fail("/ask-brief answer too short or not string")

    if not isinstance(data["sources"], list):
        fail("/ask-brief sources is not list")

    if not isinstance(data["source_count"], int) or data["source_count"] <= 0:
        fail("/ask-brief source_count invalid")

    ok("/ask-brief contract passed")


def check_storage_audit_brief() -> None:
    data = get_json("/storage-audit/brief")

    require_keys(
        data,
        [
            "ok",
            "type",
            "project_name",
            "project_root",
            "verdicts",
            "flags",
            "evidence_row_count",
            "evidence_sources",
            "api_route_files",
            "dependency_scan",
            "summary",
            "usage_metadata",
        ],
        "/storage-audit/brief",
    )

    if data["ok"] is not True:
        fail("/storage-audit/brief ok is not true")

    if data["type"] != "storage_audit_brief":
        fail(f"/storage-audit/brief type unexpected: {data['type']}")

    verdicts = data["verdicts"]
    flags = data["flags"]

    expected_verdict_keys = [
        "localStorage",
        "IndexedDB",
        "backend_api_or_network",
        "database_dependency",
    ]
    require_keys(verdicts, expected_verdict_keys, "/storage-audit/brief verdicts")

    expected_flag_keys = [
        "has_localstorage_get",
        "has_localstorage_set",
        "has_storage_key",
        "has_indexeddb",
        "has_network_fetch",
        "has_network_axios",
        "has_network_xhr",
        "api_route_file_count",
        "database_dependency_count",
        "http_client_dependency_count",
    ]
    require_keys(flags, expected_flag_keys, "/storage-audit/brief flags")

    if flags["has_localstorage_get"] is not True:
        fail("has_localstorage_get should be true")

    if flags["has_localstorage_set"] is not True:
        fail("has_localstorage_set should be true")

    if flags["has_storage_key"] is not True:
        fail("has_storage_key should be true")

    if data["evidence_row_count"] < 10:
        fail("evidence_row_count should be >= 10")

    if verdicts["localStorage"] != "存在直接证据":
        fail(f"localStorage verdict unexpected: {verdicts['localStorage']}")

    if "当前扫描范围内未发现直接证据" not in verdicts["IndexedDB"]:
        fail(f"IndexedDB verdict too strong or unexpected: {verdicts['IndexedDB']}")

    ok("/storage-audit/brief contract passed")


def check_ask_text() -> None:
    text = post_text(
        "/ask-text",
        {"question": "这个交易日志网站是什么技术栈？请基于项目文件回答。"},
    )

    require_text_contains(
        text,
        [
            "【RAG 问答｜trade-journal】",
            "问题：",
            "回答：",
            "来源：",
            "Token：",
        ],
        "/ask-text",
    )

    if "application/json" in text[:100].lower():
        fail("/ask-text appears to be JSON-like, expected plain text")

    ok("/ask-text contract passed")


def check_storage_audit_text() -> None:
    text = get_text("/storage-audit/text")

    require_text_contains(
        text,
        [
            "【存储审计｜trade-journal】",
            "localStorage：存在直接证据",
            "IndexedDB：当前扫描范围内未发现直接证据",
            "后端 API / 网络请求：当前扫描范围内未发现直接证据",
            "证据来源：",
            "Token：",
        ],
        "/storage-audit/text",
    )

    ok("/storage-audit/text contract passed")


def main() -> None:
    print("=== API Contract Check ===")
    print(f"BASE_URL={BASE_URL}")

    check_health()
    check_ask_brief()
    check_storage_audit_brief()
    check_ask_text()
    check_storage_audit_text()

    print("\nALL CONTRACT CHECKS PASSED")


if __name__ == "__main__":
    main()
