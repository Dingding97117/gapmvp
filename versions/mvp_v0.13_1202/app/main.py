"""FastAPI entry point for the MVP-1 evidence-chain workbench."""

import hashlib
import html
import json
import logging
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import Body, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import (
    config,
    db,
    model_config,
    parsing,
    pipeline,
    plan_scaffold,
    short_drafts,
)
from .schemas import (
    DocumentOut,
    HealthResponse,
    ModelConfigUpdate,
    PlanScaffoldRequest,
    PlanUpdate,
    ProjectCreate,
    ProjectUpdate,
    ProjectDetailOut,
    ProjectOut,
    QuotaUpdate,
    RunOut,
    RunRequest,
    SampleResponse,
    UploadResponse,
)


logger = logging.getLogger(__name__)

PLAN_SECTIONS = [
    {"title": "研究背景与问题", "question": "这个缺口为什么重要？你的研究问题是什么？请引用证据卡。"},
    {"title": "文献综述要点", "question": "已有研究做了什么、没做什么？请列出 3–5 条带引用的要点。"},
    {"title": "研究问题与假设", "question": "你的 RQ / 假设是什么？它们与缺口如何对应？"},
    {"title": "研究内容与目标", "question": "你计划完成哪几项工作？边界是什么？"},
    {"title": "研究方法与技术路线", "question": "方法、数据、样本、评估方式；可行性如何？"},
    {"title": "可能的创新方向", "question": "你认为的创新点是什么？请自行判断，不要直接采用 AI 候选。"},
    {"title": "可行性与风险", "question": "数据、时间、伦理、技术风险；如何缓解？"},
    {"title": "进度安排", "question": "周 / 月里程碑。"},
    {"title": "参考文献", "question": "按 GB/T 7714 / APA 7；与证据卡对应。"},
]
SHORT_DRAFT_NOTE = (
    "短草稿为 RED-05 条件功能：默认关闭，需老师确认后才能启用；"
    "未确认前不生成任何短草稿。"
)

# Bootstrap eagerly so that a TestClient created without the lifespan context
# still sees an initialized database.
config.ensure_dirs()
db.init_db()


@asynccontextmanager
async def lifespan(app: FastAPI):
    config.ensure_dirs()
    db.init_db()
    stale = db.mark_stale_runs()
    if stale:
        logger.warning("Marked %s stale run(s) as failed on startup", stale)
    yield


