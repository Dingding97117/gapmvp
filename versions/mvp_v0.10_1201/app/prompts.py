"""Prompt templates and JSON payload validation.

Prompts forbid page numbers and demand verbatim quotes.  The pipeline still
re-verifies every quote against page text; validation here only guarantees the
shape needed to attempt that verification.
"""

import json
import re
from typing import Any, Dict, List, Optional


SUMMARY_FIELDS = (
    "language",
    "research_question",
    "method",
    "data",
    "findings",
    "limitations",
    "future_work",
)

GAP_TYPES = ("方法", "数据", "理论", "情境", "结论冲突", "可复现")

_GAP_TYPE_ALIASES = {
    "method": "方法",
    "methods": "方法",
    "方法论": "方法",
    "data": "数据",
    "sample": "数据",
    "数据/样本": "数据",
    "theory": "理论",
    "mechanism": "理论",
    "理论/机制": "理论",
    "context": "情境",
    "application": "情境",
    "情境/应用": "情境",
    "conflict": "结论冲突",
    "contradiction": "结论冲突",
    "reproducibility": "可复现",
    "replication": "可复现",
    "可复现/泛化": "可复现",
}


class JSONPayloadError(ValueError):
    """Raised when a provider response cannot be shaped into valid JSON data."""


SUMMARY_SYSTEM = """你是严谨的学术文献结构化助手。只输出一个 JSON 对象，不要 Markdown 代码块，不要解释。
字段要求：
- language: en / zh / other；
- research_question, method, data, findings, limitations, future_work：用中文概括，英文术语保留原文；原文未报告时写“未报告”，不得编造；
- claims：1-3 条。每条含 quote 与 claim：
  - quote 必须是用户提供文本中逐字连续出现的片段（保留原文标点与词序），不得改写、不得拼接、不得添加省略号，不得包含页码；
  - claim 用一句中文说明该片段支持的主张。
硬性规则：只能依据用户提供的文本；不得引用外部文献；不得虚构作者、年份、数据或结论。
输出示例：{"language":"en","research_question":"...","method":"...","data":"...","findings":"...","limitations":"...","future_work":"...","claims":[{"quote":"...","claim":"..."}]}"""

GAPS_SYSTEM = """你是研究缺口分析助手。只输出一个 JSON 对象，格式为 {"gaps":[...]}，不要 Markdown 代码块，不要解释。
每条 gap 字段：
- type: 方法 / 数据 / 理论 / 情境 / 结论冲突 / 可复现；
- title: 简短缺口标题；
- description: 缺口描述；
- confidence: 高 / 中 / 低；
- reason: 判定理由；
- counter_evidence: 输入中可能存在的反证或冲突；没有则写“未发现”；
- possible_direction: 可能的研究方向；
- evidence: 数组，每项 {"paper_id": 输入中的整数 ID, "quote": 该论文中逐字连续出现的原文片段}。
硬性规则：
1. 只能使用输入 JSON 中出现的 paper_id 和 quote；quote 必须从该论文的已核验 claims.quote 中逐字复制；
2. 不得改写 quote、不得写页码、不得编造文献；
3. 每条缺口至少 1 条证据；没有证据就不要输出该缺口；
4. 识别 3-5 条缺口；证据不足时如实少输出，不得凑数或重复同一证据。"""

TOPICS_SYSTEM = """你是研究选题设计助手。只输出一个 JSON 对象，格式为 {"topics":[...]}，不要 Markdown 代码块，不要解释。
每个 topic 字段：
- title: 可直接作为开题题目的选题名称；
- gap_id: 输入 gaps 中的整数 ID；
- research_question: 研究问题（1-3 条，可合并在字符串中）；
- methods: 研究方法建议；
- data_sources: 数据来源建议；
- innovation: 创新性；
- feasibility: 可行性；
- risks: 风险提示；
- confidence: 高 / 中 / 低；
- evidence: 数组，每项 {"paper_id": 整数 ID, "quote": 逐字原文片段}，至少 1 条。
硬性规则：
1. 每个选题必须关联一个给定 gap_id，并引用该缺口证据或已核验 claims 中的原文；
2. quote 必须逐字复制，不得改写、不得写页码、不得编造；
3. 生成 3-5 个选题；证据不足时如实少输出，不得凑数。"""

