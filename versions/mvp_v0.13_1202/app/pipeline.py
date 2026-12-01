"""Background analysis pipeline.

Stages and progress follow section 5 of ``07-开发计划.md``:
parse 0-25, summarize 25-55, verify 55-65, gaps 65-85, topics 85-100.

Every gap/topic evidence quote is re-located in the stored page text before it
is persisted.  Unverified quotes never enter the gap/topic evidence chain.
"""

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

from . import config, db, llm, model_config, parsing


logger = logging.getLogger(__name__)


class PipelineError(RuntimeError):
    """A user-visible pipeline failure."""


class RunConflict(RuntimeError):
    """A run is already active for the project."""


class RunStartError(RuntimeError):
    """The run could not be started."""


_active_lock = threading.Lock()
_active_projects = set()


def is_project_running(project_id: int) -> bool:
    with _active_lock:
        return project_id in _active_projects


def start_run(project_id: int, provider_name: str) -> Dict[str, Any]:
    normalized = (provider_name or "mock").strip().lower()
    if normalized not in ("mock", "deepseek", "custom"):
        raise RunStartError("不支持的 Provider：{}".format(provider_name))
    if normalized == "deepseek" and not config.deepseek_configured():
        raise RunStartError(
            "未配置 DEEPSEEK_API_KEY，无法使用 DeepSeek；请改用 Mock Provider。"
        )
    if normalized == "custom" and not model_config.configured():
        raise RunStartError(
            "自定义模型尚未配置完整；请先在「模型设置」中保存。"
        )
    document_count = db.count_documents(project_id)
    if document_count < config.MIN_PAPERS:
        raise RunStartError(
            "至少需要 {} 篇文献才能开始分析（当前 {} 篇）。".format(
                config.MIN_PAPERS, document_count
            )
        )

    with _active_lock:
        if project_id in _active_projects or db.project_has_active_run(project_id):
            raise RunConflict("该项目已有分析任务在运行，请等待完成。")
        run = db.create_run(project_id, normalized)
        _active_projects.add(project_id)

    thread = threading.Thread(
        target=_thread_main,
        args=(int(run["id"]), project_id, normalized),
        name="mvp-run-{}".format(run["id"]),
        daemon=True,
    )
    try:
        thread.start()
    except Exception as exc:
        with _active_lock:
            _active_projects.discard(project_id)
        db.update_run(
            int(run["id"]),
            status="failed",
            message="后台线程启动失败：{}".format(_short_error(exc)),
            finished_at=db.now_iso(),
        )
        raise RunStartError("后台线程启动失败：{}".format(_short_error(exc)))
    return db.get_run(int(run["id"])) or run


def _thread_main(run_id: int, project_id: int, provider_name: str) -> None:
    try:
        execute_run(run_id, project_id, provider_name)
    finally:
        with _active_lock:
            _active_projects.discard(project_id)


def _short_error(exc: Exception) -> str:
    if isinstance(exc, (PipelineError, llm.LLMError)):
        return str(exc)[:600]
    return "{}: {}".format(
        exc.__class__.__name__, parsing.normalize_ws(str(exc))[:300]
    )


def _clip(value: Any, limit: int) -> str:
    text = parsing.normalize_ws(str(value or ""))
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _cut(value: Any, limit: int) -> str:
    """Hard prefix without ellipsis, safe for quote verification."""
    return parsing.normalize_ws(str(value or ""))[:limit]


def _check_deadline(deadline: float) -> None:
    if time.monotonic() > deadline:
        raise PipelineError(
            "运行超过 {} 秒上限，已停止；已完成阶段结果保留。".format(
                config.RUN_TIMEOUT_SEC
            )
        )


def _model_name(provider: Any) -> str:
    if getattr(provider, "name", "") == "deepseek":
        return config.DEEPSEEK_MODEL
    return getattr(provider, "model", None) or "mock"


def _usage_json(
    provider: Any, started: float, notes: List[str]
) -> str:
    if provider is not None:
        usage = provider.usage_snapshot()
    else:
        usage = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
    usage["elapsed_sec"] = round(time.monotonic() - started, 1)
    usage["notes"] = list(notes)
    return json.dumps(usage, ensure_ascii=False)


