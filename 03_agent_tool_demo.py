import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_deepseek import ChatDeepSeek

load_dotenv()

PROJECT_NAME = os.getenv("PROJECT_NAME", "unknown-project")
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", "")).expanduser()


def check_project_root() -> str:
    """检查项目根目录是否存在，并返回项目根目录下的主要文件和目录。"""
    if not PROJECT_ROOT:
        return "PROJECT_ROOT 未配置。"

    if not PROJECT_ROOT.exists():
        return f"项目路径不存在：{PROJECT_ROOT}"

    if not PROJECT_ROOT.is_dir():
        return f"PROJECT_ROOT 不是目录：{PROJECT_ROOT}"

    items = sorted([p.name for p in PROJECT_ROOT.iterdir()])[:50]

    return (
        f"项目名称：{PROJECT_NAME}\n"
        f"项目路径存在：{PROJECT_ROOT}\n"
        f"根目录前 50 个文件/目录：\n{items}"
    )


def read_package_json() -> str:
    """读取 Next.js / Node 项目的 package.json，返回 scripts 和 dependencies 摘要。"""
    package_path = PROJECT_ROOT / "package.json"

    if not package_path.exists():
        return f"未找到 package.json：{package_path}"

    try:
        data = json.loads(package_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return f"读取 package.json 失败：{exc}"

    result = {
        "name": data.get("name"),
        "version": data.get("version"),
        "scripts": data.get("scripts", {}),
        "dependencies": data.get("dependencies", {}),
        "devDependencies": data.get("devDependencies", {}),
    }

    return json.dumps(result, ensure_ascii=False, indent=2)


def inspect_src_structure() -> str:
    """检查 src 目录结构，返回主要源码文件。"""
    src_dir = PROJECT_ROOT / "src"

    if not src_dir.exists():
        return f"未找到 src 目录：{src_dir}"

    files = []
    for path in src_dir.rglob("*"):
        if path.is_file():
            rel = path.relative_to(PROJECT_ROOT)
            files.append(str(rel))

    files = sorted(files)[:100]

    return (
        f"src 文件数量：{len(files)}（最多展示 100 个）\n"
        + "\n".join(files)
    )


def count_project_files() -> str:
    """统计项目中的主要源码文件数量。"""
    suffixes = {".ts", ".tsx", ".js", ".jsx", ".css", ".md", ".json"}
    excluded_dirs = {"node_modules", ".next", ".git", "dist", "build", "coverage"}

    count_by_suffix = {}

    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue

        if any(part in excluded_dirs for part in path.parts):
            continue

        if path.suffix not in suffixes:
            continue

        count_by_suffix[path.suffix] = count_by_suffix.get(path.suffix, 0) + 1

    return json.dumps(count_by_suffix, ensure_ascii=False, indent=2)


llm = ChatDeepSeek(
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0,
    max_retries=2,
)

agent = create_agent(
    model=llm,
    tools=[
        check_project_root,
        read_package_json,
        inspect_src_structure,
        count_project_files,
    ],
    system_prompt=(
        "你是一个严谨的前端工程项目助手。"
        "当用户询问本地项目结构、技术栈、脚本、源码文件时，必须优先调用工具。"
        "不要编造本地文件信息。"
        "回答要清晰、结构化、可执行。"
    ),
)

result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": (
                    "检查一下我的交易日志网站项目是否存在，"
                    "读取 package.json，"
                    "并总结这个项目大概是什么技术栈。"
                ),
            }
        ]
    }
)

print(result["messages"][-1].content)
