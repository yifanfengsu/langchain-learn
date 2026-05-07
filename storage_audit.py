import os
import re
import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek

load_dotenv()

PROJECT_NAME = os.getenv("PROJECT_NAME", "project")
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", "")).expanduser().resolve()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

EXCLUDE_DIR_NAMES = {
    ".git",
    ".next",
    "node_modules",
    "dist",
    "build",
    "coverage",
    ".turbo",
    ".vercel",
    "__pycache__",
}

INCLUDE_SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".json",
}

PATTERNS = {
    "localStorage_get": re.compile(r"\b(?:window\.)?localStorage\.getItem\s*\("),
    "localStorage_set": re.compile(r"\b(?:window\.)?localStorage\.setItem\s*\("),
    "localStorage_remove": re.compile(r"\b(?:window\.)?localStorage\.removeItem\s*\("),
    "localStorage_clear": re.compile(r"\b(?:window\.)?localStorage\.clear\s*\("),
    "sessionStorage": re.compile(r"\b(?:window\.)?sessionStorage\b"),
    "indexedDB": re.compile(r"\bindexedDB\b|\bIDBDatabase\b|\bIDBRequest\b|\bDexie\b|\bidb\b", re.I),
    "network_fetch": re.compile(r"\bfetch\s*\("),
    "network_axios": re.compile(r"\baxios\b"),
    "network_xhr": re.compile(r"\bXMLHttpRequest\b"),
    "storage_key": re.compile(r"\b[A-Z0-9_]*STORAGE_KEY\b\s*="),
}

DATABASE_DEPENDENCY_NAMES = {
    "dexie",
    "idb",
    "firebase",
    "supabase",
    "prisma",
    "@prisma/client",
    "mongoose",
    "mysql2",
    "pg",
    "sqlite3",
    "better-sqlite3",
}

HTTP_CLIENT_DEPENDENCY_NAMES = {
    "axios",
    "ky",
    "swr",
    "@tanstack/react-query",
}


def should_skip(path: Path) -> bool:
    return any(part in EXCLUDE_DIR_NAMES for part in path.parts)


def iter_project_files():
    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if should_skip(path):
            continue
        if path.suffix not in INCLUDE_SUFFIXES:
            continue
        yield path


def scan_source_evidence() -> tuple[list[dict[str, Any]], list[str]]:
    evidence_rows: list[dict[str, Any]] = []
    api_route_files: list[str] = []

    for path in iter_project_files():
        rel = str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")

        if rel.startswith("src/app/api/") or rel.startswith("app/api/"):
            api_route_files.append(rel)

        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue

        for lineno, line in enumerate(lines, start=1):
            stripped = line.strip()

            if not stripped:
                continue

            for evidence_type, pattern in PATTERNS.items():
                if pattern.search(stripped):
                    evidence_rows.append(
                        {
                            "type": evidence_type,
                            "source": rel,
                            "line": lineno,
                            "code": stripped[:240],
                        }
                    )

    return evidence_rows, sorted(set(api_route_files))


def scan_package_dependencies() -> dict[str, Any]:
    package_json = PROJECT_ROOT / "package.json"

    if not package_json.exists():
        return {
            "exists": False,
            "database_deps": [],
            "http_client_deps": [],
        }

    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
    except Exception:
        return {
            "exists": True,
            "database_deps": ["PACKAGE_JSON_PARSE_FAILED"],
            "http_client_deps": ["PACKAGE_JSON_PARSE_FAILED"],
        }

    deps: dict[str, Any] = {}
    deps.update(data.get("dependencies", {}) or {})
    deps.update(data.get("devDependencies", {}) or {})

    database_deps = sorted(name for name in deps if name in DATABASE_DEPENDENCY_NAMES)
    http_client_deps = sorted(name for name in deps if name in HTTP_CLIENT_DEPENDENCY_NAMES)

    return {
        "exists": True,
        "database_deps": database_deps,
        "http_client_deps": http_client_deps,
    }