def execute_run(run_id: int, project_id: int, provider_name: str) -> None:
    started = time.monotonic()
    deadline = started + config.RUN_TIMEOUT_SEC
    provider = None
    notes: List[str] = []
    current_stage = "parse"

    try:
        project = db.get_project(project_id)
        if project is None:
            raise PipelineError("项目不存在或已删除。")
        provider = llm.create_provider(provider_name)

        documents = db.list_documents(project_id)
        if len(documents) < config.MIN_PAPERS:
            raise PipelineError(
                "至少需要 {} 篇文献才能开始分析（当前 {} 篇）。".format(
                    config.MIN_PAPERS, len(documents)
                )
            )

        # -- parse ---------------------------------------------------------
        db.update_run(
            run_id,
            stage="parse",
            progress=1,
            message="开始解析 PDF（0/{}）".format(len(documents)),
        )
        total_documents = len(documents)
        for index, document in enumerate(documents):
            _check_deadline(deadline)
            current_stage = "parse"
            if document["status"] == "parsed" and db.count_pages(
                document["id"]
            ) > 0:
                continue
            progress = 1 + int(24 * index / max(1, total_documents))
            db.update_run(
                run_id,
                stage="parse",
                progress=min(progress, 24),
                message="解析 PDF（{}/{}）：{}".format(
                    index + 1, total_documents, document["filename"]
                ),
            )
            result = parsing.extract_pdf(document["storage_path"])
            ocr_used = False
            needs_ocr = (
                not result["ok"]
                or int(result.get("char_count") or 0) < config.OCR_MIN_TEXT_CHARS
            )
            if needs_ocr and parsing.ocr_available():
                db.update_run(
                    run_id,
                    stage="parse",
                    progress=min(progress, 24),
                    message="本地 OCR 识别（{}/{}）：{}".format(
                        index + 1, total_documents, document["filename"]
                    ),
                )
                ocr = parsing.ocr_pdf(document["storage_path"])
                if ocr["ok"]:
                    original_pages = result.get("pages") or []
                    original_map = {
                        int(page_no): text for page_no, text in original_pages
                    }
                    ocr_map = {
                        int(page_no): text for page_no, text in ocr["pages"]
                    }
                    page_count = max(
                        int(result.get("page_count") or 0),
                        int(ocr.get("page_count") or 0),
                        max(original_map) if original_map else 0,
                        max(ocr_map) if ocr_map else 0,
                    )
                    merged: List[Tuple[int, str]] = []
                    for page_no in range(1, page_count + 1):
                        original = original_map.get(page_no, "")
                        if len(parsing.normalize_ws(original)) >= 20:
                            merged.append((page_no, original))
                        else:
                            merged.append(
                                (page_no, ocr_map.get(page_no, original))
                            )
                    char_count = sum(
                        len(parsing.normalize_ws(text))
                        for _, text in merged
                    )
                    if char_count >= config.OCR_MIN_TEXT_CHARS:
                        result = {
                            "ok": True,
                            "pages": merged,
                            "page_count": page_count,
                            "char_count": char_count,
                            "error_code": None,
                            "error": None,
                        }
                        ocr_used = True
                    else:
                        result["error"] = (
                            (result.get("error") or "")
                            + "；OCR 后文本仍不足"
                        )
                elif not result["ok"]:
                    result["error"] = (
                        (result.get("error") or "")
                        + "；OCR 失败："
                        + (ocr.get("error") or "未知原因")
                    )
            if result["ok"]:
                db.save_pages(document["id"], result["pages"])
                db.mark_document_parsed(
                    document["id"],
                    int(result["page_count"]),
                    ocr_used=ocr_used,
                )
            else:
                db.clear_pages(document["id"])
                db.mark_document_failed(
                    document["id"],
                    result.get("error") or "解析失败",
                    int(result.get("page_count") or 0),
                )

        documents = db.list_documents(project_id)
        valid_documents = [
            document
            for document in documents
            if document["status"] == "parsed" and document["page_count"] > 0
        ]
        failed_documents = [
            document for document in documents if document["status"] != "parsed"
        ]
        if len(valid_documents) < config.MIN_PAPERS:
            failed_brief = "; ".join(
                "{}: {}".format(
                    document["filename"], document.get("error") or "解析失败"
                )
                for document in failed_documents[:5]
            )
            message = "解析成功 {} 篇，少于 {} 篇，无法继续分析。".format(
                len(valid_documents), config.MIN_PAPERS
            )
            if failed_brief:
                message += "失败示例：" + failed_brief
            raise PipelineError(message)

        db.update_run(
            run_id,
            stage="summarize",
            progress=25,
            message="解析完成：{} 篇有效文献；开始结构化".format(
                len(valid_documents)
            ),
        )
        db.clear_analysis(project_id)

        document_inputs: List[Dict[str, Any]] = []
        errors: List[Tuple[str, Exception]] = []
        for document in valid_documents:
            pages = db.get_pages(document["id"])
            text, truncated = parsing.select_text_for_llm(
                pages, config.MAX_CHARS_PER_PAPER
            )
            if not text:
                errors.append(
                    (
                        document["filename"],
                        PipelineError("没有可用于分析的文本"),
                    )
                )
                continue
            document_inputs.append(
                {
                    "id": document["id"],
                    "filename": document["filename"],
                    "title": parsing.derive_title(pages, document["filename"]),
                    "pages": pages,
                    "text": text,
                    "truncated": truncated,
                }
            )

        if not document_inputs:
            raise PipelineError(
                "没有可用于分析的文献：{}".format(
                    _short_error(errors[0][1]) if errors else "文本为空"
                )
            )

        # -- summarize (concurrency 3) ------------------------------------
        current_stage = "summarize"
        completed = 0
        total_inputs = len(document_inputs)
        with ThreadPoolExecutor(
            max_workers=max(1, config.MAX_CONCURRENCY)
        ) as executor:
            future_map = {
                executor.submit(provider.summarize, document): document
                for document in document_inputs
            }
            for future in as_completed(future_map):
                _check_deadline(deadline)
                document = future_map[future]
                try:
                    payload = future.result()
                    self_claims = payload.get("claims") or []
                    db.save_summary(
                        document["id"],
                        payload,
                        json.dumps(payload, ensure_ascii=False),
                    )
                    claim_rows: List[Dict[str, Any]] = []
                    for claim in self_claims[:3]:
                        if not isinstance(claim, dict):
                            continue
                        quote = claim.get("quote") or ""
                        if not quote:
                            continue
                        page_no, stored = parsing.locate_quote(
                            quote, document["pages"]
                        )
                        verified = page_no is not None and bool(stored)
                        claim_rows.append(
                            {
                                "page_no": page_no,
                                "quote": stored or quote,
                                "claim": claim.get("claim")
                                or stored
                                or quote,
                                "verified": verified,
                                "reason": None
                                if verified
                                else "quote_not_found",
                            }
                        )
                    db.replace_claims(document["id"], claim_rows)
                    db.save_ai_usage(
                        project_id,
                        run_id,
                        getattr(provider, "name", provider_name),
                        _model_name(provider),
                        "文献结构化",
                        document["filename"],
                        "摘要字段 + {} 条证据候选".format(len(claim_rows)),
                    )
                except Exception as exc:
                    errors.append((document["filename"], exc))
                    continue
                completed += 1
                progress = 25 + int(30 * completed / max(1, total_inputs))
                db.update_run(
                    run_id,
                    stage="summarize",
                    progress=min(progress, 55),
                    message="已结构化 {}/{} 篇".format(
                        completed, total_inputs
                    ),
                )

        if errors:
            if completed == 0:
                filename, error = errors[0]
                raise PipelineError(
                    "结构化失败（{}）：{}；没有成功的文献。".format(
                        filename, _short_error(error)
                    )
                )
            preview = "；".join(
                "{}：{}".format(name, _short_error(error))
                for name, error in errors[:3]
            )
            notes.append(
                "结构化失败 {} 篇，已跳过并继续分析其余文献：{}".format(
                    len(errors), preview
                )
            )
            db.update_run(
                run_id,
                stage="summarize",
                progress=55,
                message="已结构化 {}/{} 篇；{} 篇失败，继续".format(
                    completed, total_inputs, len(errors)
                ),
            )

        # -- verify --------------------------------------------------------
        current_stage = "verify"
        db.update_run(
            run_id,
            stage="verify",
            progress=55,
            message="开始证据校验",
        )
        claims = db.list_claims(project_id)
        page_cache: Dict[int, List[Tuple[int, str]]] = {}
        verified_count = 0
        for index, claim in enumerate(claims):
            if index % 5 == 0:
                progress = 55 + int(
                    10 * index / max(1, len(claims))
                )
                db.update_run(
                    run_id,
                    stage="verify",
                    progress=min(progress, 64),
                    message="证据校验 {}/{}".format(index, len(claims)),
                )
            document_id = int(claim["document_id"])
            if document_id not in page_cache:
                page_cache[document_id] = db.get_pages(document_id)
            page_no, stored = parsing.locate_quote(
                claim["quote"], page_cache[document_id]
            )
            if page_no is not None and stored:
                verified_count += 1
                db.update_claim_verification(
                    int(claim["id"]), page_no, True, None, stored
                )
            else:
                db.update_claim_verification(
                    int(claim["id"]), None, False, "quote_not_found"
                )
        db.update_run(
            run_id,
            stage="verify",
            progress=65,
            message="证据校验完成：{} / {} 条通过".format(
                verified_count, len(claims)
            ),
        )

        # -- gaps ----------------------------------------------------------
        current_stage = "gaps"
        db.update_run(
            run_id,
            stage="gaps",
            progress=66,
            message="开始识别研究缺口",
        )
        summaries = db.list_summaries(project_id)
        verified_claims = db.list_verified_claims(project_id)
        claims_by_document: Dict[int, List[Dict[str, Any]]] = {}
        for claim in verified_claims:
            claims_by_document.setdefault(
                int(claim["document_id"]), []
            ).append(claim)

        papers_payload: List[Dict[str, Any]] = []
        for summary in summaries:
            document_id = int(summary["document_id"])
            pages = page_cache.get(document_id)
            if pages is None:
                pages = db.get_pages(document_id)
                page_cache[document_id] = pages
            papers_payload.append(
                {
                    "paper_id": document_id,
                    "filename": summary.get("filename") or "",
                    "title": parsing.derive_title(
                        pages, summary.get("filename") or ""
                    ),
                    "summary": {
                        "language": summary.get("language") or "",
                        "research_question": _clip(
                            summary.get("research_question"), 400
                        ),
                        "method": _clip(summary.get("method"), 400),
                        "data": _clip(summary.get("data"), 400),
                        "findings": _clip(summary.get("findings"), 400),
                        "limitations": _clip(
                            summary.get("limitations"), 400
                        ),
                        "future_work": _clip(
                            summary.get("future_work"), 400
                        ),
                    },
                    "claims": [
                        {
                            "quote": _cut(claim.get("quote"), 500),
                            "claim": _clip(claim.get("claim"), 260),
                        }
                        for claim in claims_by_document.get(document_id, [])[:2]
                    ],
                }
            )

        project_context = {
            "name": project.get("name") or "",
            "direction": project.get("direction") or "",
        }
        documents_by_id = {
            int(document["id"]): document for document in valid_documents
        }

        if not verified_claims:
            notes.append(
                "没有通过原文校验的证据，未生成研究缺口；未凑数。"
            )
            saved_gaps: List[Dict[str, Any]] = []
        else:
            gap_context = {
                "project": project_context,
                "papers": papers_payload,
            }
            raw_gaps = provider.generate_gaps(gap_context)
            saved_gaps = _persist_gaps(
                run_id,
                raw_gaps,
                documents_by_id,
                page_cache,
                notes,
            )
        db.update_run(
            run_id,
            stage="gaps",
            progress=85,
            message="研究缺口：{} 条".format(len(saved_gaps)),
        )
        db.save_ai_usage(
            project_id,
            run_id,
            getattr(provider, "name", provider_name),
            _model_name(provider),
            "缺口识别",
            "{} 篇摘要 / {} 条已核验证据".format(
                len(valid_documents), len(verified_claims)
            ),
            "{} 条缺口".format(len(saved_gaps)),
        )

        # -- topics --------------------------------------------------------
        current_stage = "topics"
        db.update_run(
            run_id,
            stage="topics",
            progress=86,
            message="开始生成候选选题",
        )
        if not saved_gaps:
            notes.append("没有可用的证据缺口，未生成候选选题；未凑数。")
            saved_topics: List[Dict[str, Any]] = []
        else:
            gaps_context = []
            for gap in saved_gaps:
                gaps_context.append(
                    {
                        "id": gap["id"],
                        "type": gap["type"],
                        "title": gap["title"],
                        "description": gap["description"],
                        "evidence": [
                            {
                                "document_id": evidence["document_id"],
                                "page_no": evidence["page_no"],
                                "quote": evidence["quote"],
                            }
                            for evidence in gap["evidence"]
                        ],
                    }
                )
            topic_context = {
                "project": project_context,
                "gaps": gaps_context,
                "papers": papers_payload,
            }
            raw_topics = provider.generate_topics(topic_context)
            saved_topics = _persist_topics(
                run_id,
                raw_topics,
                saved_gaps,
                documents_by_id,
                page_cache,
                notes,
            )

        db.save_ai_usage(
            project_id,
            run_id,
            getattr(provider, "name", provider_name),
            _model_name(provider),
            "选题候选",
            "{} 条缺口".format(len(saved_gaps)),
            "{} 个候选选题".format(len(saved_topics)),
        )

        usage_text = _usage_json(provider, started, notes)
        try:
            usage = provider.usage_snapshot() if provider is not None else {}
            cost = round(
                float(usage.get("total_tokens") or 0)
                / 1_000_000.0
                * config.PRICE_PER_1M_TOKENS,
                6,
            )
            if cost > 0:
                db.add_quota_usage(cost)
        except Exception:
            logger.warning("Failed to update quota usage", exc_info=True)
        success_count = len(db.list_summaries(project_id))
        message = "分析完成：{} 篇成功结构化（有效文献 {} 篇），{} 条缺口，{} 个选题".format(
            success_count, len(valid_documents), len(saved_gaps), len(saved_topics)
        )
        db.update_run(
            run_id,
            status="completed",
            stage="done",
            progress=100,
            message=message,
            usage_json=usage_text,
            finished_at=db.now_iso(),
        )
        logger.info(
            "Run %s completed: documents=%s gaps=%s topics=%s elapsed=%.1fs",
            run_id,
            len(valid_documents),
            len(saved_gaps),
            len(saved_topics),
            time.monotonic() - started,
        )
    except Exception as exc:
        logger.exception("Run %s failed", run_id)
        try:
            latest = db.get_run(run_id)
            stage = (latest or {}).get("stage") or current_stage
            db.update_run(
                run_id,
                status="failed",
                stage=stage,
                message="分析失败：{}".format(_short_error(exc)),
                usage_json=_usage_json(provider, started, notes),
                finished_at=db.now_iso(),
            )
        except Exception:
            logger.exception("Failed to persist run %s failure", run_id)
    finally:
        if provider is not None:
            try:
                provider.close()
            except Exception:
                pass