app = FastAPI(
    title="Gap MVP-1",
    version=config.VERSION,
    description="Evidence-chain workbench: PDFs -> summaries -> gaps -> topics",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    messages = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", []))
        messages.append(
            "{}: {}".format(location, error.get("msg", "参数不合法"))
        )
    return JSONResponse(
        status_code=422,
        content={"detail": "请求参数不合法：" + "; ".join(messages)},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误，请查看服务端日志。"},
    )


if config.STATIC_DIR.is_dir():
    app.mount(
        "/static",
        StaticFiles(directory=str(config.STATIC_DIR)),
        name="static",
    )


def _project_public(project: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": project["id"],
        "name": project["name"],
        "direction": project.get("direction") or "",
        "created_at": project["created_at"],
        "document_count": project.get("document_count"),
        "parsed_count": project.get("parsed_count"),
        "run": project.get("run"),
    }


def _require_project(project_id: int) -> Dict[str, Any]:
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


def _display_filename(filename: Optional[str]) -> str:
    name = Path(filename or "未命名.pdf").name.strip()
    if not name:
        name = "未命名.pdf"
    return name[:255]


def _document_public(document: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": document["id"],
        "project_id": document["project_id"],
        "filename": document["filename"],
        "size": document["size"],
        "sha256": document.get("sha256"),
        "page_count": document["page_count"],
        "status": document["status"],
        "error": document.get("error"),
        "ocr_used": bool(document.get("ocr_used")),
        "created_at": document["created_at"],
    }


def _run_public(run: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if run is None:
        return None
    return {
        "id": run["id"],
        "project_id": run["project_id"],
        "provider": run["provider"],
        "status": run["status"],
        "stage": run.get("stage"),
        "progress": run.get("progress", 0),
        "message": run.get("message"),
        "usage": run.get("usage"),
        "created_at": run["created_at"],
        "finished_at": run.get("finished_at"),
    }


def _claim_public(claim: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": claim["id"],
        "document_id": claim["document_id"],
        "page_no": claim.get("page_no"),
        "quote": claim.get("quote") or "",
        "claim": claim.get("claim") or "",
        "verified": bool(claim.get("verified")),
        "reason": claim.get("reason"),
    }


def _evidence_public(
    evidence: Dict[str, Any], documents_by_id: Dict[int, Dict[str, Any]]
) -> Dict[str, Any]:
    document = documents_by_id.get(int(evidence.get("document_id") or 0))
    filename = (
        document["filename"]
        if document
        else (evidence.get("filename") or "未知文献")
    )
    return {
        "id": evidence.get("id"),
        "document_id": evidence.get("document_id"),
        "filename": filename,
        "document_title": parsing.title_from_filename(filename),
        "page_no": evidence.get("page_no"),
        "quote": evidence.get("quote") or "",
        "verification_status": evidence.get("verification_status")
        or "unverified",
    }


def _summary_public(summary: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not summary:
        return None
    return {
        "language": summary.get("language") or "",
        "research_question": summary.get("research_question") or "",
        "method": summary.get("method") or "",
        "data": summary.get("data") or "",
        "findings": summary.get("findings") or "",
        "limitations": summary.get("limitations") or "",
        "future_work": summary.get("future_work") or "",
        "created_at": summary.get("created_at") or "",
    }


def _dedupe_notes(notes: List[str]) -> List[str]:
    result: List[str] = []
    for note in notes:
        if note and note not in result:
            result.append(note)
    return result


def _build_results(project_id: int) -> Dict[str, Any]:
    project = _require_project(project_id)
    documents = db.list_documents(project_id)
    run = db.get_latest_run(project_id)
    summaries = {
        int(item["document_id"]): item for item in db.list_summaries(project_id)
    }
    claims = db.list_claims(project_id)
    claims_by_document: Dict[int, List[Dict[str, Any]]] = {}
    for claim in claims:
        claims_by_document.setdefault(int(claim["document_id"]), []).append(
            claim
        )

    documents_public: List[Dict[str, Any]] = []
    for document in documents:
        document_id = int(document["id"])
        documents_public.append(
            {
                "id": document_id,
                "filename": document["filename"],
                "title": parsing.title_from_filename(document["filename"]),
                "size": document["size"],
                "sha256": document.get("sha256"),
                "page_count": document["page_count"],
                "status": document["status"],
                "error": document.get("error"),
                "ocr_used": bool(document.get("ocr_used")),
                "created_at": document["created_at"],
                "summary": _summary_public(summaries.get(document_id)),
                "claims": [
                    _claim_public(claim)
                    for claim in claims_by_document.get(document_id, [])
                ],
            }
        )

    documents_by_id = {int(document["id"]): document for document in documents}
    gaps_public: List[Dict[str, Any]] = []
    topics_public: List[Dict[str, Any]] = []
    if run is not None:
        for gap in db.list_gaps(int(run["id"])):
            evidence = [
                _evidence_public(item, documents_by_id)
                for item in db.list_gap_evidence(int(gap["id"]))
            ]
            gaps_public.append(
                {
                    "id": gap["id"],
                    "type": gap.get("type") or "",
                    "title": gap.get("title") or "",
                    "description": gap.get("description") or "",
                    "confidence": gap.get("confidence") or "",
                    "reason": gap.get("reason") or "",
                    "counter_evidence": gap.get("counter_evidence") or "",
                    "possible_direction": gap.get("possible_direction") or "",
                    "status": gap.get("status") or "",
                    "evidence": evidence,
                }
            )
        gap_titles = {
            int(gap["id"]): gap.get("title") or "" for gap in gaps_public
        }
        for topic in db.list_topics(int(run["id"])):
            evidence = [
                _evidence_public(item, documents_by_id)
                for item in db.list_topic_evidence(int(topic["id"]))
            ]
            topic_gap_id = topic.get("gap_id")
            gap_title = ""
            if topic_gap_id is not None:
                gap_title = gap_titles.get(int(topic_gap_id), "")
            topics_public.append(
                {
                    "id": topic["id"],
                    "title": topic.get("title") or "",
                    "gap_id": topic.get("gap_id"),
                    "gap_title": gap_title,
                    "research_question": topic.get("research_question")
                    or "",
                    "methods": topic.get("methods") or "",
                    "data_sources": topic.get("data_sources") or "",
                    "innovation": topic.get("innovation") or "",
                    "feasibility": topic.get("feasibility") or "",
                    "risks": topic.get("risks") or "",
                    "confidence": topic.get("confidence") or "",
                    "status": topic.get("status") or "",
                    "evidence": evidence,
                }
            )

    verified_claims = [claim for claim in claims if claim.get("verified")]
    unverified_claims = [claim for claim in claims if not claim.get("verified")]
    parsed_documents = [
        document for document in documents if document["status"] == "parsed"
    ]

    stats = {
        "document_count": len(documents),
        "parsed_count": len(parsed_documents),
        "summary_count": len(summaries),
        "claim_count": len(claims),
        "verified_claim_count": len(verified_claims),
        "unverified_claim_count": len(unverified_claims),
        "gap_count": len(gaps_public),
        "topic_count": len(topics_public),
    }

    notes: List[str] = []
    if run is None:
        notes.append(
            "尚未运行分析。请先准备至少 {} 篇 PDF。".format(
                config.MIN_PAPERS
            )
        )
    if len(documents) < config.MIN_PAPERS:
        notes.append(
            "当前 {} 篇文献；至少需要 {} 篇才能开始分析。".format(
                len(documents), config.MIN_PAPERS
            )
        )
    failed_documents = [
        document for document in documents if document["status"] == "failed"
    ]
    if failed_documents:
        notes.append(
            "{} 篇文献解析失败，失败原因见文献列表；它们未进入分析。".format(
                len(failed_documents)
            )
        )
    if run is not None and run.get("status") == "completed":
        if stats["verified_claim_count"] == 0:
            notes.append(
                "没有通过原文校验的证据，未生成研究缺口与候选选题；未凑数。"
            )
        elif stats["gap_count"] == 0:
            notes.append(
                "候选研究缺口均未通过原文证据校验，已全部剔除；未凑数。"
            )
        elif stats["gap_count"] < 3:
            notes.append(
                "有效证据不足：仅生成 {} 条缺口（目标 3–5 条），未凑数。".format(
                    stats["gap_count"]
                )
            )
        if stats["gap_count"] > 0 and stats["topic_count"] == 0:
            notes.append(
                "候选选题均未关联有效缺口或通过校验的证据，已全部剔除；未凑数。"
            )
        elif 0 < stats["topic_count"] < 3:
            notes.append(
                "证据或缺口不足：仅生成 {} 个选题（目标 3–5 个），未凑数。".format(
                    stats["topic_count"]
                )
            )
    if stats["unverified_claim_count"] > 0:
        notes.append(
            "{} 条证据未通过原文校验，已标记 unverified，并排除在缺口/选题"
            "证据链之外。".format(stats["unverified_claim_count"])
        )
    notes = _dedupe_notes(notes)

    return {
        "project": {
            "id": project["id"],
            "name": project["name"],
            "direction": project.get("direction") or "",
            "created_at": project["created_at"],
            "document_count": len(documents),
            "parsed_count": len(parsed_documents),
        },
        "run": _run_public(run),
        "documents": documents_public,
        "gaps": gaps_public,
        "topics": topics_public,
        "stats": stats,
        "notes": notes,
    }


def _markdown_quote(text: str) -> str:
    lines = (text or "").splitlines() or [""]
    return "\n".join("> {}".format(line) for line in lines)


def _render_markdown(results: Dict[str, Any]) -> str:
    project = results["project"]
    run = results.get("run") or {}
    stats = results["stats"]
    lines: List[str] = []
    lines.append("# {} — 选题证据链结果".format(project["name"]))
    lines.append("")
    lines.append("- 项目 ID：{}".format(project["id"]))
    lines.append("- 研究方向：{}".format(project.get("direction") or "未指定"))
    lines.append("- 导出时间：{}".format(db.now_iso()))
    lines.append("- 应用版本：{}".format(config.VERSION))
    lines.append("- Provider：{}".format(run.get("provider") or "未运行"))
    lines.append("- 运行状态：{}".format(run.get("status") or "未运行"))
    if run.get("message"):
        lines.append("- 运行信息：{}".format(run["message"]))
    lines.append("")
    lines.append("## 概览")
    lines.append("")
    lines.append(
        "| 文献 | 解析成功 | 摘要 | 证据 | 已核验 | 缺口 | 选题 |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    lines.append(
        "| {document_count} | {parsed_count} | {summary_count} | "
        "{claim_count} | {verified_claim_count} | {gap_count} | "
        "{topic_count} |".format(**stats)
    )
    lines.append("")
    notes = results.get("notes") or []
    if notes:
        lines.append("## 说明")
        lines.append("")
        for note in notes:
            lines.append("- {}".format(note))
        lines.append("")

    lines.append("## 一、文献摘要")
    lines.append("")
    if not results["documents"]:
        lines.append("（暂无文献）")
        lines.append("")
    for document in results["documents"]:
        lines.append(
            "### [D{}] {}".format(document["id"], document["filename"])
        )
        lines.append("")
        lines.append(
            "- 状态：{}；页数：{}".format(
                document["status"], document["page_count"]
            )
        )
        if document.get("error"):
            lines.append("- 失败原因：{}".format(document["error"]))
        summary = document.get("summary")
        if not summary:
            lines.append("- 摘要：尚未生成")
        else:
            lines.append(
                "- 研究问题：{}".format(summary["research_question"])
            )
            lines.append("- 方法：{}".format(summary["method"]))
            lines.append("- 数据：{}".format(summary["data"]))
            lines.append("- 发现：{}".format(summary["findings"]))
            lines.append("- 局限：{}".format(summary["limitations"]))
            lines.append("- 未来工作：{}".format(summary["future_work"]))
        claims = document.get("claims") or []
        if not claims:
            lines.append("- 证据候选：无")
        else:
            lines.append("- 证据候选：")
            for claim in claims:
                if claim["verified"]:
                    status = "已核验，第 {} 页".format(claim["page_no"])
                else:
                    status = "未核验（{}）".format(
                        claim.get("reason") or "quote_not_found"
                    )
                lines.append(
                    "  - [{}] 主张：{}".format(status, claim["claim"])
                )
                lines.append("")
                lines.append(_markdown_quote(claim["quote"]))
        lines.append("")

    lines.append("## 二、研究缺口")
    lines.append("")
    if not results["gaps"]:
        lines.append("（未生成研究缺口；原因见上方说明。）")
        lines.append("")
    for gap in results["gaps"]:
        lines.append("### [G{}] {}".format(gap["id"], gap["title"]))
        lines.append("")
        lines.append("- 类型：{}".format(gap["type"]))
        lines.append("- 置信度：{}".format(gap["confidence"]))
        lines.append("- 描述：{}".format(gap["description"]))
        lines.append("- 理由：{}".format(gap["reason"]))
        lines.append("- 反证/冲突：{}".format(gap["counter_evidence"]))
        lines.append("- 可能方向：{}".format(gap["possible_direction"]))
        lines.append("- 证据：")
        for evidence in gap["evidence"]:
            lines.append(
                "  - {}，第 {} 页（{}）".format(
                    evidence["filename"],
                    evidence["page_no"],
                    evidence["verification_status"],
                )
            )
            lines.append("")
            lines.append(_markdown_quote(evidence["quote"]))
        lines.append("")

    lines.append("## 三、候选选题")
    lines.append("")
    if not results["topics"]:
        lines.append("（未生成候选选题；原因见上方说明。）")
        lines.append("")
    for topic in results["topics"]:
        lines.append("### [T{}] {}".format(topic["id"], topic["title"]))
        lines.append("")
        lines.append(
            "- 对应缺口：[G{}] {}".format(
                topic["gap_id"], topic["gap_title"]
            )
        )
        lines.append(
            "- 研究问题：{}".format(topic["research_question"])
        )
        lines.append("- 方法：{}".format(topic["methods"]))
        lines.append("- 数据来源：{}".format(topic["data_sources"]))
        lines.append("- 创新性：{}".format(topic["innovation"]))
        lines.append("- 可行性：{}".format(topic["feasibility"]))
        lines.append("- 风险：{}".format(topic["risks"]))
        lines.append("- 置信度：{}".format(topic["confidence"]))
        lines.append("- 证据：")
        for evidence in topic["evidence"]:
            lines.append(
                "  - {}，第 {} 页（{}）".format(
                    evidence["filename"],
                    evidence["page_no"],
                    evidence["verification_status"],
                )
            )
            lines.append("")
            lines.append(_markdown_quote(evidence["quote"]))
        lines.append("")

    lines.append("## 四、证据校验说明")
    lines.append("")
    lines.append(
        "所有进入缺口与选题的证据均经过空白归一化原文子串校验；"
        "未核验证据仅保留在文献证据候选中，不进入缺口/选题证据链。"
    )
    lines.append("")
    lines.append(
        "- 证据候选：{}；已核验：{}；未核验：{}。".format(
            stats["claim_count"],
            stats["verified_claim_count"],
            stats["unverified_claim_count"],
        )
    )
    usage = run.get("usage") or {}
    if usage:
        lines.append(
            "- 调用次数：{}；tokens：{}；耗时：{} 秒。".format(
                usage.get("calls", 0),
                usage.get("total_tokens", 0),
                usage.get("elapsed_sec", "-"),
            )
        )
    lines.append("")
    return "\n".join(lines)


@app.get("/", include_in_schema=False)
def index():
    index_path = config.STATIC_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=500, detail="UI 文件缺失：static/index.html")
    return FileResponse(str(index_path), media_type="text/html")


@app.get("/api/health", response_model=HealthResponse)
def health():
    custom = model_config.public()
    return {
        "status": "ok",
        "provider_configured": config.deepseek_configured(),
        "version": config.VERSION,
        "default_provider": config.default_provider(),
        "deepseek_model": config.DEEPSEEK_MODEL,
        "custom_configured": custom["configured"],
        "custom_label": custom["label"],
        "custom_model": custom["model"],
        "min_papers": config.MIN_PAPERS,
        "max_papers": config.MAX_PAPERS,
    }


def _clean_model_base_url(value: str) -> str:
    base = (value or "").strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(
            status_code=400,
            detail="Base URL 必须以 http:// 或 https:// 开头，并包含主机名。",
        )
    return base


@app.get("/api/model-config")
def get_model_config():
    return model_config.public()


@app.put("/api/model-config")
def put_model_config(payload: ModelConfigUpdate):
    base_url = _clean_model_base_url(payload.base_url)
    model = (payload.model or "").strip()
    if not model:
        raise HTTPException(status_code=400, detail="模型名不能为空")
    saved = model_config.save(
        payload.label,
        base_url,
        model,
        payload.api_key or "",
    )
    return saved


@app.delete("/api/model-config")
def delete_model_config():
    return model_config.clear()


@app.post("/api/model-config/test")
def test_model_config(payload: Optional[ModelConfigUpdate] = Body(default=None)):
    saved = model_config.load()
    base_url = (
        _clean_model_base_url(payload.base_url)
        if payload is not None
        else (saved.get("base_url") or "")
    )
    model = (payload.model if payload is not None else saved.get("model") or "").strip()
    api_key = (
        (payload.api_key or "").strip()
        if payload is not None and (payload.api_key or "").strip()
        else (saved.get("api_key") or "")
    )
    if not base_url or not model or not api_key:
        raise HTTPException(
            status_code=400,
            detail="请先填写 Base URL、模型名和 API Key。",
        )
    try:
        response = httpx.get(
            "{}/models".format(base_url),
            headers={"Authorization": "Bearer {}".format(api_key)},
            timeout=httpx.Timeout(20.0, connect=10.0),
        )
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        return {
            "ok": False,
            "message": "连接失败：{}".format(str(exc)[:200]),
        }
    if response.status_code in (401, 403):
        return {
            "ok": False,
            "message": "Key 无效或没有权限（HTTP {}）。".format(
                response.status_code
            ),
        }
    if response.status_code == 404:
        return {
            "ok": False,
            "message": "该接口未提供 /models，无法自动测试；可保存后运行分析验证。",
        }
    if response.status_code >= 400:
        return {
            "ok": False,
            "message": "接口返回 HTTP {}。".format(response.status_code),
        }
    model_count = None
    try:
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("data"), list):
            model_count = len(data["data"])
    except ValueError:
        model_count = None
    message = "连接成功"
    if model_count is not None:
        message += "，接口列出 {} 个模型".format(model_count)
    return {"ok": True, "message": message, "model_count": model_count}


@app.get("/api/projects", response_model=List[ProjectOut])
def list_projects():
    return [_project_public(project) for project in db.list_projects()]


@app.post("/api/projects", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectCreate):
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="项目名称不能为空")
    direction = (payload.direction or "").strip()
    project = db.create_project(name, direction)
    return _project_public(project)


