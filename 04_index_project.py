import os
import shutil
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

load_dotenv()

PROJECT_NAME = os.getenv("PROJECT_NAME", "project")
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", "")).expanduser().resolve()
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", "./chroma_project")).resolve()
EMBED_MODEL = os.getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5")

INCLUDE_SUFFIXES = {
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".css",
    ".scss",
    ".md",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".html",
}

INCLUDE_FILENAMES = {
    "package.json",
    "next.config.ts",
    "next.config.js",
    "tailwind.config.ts",
    "tailwind.config.js",
    "postcss.config.mjs",
    "eslint.config.mjs",
    "tsconfig.json",
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
}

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

EXCLUDE_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.development",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
}

MAX_FILE_SIZE_BYTES = 500_000


def should_skip(path: Path) -> bool:
    if any(part in EXCLUDE_DIR_NAMES for part in path.parts):
        return True

    if path.name in EXCLUDE_FILENAMES:
        return True

    try:
        if path.stat().st_size > MAX_FILE_SIZE_BYTES:
            return True
    except OSError:
        return True

    return False


def should_include(path: Path) -> bool:
    if path.name in INCLUDE_FILENAMES:
        return True

    if path.suffix in INCLUDE_SUFFIXES:
        return True

    return False


def main() -> None:
    if not PROJECT_ROOT.exists():
        raise SystemExit(f"PROJECT_ROOT 不存在：{PROJECT_ROOT}")

    if CHROMA_DIR.exists():
        print(f"删除旧向量库：{CHROMA_DIR}")
        shutil.rmtree(CHROMA_DIR)

    documents: list[Document] = []

    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue

        if should_skip(path):
            continue

        if not should_include(path):
            continue

        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:
            print(f"跳过不可读文件：{path} error={exc}")
            continue

        if not text.strip():
            continue

        rel_path = path.relative_to(PROJECT_ROOT)

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "source": str(rel_path),
                    "abs_path": str(path),
                    "project": PROJECT_NAME,
                },
            )
        )

    print(f"项目名称：{PROJECT_NAME}")
    print(f"项目路径：{PROJECT_ROOT}")
    print(f"读取文档数量：{len(documents)}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1200,
        chunk_overlap=200,
        separators=["\n\n", "\n", " ", ""],
    )

    chunks = splitter.split_documents(documents)
    print(f"切块数量：{len(chunks)}")

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        encode_kwargs={"normalize_embeddings": True},
    )

    vector_store = Chroma(
        collection_name=PROJECT_NAME.replace("-", "_"),
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )

    ids = [str(uuid4()) for _ in chunks]
    vector_store.add_documents(chunks, ids=ids)

    print(f"索引完成：{CHROMA_DIR}")


if __name__ == "__main__":
    main()