def _valid_evidence(
    raw_evidence: Any,
    documents_by_id: Dict[int, Dict[str, Any]],
    page_cache: Dict[int, List[Tuple[int, str]]],
    seen: Optional[set] = None,
) -> List[Dict[str, Any]]:
    if isinstance(raw_evidence, dict):
        raw_evidence = [raw_evidence]
    if not isinstance(raw_evidence, list):
        return []
    valid: List[Dict[str, Any]] = []
    seen = seen if seen is not None else set()
    for item in raw_evidence:
        if not isinstance(item, dict):
            continue
        paper_id = item.get("paper_id", item.get("document_id"))
        try:
            document_id = int(paper_id)
        except (TypeError, ValueError):
            continue
        document = documents_by_id.get(document_id)
        if document is None:
            continue
        if document_id not in page_cache:
            page_cache[document_id] = db.get_pages(document_id)
        page_no, stored = parsing.locate_quote(
            item.get("quote") or "", page_cache[document_id]
        )
        if page_no is None or not stored:
            continue
        key = (document_id, stored)
        if key in seen:
            continue
        seen.add(key)
        valid.append(
            {
                "document_id": document_id,
                "filename": document["filename"],
                "page_no": page_no,
                "quote": stored,
                "verification_status": "verified",
            }
        )
    return valid