@app.put("/api/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, payload: ProjectUpdate):
    _require_project(project_id)
    name = None
    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="项目名称不能为空")
    direction = None
    if payload.direction is not None:
        direction = payload.direction.strip()
    project = db.update_project(project_id, name=name, direction=direction)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    return _project_public(project)


@app.get("/api/projects/{project_id}", response_model=ProjectDetailOut)
def get_project(project_id: int):
    project = _require_project(project_id)
    documents = db.list_documents(project_id)
    run = db.get_latest_run(project_id)
    project_public = _project_public(project)
    project_public["document_count"] = len(documents)
    project_public["parsed_count"] = len(
        [document for document in documents if document["status"] == "parsed"]
    )
    project_public["run"] = _run_public(run)
    return {
        "project": project_public,
        "documents": [_document_public(document) for document in documents],
        "run": _run_public(run),
        "document_count": len(documents),
        "parsed_count": project_public["parsed_count"],
    }


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: int):
    project = _require_project(project_id)
    if pipeline.is_project_running(project_id):
        raise HTTPException(
            status_code=409, detail="项目正在分析，无法删除；请等待运行结束。"
        )
    deleted = db.delete_project(project_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    shutil.rmtree(
        config.UPLOAD_DIR / "project_{}".format(project_id),
        ignore_errors=True,
    )
    return {"deleted": True, "id": project_id}


@app.post(
    "/api/projects/{project_id}/papers", response_model=UploadResponse
)
async def upload_papers(
    project_id: int, files: List[UploadFile] = File(...)
):
    _require_project(project_id)
    if not files:
        raise HTTPException(status_code=400, detail="请选择至少一个 PDF 文件")

    upload_dir = config.UPLOAD_DIR / "project_{}".format(project_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    current_count = db.count_documents(project_id)
    remaining = max(0, config.MAX_PAPERS - current_count)
    uploaded: List[Dict[str, Any]] = []
    failed: List[Dict[str, str]] = []

    for upload in files:
        filename = _display_filename(upload.filename)
        try:
            if not filename.lower().endswith(".pdf"):
                failed.append(
                    {"filename": filename, "reason": "仅支持 .pdf 文件"}
                )
                continue
            if remaining <= 0:
                failed.append(
                    {
                        "filename": filename,
                        "reason": "项目文献已达上限 {} 篇".format(
                            config.MAX_PAPERS
                        ),
                    }
                )
                continue

            destination = upload_dir / "{}.pdf".format(uuid.uuid4().hex)
            size = 0
            header = b""
            digest = hashlib.sha256()
            too_large = False
            try:
                with open(destination, "wb") as handle:
                    while True:
                        chunk = await upload.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > config.MAX_FILE_BYTES:
                            too_large = True
                            break
                        if len(header) < 1024:
                            header += chunk[: 1024 - len(header)]
                        digest.update(chunk)
                        handle.write(chunk)
            except Exception:
                if destination.exists():
                    destination.unlink()
                raise

            if too_large:
                if destination.exists():
                    destination.unlink()
                failed.append(
                    {
                        "filename": filename,
                        "reason": "文件超过 {}MB 上限".format(
                            config.MAX_FILE_MB
                        ),
                    }
                )
                continue
            if size == 0:
                destination.unlink()
                failed.append({"filename": filename, "reason": "空文件"})
                continue
            if b"%PDF" not in header:
                destination.unlink()
                failed.append(
                    {
                        "filename": filename,
                        "reason": "不是有效的 PDF（缺少 %PDF 文件头）",
                    }
                )
                continue

            sha256 = digest.hexdigest()
            if db.project_has_sha(project_id, sha256):
                destination.unlink()
                failed.append(
                    {
                        "filename": filename,
                        "reason": "重复文献（SHA-256 与已上传文件相同）",
                    }
                )
                continue

            document = db.add_document(
                project_id,
                filename,
                str(destination),
                size,
                sha256,
            )
            uploaded.append(document)
            remaining -= 1
        finally:
            try:
                await upload.close()
            except Exception:
                pass

    return {
        "uploaded": [_document_public(document) for document in uploaded],
        "failed": failed,
        "total": len(uploaded),
    }


@app.post(
    "/api/projects/{project_id}/sample", response_model=SampleResponse
)
def add_sample_papers(project_id: int):
    _require_project(project_id)
    sample_paths = sorted(
        path for path in config.SAMPLES_DIR.glob("*.pdf") if path.is_file()
    )
    if len(sample_paths) < config.MIN_PAPERS:
        raise HTTPException(
            status_code=400,
            detail=(
                "内置示例文献不足 {} 篇（当前 {} 篇）。请先在 mvp 目录运行："
                "python scripts/make_sample_pdfs.py".format(
                    config.MIN_PAPERS, len(sample_paths)
                )
            ),
        )

    upload_dir = config.UPLOAD_DIR / "project_{}".format(project_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    current_count = db.count_documents(project_id)
    remaining = max(0, config.MAX_PAPERS - current_count)
    copied = 0
    skipped = 0
    failed: List[Dict[str, str]] = []
    documents: List[Dict[str, Any]] = []

    for sample_path in sample_paths:
        if remaining <= 0:
            failed.append(
                {
                    "filename": sample_path.name,
                    "reason": "项目文献已达上限 {} 篇".format(
                        config.MAX_PAPERS
                    ),
                }
            )
            continue
        try:
            sha256 = parsing.file_sha256(str(sample_path))
        except Exception as exc:
            failed.append(
                {
                    "filename": sample_path.name,
                    "reason": "读取示例文件失败：{}".format(str(exc)[:120]),
                }
            )
            continue
        if db.project_has_sha(project_id, sha256):
            skipped += 1
            continue
        destination = upload_dir / "{}.pdf".format(uuid.uuid4().hex)
        try:
            shutil.copy2(str(sample_path), str(destination))
            document = db.add_document(
                project_id,
                sample_path.name,
                str(destination),
                int(sample_path.stat().st_size),
                sha256,
            )
        except Exception as exc:
            if destination.exists():
                destination.unlink()
            failed.append(
                {
                    "filename": sample_path.name,
                    "reason": "复制示例文件失败：{}".format(str(exc)[:120]),
                }
            )
            continue
        copied += 1
        remaining -= 1
        documents.append(_document_public(document))

    return {
        "copied": copied,
        "skipped": skipped,
        "failed": failed,
        "documents": documents,
    }


@app.delete("/api/projects/{project_id}/documents/{document_id}")
def delete_project_document(project_id: int, document_id: int):
    _require_project(project_id)
    if pipeline.is_project_running(project_id):
        raise HTTPException(
            status_code=409,
            detail="项目正在分析，暂不能删除文献；请等待运行结束。",
        )
    document = db.get_document(document_id)
    if document is None or int(document.get("project_id") or 0) != project_id:
        raise HTTPException(status_code=404, detail="文献不存在")
    deleted = db.delete_document(project_id, document_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="文献不存在")
    storage_path = Path(str(deleted.get("storage_path") or ""))
    try:
        upload_root = (
            config.UPLOAD_DIR / "project_{}".format(project_id)
        ).resolve()
        resolved = storage_path.resolve()
        if resolved == upload_root or upload_root in resolved.parents:
            resolved.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        logger.warning(
            "Failed to remove document file %s: %s", storage_path, exc
        )
    run = db.get_latest_run(project_id)
    return {
        "deleted": True,
        "id": document_id,
        "filename": deleted.get("filename") or "",
        "analysis_stale": bool(run and run.get("status") == "completed"),
    }


@app.post("/api/projects/{project_id}/run", response_model=RunOut)
def start_analysis(
    project_id: int, payload: Optional[RunRequest] = Body(default=None)
):
    _require_project(project_id)
    quota = db.get_quota()
    if not quota["unlimited"] and (quota.get("remaining_cny") or 0) <= 0:
        raise HTTPException(
            status_code=400,
            detail="本周期 AI 额度已用尽（已用 ¥{:.2f} / 额度 ¥{:.2f}），请管理员调整额度后再运行。".format(
                quota["used_cny"], quota["amount_cny"]
            ),
        )
    provider = (
        payload.provider
        if payload is not None and payload.provider
        else config.default_provider()
    )
    provider = (provider or "mock").strip().lower()
    if provider not in ("mock", "deepseek", "custom"):
        raise HTTPException(
            status_code=400,
            detail=(
                "不支持的 Provider：{}；可选 mock、deepseek 或 custom。"
            ).format(provider),
        )
    if provider == "deepseek" and not config.deepseek_configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "未配置 DEEPSEEK_API_KEY，无法使用 DeepSeek；"
                "请在「模型设置」中填写 Key，或改用 Mock Provider。"
            ),
        )
    if provider == "custom" and not model_config.configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "自定义模型尚未配置完整（Base URL / 模型名 / API Key）；"
                "请先在「模型设置」中保存。"
            ),
        )
    document_count = db.count_documents(project_id)
    if document_count < config.MIN_PAPERS:
        raise HTTPException(
            status_code=400,
            detail="至少需要 {} 篇文献才能开始分析（当前 {} 篇）。".format(
                config.MIN_PAPERS, document_count
            ),
        )
    try:
        run = pipeline.start_run(project_id, provider)
    except pipeline.RunConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except pipeline.RunStartError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return _run_public(run)


