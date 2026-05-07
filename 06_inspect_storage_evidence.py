import os
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma

load_dotenv()

PROJECT_NAME = os.getenv("PROJECT_NAME", "project")
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", "")).expanduser().resolve()
CHROMA_DIR = Path(os.getenv("CHROMA_DIR", "./chroma_project")).resolve()
COLLECTION_NAME = PROJECT_NAME.replace("-", "_")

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
    ".css",
    ".md",
    ".json",
}

KEYWORD_PATTERNS = {
    "localStorage": re.compile(r"\blocalStorage\b"),
    "sessionStorage": re.compile(r"\bsessionStorage\b"),
    "IndexedDB": re.compile(r"\bindexedDB\b|\bIDBDatabase\b|\bIDBRequest\b|\bDexie\b", re.I),
    "fetch_api": re.compile(r"\bfetch\s*\("),
    "axios": re.compile(r"\baxios\b"),
    "api_route": re.compile(r"app/api/|src/app/api/|route\.ts|route\.js"),
    "data_management": re.compile(r"DataManagementSettings|StorageOverview|backup|restore|export|import", re.I),
    "storage_words": re.compile(r"\bstorage\b|\bstore\b|\bpersist\b|\bdatabase\b|\bdb\b", re.I),
}

SUGGESTED_FILES = [
    "src/components/settings/DataManagementSettings.tsx",
    "src/components/settings/StorageOverview.tsx",
    "src/lib/trade-store.ts",
    "src/lib/trades-store.ts",
    "src/lib/review-store.ts",
    "src/lib/storage.ts",
    "src/lib/db.ts",
    "src/lib/database.ts",
    "src/lib/trade-calculations.ts",
    "src/lib/trade-types.ts",
    "src/app/api/route.ts",
]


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


def load_indexed_sources() -> set[str]:
    if not CHROMA_DIR.exists():
        raise SystemExit(f"Chroma 目录不存在：{CHROMA_DIR}")

    vector_store = Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(CHROMA_DIR),
    )

    raw = vector_store.get(include=["metadatas"], limit=100000)
    metadatas = raw.get("metadatas") or []

    sources = set()
    for item in metadatas:
        if not item:
            continue
        source = item.get("source")
        if source:
            sources.add(source)

    print("========== 索引统计 ==========")
    print(f"project_name={PROJECT_NAME}")
    print(f"project_root={PROJECT_ROOT}")
    print(f"chroma_dir={CHROMA_DIR}")
    print(f"collection_name={COLLECTION_NAME}")
    print(f"indexed_chunks={len(raw.get('ids') or [])}")
    print(f"unique_indexed_sources={len(sources)}")
    print()

    return sources


def inspect_suggested_files(indexed_sources: set[str]) -> None:
    print("========== 关键候选文件存在性检查 ==========")

    for rel in SUGGESTED_FILES:
        path = PROJECT_ROOT / rel
        exists = path.exists()
        indexed = rel in indexed_sources

        print(
            f"{rel} | exists={str(exists).lower()} | indexed={str(indexed).lower()}"
        )

    print()


def inspect_keyword_hits(indexed_sources: set[str]) -> None:
    print("========== 关键词证据扫描 ==========")

    hit_files = []

    for path in iter_project_files():
        rel = str(path.relative_to(PROJECT_ROOT))

        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        line_hits = []

        for lineno, line in enumerate(text.splitlines(), start=1):
            matched = []

            for name, pattern in KEYWORD_PATTERNS.items():
                if pattern.search(line) or pattern.search(rel):
                    matched.append(name)

            if matched:
                compact_line = line.strip()
                if len(compact_line) > 180:
                    compact_line = compact_line[:180] + "..."

                line_hits.append(
                    {
                        "line": lineno,
                        "matched": ",".join(sorted(set(matched))),
                        "text": compact_line,
                    }
                )

        if line_hits:
            hit_files.append((rel, rel in indexed_sources, line_hits[:8]))

    if not hit_files:
        print("没有发现 storage / localStorage / IndexedDB / API 相关关键词。")
        print()
        return

    for rel, indexed, hits in hit_files[:80]:
        print(f"\n--- {rel} | indexed={str(indexed).lower()} ---")
        for h in hits:
            print(f"L{h['line']} [{h['matched']}] {h['text']}")

    if len(hit_files) > 80:
        print(f"\n只展示前 80 个命中文件，实际命中文件数量：{len(hit_files)}")

    print()


def inspect_related_filenames(indexed_sources: set[str]) -> None:
    print("========== 相关文件名扫描 ==========")

    name_pattern = re.compile(
        r"storage|store|db|database|data|backup|export|import|settings|api|route",
        re.I,
    )

    matches = []

    for path in iter_project_files():
        rel = str(path.relative_to(PROJECT_ROOT))
        if name_pattern.search(rel):
            matches.append(rel)

    for rel in sorted(matches)[:120]:
        print(f"{rel} | indexed={str(rel in indexed_sources).lower()}")

    if len(matches) > 120:
        print(f"\n只展示前 120 个相关文件名，实际数量：{len(matches)}")

    print()


def main() -> None:
    if not PROJECT_ROOT.exists():
        raise SystemExit(f"PROJECT_ROOT 不存在：{PROJECT_ROOT}")

    indexed_sources = load_indexed_sources()
    inspect_suggested_files(indexed_sources)
    inspect_keyword_hits(indexed_sources)
    inspect_related_filenames(indexed_sources)


if __name__ == "__main__":
    main()