def _persist_gaps(
    run_id: int,
    raw_gaps: List[Dict[str, Any]],
    documents_by_id: Dict[int, Dict[str, Any]],
    page_cache: Dict[int, List[Tuple[int, str]]],
    notes: List[str],
) -> List[Dict[str, Any]]:
    saved: List[Dict[str, Any]] = []
    for raw in raw_gaps[:5]:
        if not isinstance(raw, dict):
            continue
        evidences = _valid_evidence(
            raw.get("evidence"), documents_by_id, page_cache
        )
        if not evidences:
            continue
        gap_id = db.save_gap(
            run_id,
            {
                "type": _clip(raw.get("type") or "方法", 20),
                "title": _clip(raw.get("title") or "未命名缺口", 220),
                "description": _clip(
                    raw.get("description") or raw.get("title") or "", 1400
                ),
                "confidence": _clip(raw.get("confidence") or "中", 10),
                "reason": _clip(raw.get("reason") or "", 900),
                "counter_evidence": _clip(
                    raw.get("counter_evidence") or "未发现", 900
                ),
                "possible_direction": _clip(
                    raw.get("possible_direction") or "", 900
                ),
                "status": "open",
            },
        )
        for evidence in evidences:
            db.save_gap_evidence(
                gap_id,
                evidence["document_id"],
                evidence["page_no"],
                evidence["quote"],
                "verified",
            )
        saved.append(
            {
                "id": gap_id,
                "type": _clip(raw.get("type") or "方法", 20),
                "title": _clip(raw.get("title") or "未命名缺口", 220),
                "description": _clip(
                    raw.get("description") or raw.get("title") or "", 1400
                ),
                "confidence": _clip(raw.get("confidence") or "中", 10),
                "reason": _clip(raw.get("reason") or "", 900),
                "counter_evidence": _clip(
                    raw.get("counter_evidence") or "未发现", 900
                ),
                "possible_direction": _clip(
                    raw.get("possible_direction") or "", 900
                ),
                "status": "open",
                "evidence": evidences,
            }
        )

    if len(saved) < 3:
        if raw_gaps and not saved:
            notes.append(
                "候选缺口均未通过原文证据校验，已全部剔除；未凑数。"
            )
        else:
            dropped = max(0, len(raw_gaps) - len(saved))
            notes.append(
                "有效证据不足：仅保留 {} 条可通过原文校验的缺口"
                "（目标 3–5 条，剔除 {} 条）；未凑数。".format(
                    len(saved), dropped
                )
            )
    return saved