@app.get("/api/projects/{project_id}/run")
def get_run(project_id: int):
    _require_project(project_id)
    run = db.get_latest_run(project_id)
    if run is None:
        return {
            "id": None,
            "project_id": project_id,
            "provider": None,
            "status": "idle",
            "stage": None,
            "progress": 0,
            "message": "尚未运行分析",
            "usage": None,
            "created_at": None,
            "finished_at": None,
        }
    return _run_public(run)


@app.get("/api/projects/{project_id}/results")
def get_results(project_id: int):
    return _build_results(project_id)


@app.get("/api/projects/{project_id}/export")
def export_results(
    project_id: int,
    export_format: str = Query(default="json", alias="format"),
):
    results = _build_results(project_id)
    normalized = (export_format or "json").strip().lower()
    if normalized == "markdown":
        normalized = "md"
    if normalized not in ("json", "md"):
        raise HTTPException(
            status_code=400, detail="format 只支持 json 或 md"
        )
    exported_at = db.now_iso()
    if normalized == "json":
        payload = dict(results)
        payload["exported_at"] = exported_at
        payload["app_version"] = config.VERSION
        body = json.dumps(payload, ensure_ascii=False, indent=2)
        return Response(
            content=body,
            media_type="application/json; charset=utf-8",
            headers={
                "Content-Disposition": (
                    'attachment; filename="project_{}_results.json"'.format(
                        project_id
                    )
                )
            },
        )
    body = _render_markdown(results)
    body += "\n\n---\n\n导出时间：{}\n".format(exported_at)
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": (
                'attachment; filename="project_{}_results.md"'.format(
                    project_id
                )
            )
        },
    )


