from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse

from project_rag_guarded import answer_question
from storage_audit import run_storage_audit

app = FastAPI(
    title="Trade Journal RAG API",
    description="DeepSeek + LangChain + Chroma RAG API for the trade-journal project.",
    version="0.1.0",
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "trade-journal-rag-api",
    }


@app.post("/ask")
def ask(req: AskRequest):
    try:
        return answer_question(req.question)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"RAG request failed: {type(exc).__name__}: {exc}",
        )

@app.get("/storage-audit")
def storage_audit():
    try:
        return run_storage_audit()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Storage audit failed: {type(exc).__name__}: {exc}",
        )

def _clip_text(text: str, max_chars: int = 1800) -> str:
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "\n\n... [已截断]"


def _source_names(sources):
    names = []
    for item in sources or []:
        if isinstance(item, dict):
            source = item.get("source")
        else:
            source = str(item)

        if source and source not in names:
            names.append(source)

    return names


@app.post("/ask-brief")
def ask_brief(req: AskRequest):
    try:
        result = answer_question(req.question)
        sources = _source_names(result.get("sources", []))

        return {
            "ok": True,
            "type": "rag_brief",
            "project": "trade-journal",
            "question": req.question,
            "answer": _clip_text(result.get("answer", ""), 1800),
            "sources": sources[:8],
            "source_count": len(sources),
            "usage_metadata": result.get("usage_metadata"),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"RAG brief request failed: {type(exc).__name__}: {exc}",
        )


@app.get("/storage-audit/brief")
def storage_audit_brief():
    try:
        result = run_storage_audit()

        flags = result.get("flags", {}) or {}
        evidence_rows = result.get("evidence_rows", []) or []

        evidence_sources = []
        for row in evidence_rows:
            source = row.get("source")
            if source and source not in evidence_sources:
                evidence_sources.append(source)

        verdicts = {
            "localStorage": (
                "存在直接证据"
                if flags.get("has_localstorage_get") and flags.get("has_localstorage_set")
                else "当前扫描范围内未发现完整读写证据"
            ),
            "IndexedDB": (
                "存在直接证据"
                if flags.get("has_indexeddb")
                else "当前扫描范围内未发现直接证据"
            ),
            "backend_api_or_network": (
                "存在直接证据"
                if (
                    flags.get("api_route_file_count", 0) > 0
                    or flags.get("has_network_fetch")
                    or flags.get("has_network_axios")
                    or flags.get("has_network_xhr")
                )
                else "当前扫描范围内未发现直接证据"
            ),
            "database_dependency": (
                "存在数据库相关依赖"
                if flags.get("database_dependency_count", 0) > 0
                else "当前扫描范围内未发现数据库相关依赖"
            ),
        }

        return {
            "ok": True,
            "type": "storage_audit_brief",
            "project_name": result.get("project_name"),
            "project_root": result.get("project_root"),
            "verdicts": verdicts,
            "flags": flags,
            "evidence_row_count": len(evidence_rows),
            "evidence_sources": evidence_sources[:12],
            "api_route_files": result.get("api_route_files", []),
            "dependency_scan": result.get("dependency_scan", {}),
            "summary": _clip_text(result.get("summary", ""), 2200),
            "usage_metadata": result.get("usage_metadata"),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Storage audit brief failed: {type(exc).__name__}: {exc}",
        )

def _format_usage_line(usage) -> str:
    if not usage:
        return "Token：unknown"

    input_tokens = usage.get("input_tokens", "?")
    output_tokens = usage.get("output_tokens", "?")
    total_tokens = usage.get("total_tokens", "?")

    return f"Token：input={input_tokens}, output={output_tokens}, total={total_tokens}"


def _format_sources_text(sources, limit: int = 8) -> str:
    names = _source_names(sources)

    if not names:
        return "来源：无"

    shown = names[:limit]
    lines = ["来源："]

    for idx, source in enumerate(shown, start=1):
        lines.append(f"{idx}. {source}")

    if len(names) > limit:
        lines.append(f"... 另有 {len(names) - limit} 个来源已省略")

    return "\n".join(lines)


@app.post("/ask-text", response_class=PlainTextResponse)
def ask_text(req: AskRequest):
    try:
        result = answer_question(req.question)

        answer = _clip_text(result.get("answer", ""), 2600)
        sources_text = _format_sources_text(result.get("sources", []), limit=8)
        usage_line = _format_usage_line(result.get("usage_metadata"))

        text_parts = [
            "【RAG 问答｜trade-journal】",
            f"问题：{req.question}",
            "",
            "回答：",
            answer,
            "",
            sources_text,
            "",
            usage_line,
        ]

        return PlainTextResponse(chr(10).join(text_parts))

    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"RAG text request failed: {type(exc).__name__}: {exc}",
        )


@app.get("/storage-audit/text", response_class=PlainTextResponse)
def storage_audit_text():
    try:
        result = run_storage_audit()

        flags = result.get("flags", {}) or {}
        evidence_rows = result.get("evidence_rows", []) or []

        localstorage_verdict = (
            "存在直接证据"
            if flags.get("has_localstorage_get") and flags.get("has_localstorage_set")
            else "当前扫描范围内未发现完整读写证据"
        )

        indexeddb_verdict = (
            "存在直接证据"
            if flags.get("has_indexeddb")
            else "当前扫描范围内未发现直接证据"
        )

        backend_verdict = (
            "存在直接证据"
            if (
                flags.get("api_route_file_count", 0) > 0
                or flags.get("has_network_fetch")
                or flags.get("has_network_axios")
                or flags.get("has_network_xhr")
            )
            else "当前扫描范围内未发现直接证据"
        )

        database_verdict = (
            "存在数据库相关依赖"
            if flags.get("database_dependency_count", 0) > 0
            else "当前扫描范围内未发现数据库相关依赖"
        )

        evidence_sources = []
        for row in evidence_rows:
            source = row.get("source")
            if source and source not in evidence_sources:
                evidence_sources.append(source)

        evidence_sources_text = "\n".join(
            f"{idx}. {source}"
            for idx, source in enumerate(evidence_sources[:10], start=1)
        ) or "无"

        summary = _clip_text(result.get("summary", ""), 2200)
        usage_line = _format_usage_line(result.get("usage_metadata"))

        text = (
            "【存储审计｜trade-journal】\n\n"
            "结论：\n"
            f"- localStorage：{localstorage_verdict}\n"
            f"- IndexedDB：{indexeddb_verdict}\n"
            f"- 后端 API / 网络请求：{backend_verdict}\n"
            f"- 数据库依赖：{database_verdict}\n\n"
            "关键 flags：\n"
            f"- has_localstorage_get={flags.get('has_localstorage_get')}\n"
            f"- has_localstorage_set={flags.get('has_localstorage_set')}\n"
            f"- has_storage_key={flags.get('has_storage_key')}\n"
            f"- has_indexeddb={flags.get('has_indexeddb')}\n"
            f"- has_network_fetch={flags.get('has_network_fetch')}\n"
            f"- api_route_file_count={flags.get('api_route_file_count')}\n"
            f"- evidence_row_count={len(evidence_rows)}\n\n"
            "证据来源：\n"
            f"{evidence_sources_text}\n\n"
            "审计摘要：\n"
            f"{summary}\n\n"
            f"{usage_line}"
        )

        return PlainTextResponse(text)

    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Storage audit text failed: {type(exc).__name__}: {exc}",
        )