REPAIR_INSTRUCTION = (
    "你上一次的输出不是合法 JSON，或缺少必需字段。错误：{error}\n"
    "请只输出一个合法 JSON 对象，不要 Markdown 代码块，不要解释；"
    "补齐必需字段，并确保所有 quote 都逐字来自输入文本。"
)


def _as_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)):
        parts = [_as_text(item) for item in value]
        return "；".join(part for part in parts if part)
    if isinstance(value, dict):
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            return default
    return str(value).strip()


def _truncate(value: str, limit: int) -> str:
    value = value or ""
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


def normalize_language(value: Any) -> str:
    text = _as_text(value).lower()
    if text in ("zh", "cn", "chinese", "中文", "汉语"):
        return "zh"
    if text in ("en", "english", "英文", "英语"):
        return "en"
    if text:
        return "other"
    return "other"


def _normalize_gap_type(value: Any) -> str:
    text = _as_text(value)
    if text in GAP_TYPES:
        return text
    lowered = text.lower()
    if lowered in _GAP_TYPE_ALIASES:
        return _GAP_TYPE_ALIASES[lowered]
    for key, mapped in _GAP_TYPE_ALIASES.items():
        if key and key in lowered:
            return mapped
    return "方法"


def parse_json_response(content: str) -> Any:
    """Parse the first JSON value in a model response."""
    if not content or not content.strip():
        raise JSONPayloadError("模型返回空内容")
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[A-Za-z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    if start < 0:
        raise JSONPayloadError("模型返回中未找到 JSON 对象")
    try:
        value, _end = json.JSONDecoder().raw_decode(text[start:])
    except ValueError as exc:
        raise JSONPayloadError("JSON 解析失败：{}".format(exc))
    if not isinstance(value, dict):
        raise JSONPayloadError("JSON 顶层必须是对象")
    return value


def validate_summary_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise JSONPayloadError("摘要 JSON 顶层必须是对象")

    source = payload
    nested = payload.get("summary")
    if isinstance(nested, dict):
        source = dict(nested)
        if "claims" not in source and "claims" in payload:
            source["claims"] = payload["claims"]

    summary: Dict[str, Any] = {}
    for field in SUMMARY_FIELDS:
        value = _as_text(source.get(field), "未报告")
        summary[field] = _truncate(value or "未报告", 1000)
    summary["language"] = normalize_language(source.get("language"))

    raw_claims = source.get("claims")
    if raw_claims is None and isinstance(payload.get("claims"), list):
        raw_claims = payload.get("claims")
    if not isinstance(raw_claims, list):
        raise JSONPayloadError("摘要 JSON 缺少 claims 数组")

    claims: List[Dict[str, str]] = []
    for item in raw_claims:
        if not isinstance(item, dict):
            continue
        quote = _as_text(item.get("quote") or item.get("evidence") or "")
        claim = _as_text(item.get("claim") or item.get("statement") or "")
        if not quote:
            continue
        if len(quote) > 1000:
            quote = quote[:1000]
        if not claim:
            claim = quote
        claims.append({"quote": quote, "claim": _truncate(claim, 500)})
        if len(claims) >= 3:
            break
    if not claims:
        raise JSONPayloadError("摘要 JSON 缺少可用 claims（至少 1 条原文证据）")
    summary["claims"] = claims
    return summary


def _normalize_evidence(raw: Any) -> List[Dict[str, Any]]:
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    evidences: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        paper_id = item.get("paper_id", item.get("document_id", item.get("paper")))
        try:
            paper_id_int = int(paper_id)
        except (TypeError, ValueError):
            continue
        quote = _as_text(item.get("quote") or item.get("evidence") or "")
        if not quote:
            continue
        evidences.append(
            {
                "paper_id": paper_id_int,
                "quote": quote[:1000],
            }
        )
    return evidences


def validate_gaps_payload(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        raw_gaps = payload
    elif isinstance(payload, dict):
        raw_gaps = (
            payload.get("gaps")
            or payload.get("research_gaps")
            or payload.get("items")
        )
    else:
        raise JSONPayloadError("缺口 JSON 必须是对象或数组")
    if not isinstance(raw_gaps, list):
        raise JSONPayloadError("缺口 JSON 缺少 gaps 数组")

    gaps: List[Dict[str, Any]] = []
    for item in raw_gaps:
        if not isinstance(item, dict):
            continue
        description = _as_text(item.get("description") or item.get("gap"))
        title = _as_text(item.get("title") or item.get("name"))
        if not title and description:
            title = _truncate(description, 60)
        if not title and not description:
            continue
        confidence = _as_text(item.get("confidence") or "中")
        if confidence not in ("高", "中", "低"):
            confidence = "中"
        gap = {
            "type": _normalize_gap_type(item.get("type")),
            "title": _truncate(title or "未命名缺口", 200),
            "description": _truncate(description or title, 1200),
            "confidence": confidence,
            "reason": _truncate(_as_text(item.get("reason") or item.get("confidence_reason")), 800),
            "counter_evidence": _truncate(
                _as_text(item.get("counter_evidence") or "未发现"), 800
            ),
            "possible_direction": _truncate(
                _as_text(item.get("possible_direction") or item.get("direction")), 800
            ),
            "evidence": _normalize_evidence(
                item.get("evidence") or item.get("evidences") or item.get("citations")
            ),
        }
        gaps.append(gap)
    return gaps


def _normalize_gap_id(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = _as_text(value)
    match = re.search(r"\d+", text)
    if not match:
        return None
    try:
        return int(match.group(0))
    except ValueError:
        return None


def validate_topics_payload(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        raw_topics = payload
    elif isinstance(payload, dict):
        raw_topics = (
            payload.get("topics")
            or payload.get("candidate_topics")
            or payload.get("items")
        )
    else:
        raise JSONPayloadError("选题 JSON 必须是对象或数组")
    if not isinstance(raw_topics, list):
        raise JSONPayloadError("选题 JSON 缺少 topics 数组")

    topics: List[Dict[str, Any]] = []
    for item in raw_topics:
        if not isinstance(item, dict):
            continue
        title = _as_text(item.get("title") or item.get("topic"))
        gap_id = _normalize_gap_id(item.get("gap_id") or item.get("gap"))
        if not title or gap_id is None:
            continue
        confidence = _as_text(item.get("confidence") or "中")
        if confidence not in ("高", "中", "低"):
            confidence = "中"
        topic = {
            "title": _truncate(title, 240),
            "gap_id": gap_id,
            "research_question": _truncate(
                _as_text(item.get("research_question") or item.get("research_questions")),
                1200,
            ),
            "methods": _truncate(
                _as_text(item.get("methods") or item.get("method")), 1000
            ),
            "data_sources": _truncate(
                _as_text(item.get("data_sources") or item.get("data")), 1000
            ),
            "innovation": _truncate(_as_text(item.get("innovation")), 1000),
            "feasibility": _truncate(_as_text(item.get("feasibility")), 1000),
            "risks": _truncate(_as_text(item.get("risks") or item.get("risk")), 1000),
            "confidence": confidence,
            "evidence": _normalize_evidence(
                item.get("evidence") or item.get("evidences") or item.get("citations")
            ),
        }
        topics.append(topic)
    return topics


def build_summary_prompt(document: Dict[str, Any]) -> str:
    truncated_note = ""
    if document.get("truncated"):
        truncated_note = "\n注意：输入文本已按上限截断，仅依据以下文本抽取。"
    return (
        "论文标题（供参考，不要作为 quote）：{title}\n"
        "文档 ID：{document_id}\n"
        "请分析以下论文文本：{truncated}\n\n{text}"
    ).format(
        title=document.get("title") or document.get("filename") or "未命名",
        document_id=document.get("id"),
        truncated=truncated_note,
        text=document.get("text") or "",
    )


def build_gaps_prompt(context: Dict[str, Any]) -> str:
    return (
        "项目：{name}\n研究方向：{direction}\n\n"
        "以下是输入文献的结构化摘要与已核验证据（JSON）。"
        "请基于这些内容识别研究缺口，并只输出 JSON 对象 {{\"gaps\":[...]}}。\n\n{payload}"
    ).format(
        name=(context.get("project") or {}).get("name") or "未命名项目",
        direction=(context.get("project") or {}).get("direction") or "未指定",
        payload=json.dumps(context, ensure_ascii=False),
    )


def build_topics_prompt(context: Dict[str, Any]) -> str:
    return (
        "项目：{name}\n研究方向：{direction}\n\n"
        "以下是研究缺口、文献摘要与已核验证据（JSON）。"
        "请生成候选选题，并只输出 JSON 对象 {{\"topics\":[...]}}。\n\n{payload}"
    ).format(
        name=(context.get("project") or {}).get("name") or "未命名项目",
        direction=(context.get("project") or {}).get("direction") or "未指定",
        payload=json.dumps(context, ensure_ascii=False),
    )