# ---------------------------------------------------------------------------
# Research plan / AI usage / evidence pack / quota
# ---------------------------------------------------------------------------


def _plan_payload(project_id: int) -> Dict[str, Any]:
    results = _build_results(project_id)
    topics = results.get("topics") or []
    topic = topics[0] if topics else None
    saved = db.get_research_plan(project_id)
    notes: Dict[str, Any] = {}
    if saved:
        try:
            notes = json.loads(saved.get("sections_json") or "{}")
        except (TypeError, ValueError):
            notes = {}
    if not isinstance(notes, dict):
        notes = {}
    sections = []
    for index, item in enumerate(PLAN_SECTIONS):
        note = notes.get(str(index), notes.get(index, ""))
        sections.append(
            {
                "index": index,
                "title": item["title"],
                "question": item["question"],
                "note": note if isinstance(note, str) else "",
            }
        )
    saved_topic = notes.get("_topic")
    topic_text = saved_topic if isinstance(saved_topic, str) else ""
    if not topic_text and topic:
        topic_text = topic.get("title") or ""
    return {
        "project": results["project"],
        "topic": topic,
        "topic_text": topic_text,
        "sections": sections,
        "short_draft_enabled": bool(config.SHORT_DRAFT_ENABLED),
        "short_draft_note": SHORT_DRAFT_NOTE,
    }