def _persist_topics(
    run_id: int,
    raw_topics: List[Dict[str, Any]],
    saved_gaps: List[Dict[str, Any]],
    documents_by_id: Dict[int, Dict[str, Any]],
    page_cache: Dict[int, List[Tuple[int, str]]],
    notes: List[str],
) -> List[Dict[str, Any]]:
    gaps_by_id = {int(gap["id"]): gap for gap in saved_gaps}
    saved: List[Dict[str, Any]] = []
    for raw in raw_topics[:5]:
        if not isinstance(raw, dict):
            continue
        try:
            gap_id = int(raw.get("gap_id"))
        except (TypeError, ValueError):
            continue
        gap = gaps_by_id.get(gap_id)
        if gap is None:
            continue
        evidences = _valid_evidence(
            raw.get("evidence"), documents_by_id, page_cache
        )
        if not evidences:
            # A topic that addresses a verified gap may use that gap's
            # verified evidence when the model omitted or hallucinated its own.
            evidences = [dict(item) for item in gap["evidence"]]
        if not evidences:
            continue
        title = _clip(raw.get("title") or "未命名选题", 260)
        topic_id = db.save_topic(
            run_id,
            {
                "title": title,
                "gap_id": gap_id,
                "research_question": _clip(
                    raw.get("research_question") or "", 1400
                ),
                "methods": _clip(raw.get("methods") or "", 1100),
                "data_sources": _clip(
                    raw.get("data_sources") or "", 1100
                ),
                "innovation": _clip(raw.get("innovation") or "", 1100),
                "feasibility": _clip(raw.get("feasibility") or "", 1100),
                "risks": _clip(raw.get("risks") or "", 1100),
                "confidence": _clip(raw.get("confidence") or "中", 10),
                "status": "candidate",
            },
        )
        for evidence in evidences:
            db.save_topic_evidence(
                topic_id,
                evidence["document_id"],
                evidence["page_no"],
                evidence["quote"],
                "verified",
            )
        saved.append(
            {
                "id": topic_id,
                "title": title,
                "gap_id": gap_id,
                "gap_title": gap["title"],
                "research_question": _clip(
                    raw.get("research_question") or "", 1400
                ),
                "methods": _clip(raw.get("methods") or "", 1100),
                "data_sources": _clip(
                    raw.get("data_sources") or "", 1100
                ),
                "innovation": _clip(raw.get("innovation") or "", 1100),
                "feasibility": _clip(raw.get("feasibility") or "", 1100),
                "risks": _clip(raw.get("risks") or "", 1100),
                "confidence": _clip(raw.get("confidence") or "中", 10),
                "status": "candidate",
                "evidence": evidences,
            }
        )

    if len(saved) < 3:
        if raw_topics and not saved:
            notes.append(
                "候选选题均未关联有效缺口或通过校验的证据，已全部剔除；未凑数。"
            )
        else:
            notes.append(
                "证据或缺口不足：仅生成 {} 个选题（目标 3–5 个）；未凑数。".format(
                    len(saved)
                )
            )
    return saved