def format_evidence_table(
    evidence_rows: list[dict[str, Any]],
    api_route_files: list[str],
    dep_info: dict[str, Any],
) -> str:
    lines: list[str] = []

    lines.append(f"project_name={PROJECT_NAME}")
    lines.append(f"project_root={PROJECT_ROOT}")
    lines.append("")

    lines.append("========== 直接源码证据表 ==========")

    if evidence_rows:
        for row in evidence_rows:
            lines.append(
                f"[{row['type']}] {row['source']}:{row['line']} | {row['code']}"
            )
    else:
        lines.append("未扫描到 localStorage / sessionStorage / IndexedDB / fetch / axios / storage key 相关源码证据。")

    lines.append("")
    lines.append("========== API 路由扫描 ==========")

    if api_route_files:
        for rel in api_route_files:
            lines.append(f"[api_route_file] {rel}")
    else:
        lines.append("当前扫描范围内未发现 src/app/api/ 或 app/api/ 路由文件。")

    lines.append("")
    lines.append("========== package.json 依赖扫描 ==========")

    if not dep_info["exists"]:
        lines.append("未找到 package.json。")
    else:
        lines.append(f"database_related_dependencies={dep_info['database_deps']}")
        lines.append(f"http_client_dependencies={dep_info['http_client_deps']}")

    return "\n".join(lines)


def summarize_with_deepseek(evidence_table: str):
    llm = ChatDeepSeek(
        model=DEEPSEEK_MODEL,
        temperature=0,
        max_retries=2,
    )

    system_prompt = (
        "你是一个严谨的软件工程审计助手。"
        "你只能基于用户提供的证据表回答。"
        "必须区分：直接证据、当前扫描未发现、不能完全排除。"
        "不要把没有直接证据的内容说成事实。"
        "对于 IndexedDB、后端 API、数据库、网络请求这类否定性结论，"
        "禁止使用'没有'、'未使用'、'不存在'这类绝对表述。"
        "必须使用'当前扫描范围内未发现直接证据'。"
        "对于 localStorage，如果证据表中存在 getItem/setItem/storage key，"
        "可以判定为'存在 localStorage 直接证据'。"
        "注意：fetch 是浏览器内置 API，不是 package.json 依赖。"
        "如果证据表没有 network_fetch，只能说'当前源码扫描未发现 fetch 调用'。"
    )

    user_prompt = f"""
下面是 Python 对项目源码做出的确定性扫描结果：

{evidence_table}

请严格按以下格式回答：

一、结论
- 必须先说明：以下判断基于当前源码扫描范围。
- localStorage 可以基于直接证据判断。
- IndexedDB、后端 API、数据库、网络请求只能写“当前扫描范围内未发现直接证据”，除非证据表中存在直接命中。

二、localStorage 直接证据
- 逐项列出 source、line、storage key、getItem/setItem 证据。

三、IndexedDB 证据判断
- 禁止写“未使用 IndexedDB”。
- 只能写“当前扫描范围内未发现 IndexedDB 直接证据”，除非证据表中存在 indexedDB/Dexie/idb 命中。

四、后端 API / 网络请求证据判断
- 禁止写“没有后端服务”。
- 如果没有 app/api 路由、没有 fetch/axios/XHR 命中，只能写“当前扫描范围内未发现后端 API 或网络请求直接证据”。

五、仍需人工确认的边界
"""

    return llm.invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )


def build_flags(
    evidence_rows: list[dict[str, Any]],
    api_route_files: list[str],
    dep_info: dict[str, Any],
) -> dict[str, Any]:
    types = {row["type"] for row in evidence_rows}

    return {
        "has_localstorage_get": "localStorage_get" in types,
        "has_localstorage_set": "localStorage_set" in types,
        "has_storage_key": "storage_key" in types,
        "has_sessionstorage": "sessionStorage" in types,
        "has_indexeddb": "indexedDB" in types,
        "has_network_fetch": "network_fetch" in types,
        "has_network_axios": "network_axios" in types,
        "has_network_xhr": "network_xhr" in types,
        "api_route_file_count": len(api_route_files),
        "database_dependency_count": len(dep_info.get("database_deps", [])),
        "http_client_dependency_count": len(dep_info.get("http_client_deps", [])),
    }


def run_storage_audit() -> dict[str, Any]:
    if not PROJECT_ROOT.exists():
        raise FileNotFoundError(f"PROJECT_ROOT 不存在：{PROJECT_ROOT}")

    evidence_rows, api_route_files = scan_source_evidence()
    dep_info = scan_package_dependencies()
    evidence_table = format_evidence_table(evidence_rows, api_route_files, dep_info)
    resp = summarize_with_deepseek(evidence_table)

    return {
        "project_name": PROJECT_NAME,
        "project_root": str(PROJECT_ROOT),
        "flags": build_flags(evidence_rows, api_route_files, dep_info),
        "evidence_rows": evidence_rows,
        "api_route_files": api_route_files,
        "dependency_scan": dep_info,
        "evidence_table": evidence_table,
        "summary": resp.content,
        "usage_metadata": getattr(resp, "usage_metadata", None),
    }