def _ai_declaration_markdown(project: Dict[str, Any], records: List[Dict[str, Any]]) -> str:
    lines = [
        "# AI 使用声明（模板）",
        "",
        "- 项目：{}".format(project.get("name") or ""),
        "- 生成时间：{}".format(db.now_iso()),
        "- 工具：文献缺口与选题助手（MVP-1）",
        "",
        "本人在本研究中使用了本工具进行以下辅助工作：",
        "",
    ]
    if records:
        for index, record in enumerate(records, start=1):
            lines.append(
                "{}. {}：provider={}，model={}；输入范围：{}；输出摘要：{}；时间：{}。".format(
                    index,
                    record.get("purpose") or "AI 辅助",
                    record.get("provider") or "",
                    record.get("model") or "",
                    record.get("input_scope") or "",
                    record.get("output_summary") or "",
                    record.get("created_at") or "",
                )
            )
    else:
        lines.append("尚无 AI 使用记录；如后续调用模型，将在此登记。")
    lines.extend(
        [
            "",
            "本工具未生成论文正文、章节或开题报告全文，未进行 AI 改写 / 降重，未生成实验数据或图表。",
            "论文的研究思路、核心创新、论证、结论与最终文本均由本人完成；引用与证据由本人核验。",
            "",
            "声明人：________",
            "日期：{}".format(db.now_iso()[:10]),
        ]
    )
    return "\n".join(lines)


def _ai_usage_payload(project_id: int) -> Dict[str, Any]:
    project = _require_project(project_id)
    records = db.list_ai_usage(project_id)
    return {
        "project": {
            "id": project["id"],
            "name": project["name"],
        },
        "records": records,
        "declaration": _ai_declaration_markdown(project, records),
        "short_draft_enabled": False,
        "short_draft_note": SHORT_DRAFT_NOTE,
    }


def _evidence_pack_html(project_id: int) -> str:
    results = _build_results(project_id)
    project = results["project"]
    run = results.get("run") or {}
    topics = results.get("topics") or []
    gaps = results.get("gaps") or []
    usage = db.list_ai_usage(project_id)
    quota = db.get_quota()

    def e(value: Any) -> str:
        return html.escape(str(value if value is not None else ""))

    topic_html = []
    for topic in topics:
        evidence_html = "".join(
            "<li><b>{}</b> · {} · {}<blockquote>{}</blockquote></li>".format(
                e(ev.get("filename")),
                e(ev.get("page_no")),
                e(ev.get("verification_status")),
                e(ev.get("quote")),
            )
            for ev in (topic.get("evidence") or [])
        )
        topic_html.append(
            "<div class='card'><h3>候选选题：{}</h3>"
            "<p><b>研究问题：</b>{}</p><p><b>方法：</b>{}</p>"
            "<p><b>数据：</b>{}</p><p><b>可能的创新方向（待用户判断）：</b>{}</p>"
            "<p><b>可行性与风险：</b>{} / {}</p>"
            "<p class='meta'>置信度：{} · 对应缺口：{}</p>"
            "<h4>证据（{}）</h4><ul>{}</ul></div>".format(
                e(topic.get("title")),
                e(topic.get("research_question")),
                e(topic.get("methods")),
                e(topic.get("data_sources")),
                e(topic.get("innovation")),
                e(topic.get("feasibility")),
                e(topic.get("risks")),
                e(topic.get("confidence")),
                e(topic.get("gap_title")),
                len(topic.get("evidence") or []),
                evidence_html or "<li>无证据（不应出现）。</li>",
            )
        )
    gap_html = []
    for gap in gaps:
        evidence_html = "".join(
            "<li><b>{}</b> · {} · {}<blockquote>{}</blockquote></li>".format(
                e(ev.get("filename")),
                e(ev.get("page_no")),
                e(ev.get("verification_status")),
                e(ev.get("quote")),
            )
            for ev in (gap.get("evidence") or [])
        )
        gap_html.append(
            "<div class='card'><h3>缺口：{}</h3><p>{}</p>"
            "<p class='meta'>类型：{} · 置信度：{} · 反证：{}</p>"
            "<h4>证据（{}）</h4><ul>{}</ul></div>".format(
                e(gap.get("title")),
                e(gap.get("description")),
                e(gap.get("type")),
                e(gap.get("confidence")),
                e(gap.get("counter_evidence")),
                len(gap.get("evidence") or []),
                evidence_html or "<li>无证据（不应出现）。</li>",
            )
        )
    usage_html = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            e(item.get("created_at")),
            e(item.get("purpose")),
            e(item.get("provider")),
            e(item.get("model")),
            e(item.get("output_summary")),
        )
        for item in usage
    ) or "<tr><td colspan='5'>尚无 AI 使用记录。</td></tr>"
    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>证据包 · {name}</title>
<style>
body{{font-family:system-ui,"PingFang SC",sans-serif;max-width:980px;margin:40px auto;padding:0 20px;line-height:1.7;color:#12203a}}
h1{{font-size:24px}} h2{{font-size:18px;margin-top:30px;border-bottom:1px solid #e2e8f0;padding-bottom:6px}}
.card{{border:1px solid #e2e8f0;border-radius:10px;padding:14px;margin:12px 0}}
.meta{{color:#64748b;font-size:12px}} blockquote{{margin:6px 0;padding:6px 10px;border-left:3px solid #cbd5e1;color:#475569}}
.warn{{background:#fffbeb;border:1px solid #fde68a;color:#92400e;padding:10px;border-radius:8px}}
table{{width:100%;border-collapse:collapse;font-size:12px}} th,td{{border-bottom:1px solid #e2e8f0;padding:6px;text-align:left}}
</style></head><body>
<h1>证据包 / 质询材料：{name}</h1>
<p class="meta">只读 · 生成时间 {now} · 仅用于核对选题与证据，不是论文正文</p>
<div class="warn">本工具不生成论文正文 / 章节，不代写、不改写、不降重，不生成数据 / 图表。研究思路、创新、论证、结论由用户本人完成。</div>
<h2>1. 项目与运行</h2><div class="card"><p><b>项目：</b>{name}</p><p><b>研究方向：</b>{direction}</p>
<p><b>运行：</b>{status} · {message}</p><p><b>Provider：</b>{provider}</p>
<p><b>额度：</b>{quota}</p></div>
<h2>2. 候选选题（AI 候选，待用户判断）</h2>{topics}
<h2>3. 研究缺口与证据</h2>{gaps}
<h2>4. AI 使用记录</h2><table><thead><tr><th>时间</th><th>用途</th><th>Provider</th><th>模型</th><th>输出摘要</th></tr></thead><tbody>{usage}</tbody></table>
<h2>5. 审阅提示</h2><div class="card"><p>请抽查：① 每条缺口 / 选题是否有可定位证据；② 选题方法是否可行；③ 风险是否说明；④ 引用是否与原文对应；⑤ AI 使用记录是否完整。</p></div>
</body></html>""".format(
        name=e(project.get("name")),
        now=e(db.now_iso()),
        direction=e(project.get("direction") or "未指定"),
        status=e(run.get("status") or "未运行"),
        message=e(run.get("message") or ""),
        provider=e(run.get("provider") or ""),
        quota=e(
            "不限"
            if quota.get("unlimited")
            else "已用 ¥{:.2f} / 额度 ¥{:.2f}（{}）".format(
                quota.get("used_cny", 0),
                quota.get("amount_cny", 0),
                quota.get("period", "monthly"),
            )
        ),
        topics="".join(topic_html) or "<p>暂无候选选题。</p>",
        gaps="".join(gap_html) or "<p>暂无研究缺口。</p>",
        usage=usage_html,
    )


@app.get("/api/projects/{project_id}/plan")
def get_plan(project_id: int):
    _require_project(project_id)
    return _plan_payload(project_id)


@app.put("/api/projects/{project_id}/plan")
def put_plan(project_id: int, payload: PlanUpdate):
    _require_project(project_id)
    notes: Dict[str, str] = {}
    saved = db.get_research_plan(project_id)
    if saved:
        try:
            existing = json.loads(saved.get("sections_json") or "{}")
        except (TypeError, ValueError):
            existing = {}
        if not isinstance(existing, dict):
            existing = {}
        saved_topic = existing.get("_topic")
        if isinstance(saved_topic, str) and saved_topic:
            notes["_topic"] = saved_topic[:500]
    if payload.topic is not None:
        notes["_topic"] = (payload.topic or "").strip()[:500]
        if not notes["_topic"]:
            notes.pop("_topic", None)
    for key, value in (payload.notes or {}).items():
        try:
            index = int(key)
        except (TypeError, ValueError):
            continue
        if 0 <= index < len(PLAN_SECTIONS):
            notes[str(index)] = value or ""
    db.save_research_plan(project_id, notes)
    return _plan_payload(project_id)


def _plan_evidence_pool(project_id: int) -> List[Dict[str, Any]]:
    results = _build_results(project_id)
    pool: List[Dict[str, Any]] = []
    seen = set()
    for collection in (results.get("topics") or [], results.get("gaps") or []):
        for entry in collection:
            for evidence in entry.get("evidence") or []:
                if evidence.get("verification_status") != "verified":
                    continue
                key = (
                    evidence.get("filename"),
                    evidence.get("page_no"),
                    evidence.get("quote"),
                )
                if key in seen:
                    continue
                seen.add(key)
                pool.append(evidence)
    return pool


@app.post("/api/projects/{project_id}/plan/scaffold")
def generate_plan_scaffold(
    project_id: int, payload: PlanScaffoldRequest
):
    _require_project(project_id)
    topic_text = (payload.topic or "").strip()
    if not topic_text:
        raise HTTPException(status_code=400, detail="请先输入研究选题。")
    data = plan_scaffold.build(topic_text, _plan_evidence_pool(project_id))
    saved = db.get_research_plan(project_id)
    sections: Dict[str, Any] = {}
    if saved:
        try:
            loaded = json.loads(saved.get("sections_json") or "{}")
            if isinstance(loaded, dict):
                sections = loaded
        except (TypeError, ValueError):
            sections = {}
    sections["_topic"] = topic_text[:500]
    db.save_research_plan(project_id, sections)
    db.save_ai_usage(
        project_id,
        None,
        "template",
        "template",
        "研究计划写作脚手架",
        "用户输入的研究选题与已核验证据",
        "9 个模块的写作问题 / 结构 / 证据线索 / 字数区间；未生成正文",
    )
    return data


@app.post("/api/projects/{project_id}/plan/short-drafts")
def generate_plan_short_drafts(project_id: int):
    _require_project(project_id)
    if not config.SHORT_DRAFT_ENABLED:
        raise HTTPException(
            status_code=403,
            detail="短草稿未启用：RED-05 条件功能默认关闭，需老师确认并设置 SHORT_DRAFT_ENABLED=true。",
        )
    plan = _plan_payload(project_id)
    topic = plan.get("topic")
    if not topic:
        raise HTTPException(
            status_code=400,
            detail="没有可关联的候选选题，无法生成短草稿；请先完成分析。",
        )
    drafts = short_drafts.generate(topic)
    db.save_ai_usage(
        project_id,
        None,
        "template",
        "template",
        "研究计划短草稿",
        "选题与证据",
        "{} 条 ≤200 字短草稿（模板）".format(len(drafts)),
    )
    return {
        "drafts": drafts,
        "note": SHORT_DRAFT_NOTE,
        "short_draft_enabled": True,
    }


@app.get("/api/projects/{project_id}/ai-usage")
def get_ai_usage(project_id: int):
    _require_project(project_id)
    return _ai_usage_payload(project_id)


@app.get("/api/projects/{project_id}/ai-declaration")
def download_ai_declaration(project_id: int):
    project = _require_project(project_id)
    records = db.list_ai_usage(project_id)
    body = _ai_declaration_markdown(project, records)
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": (
                'attachment; filename="project_{}_ai_declaration.md"'.format(
                    project_id
                )
            )
        },
    )


@app.get("/api/projects/{project_id}/evidence-pack")
def download_evidence_pack(project_id: int):
    _require_project(project_id)
    return Response(
        content=_evidence_pack_html(project_id),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": (
                'attachment; filename="project_{}_evidence_pack.html"'.format(
                    project_id
                )
            )
        },
    )


@app.get("/api/quota")
def get_quota():
    return db.get_quota()


@app.put("/api/quota")
def put_quota(payload: QuotaUpdate):
    return db.set_quota(payload.amount_cny, payload.period)
