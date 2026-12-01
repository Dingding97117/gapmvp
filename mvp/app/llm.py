"""LLM providers: deterministic Mock plus an OpenAI-compatible client.

The Mock provider derives every summary field, claim, gap and topic from the
actual page text supplied by the pipeline.  It is a chain/UI validator, not a
quality benchmark.  DeepSeek and user-defined models share
``OpenAICompatProvider``; keys are read from the environment or local 0600
files, and prompts / full texts are never logged.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional

import httpx

from . import config, model_config, parsing, prompts


logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """User-facing LLM failure."""


class LLMConfigError(LLMError):
    """Configuration / authentication failure; do not retry."""


class _RetryableError(Exception):
    pass


def _truncate(value: Any, limit: int) -> str:
    text = parsing.normalize_ws(str(value or ""))
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _quote_prefix(value: Any, limit: int) -> str:
    """Prefix without ellipsis; the result remains a real source substring."""
    return parsing.normalize_ws(str(value or ""))[:limit]


class MockProvider:
    name = "mock"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._usage = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }

    def usage_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._usage)

    def _count_call(self) -> None:
        with self._lock:
            self._usage["calls"] += 1

    def close(self) -> None:
        return None

    # -- summarisation -----------------------------------------------------
    def summarize(self, document: Dict[str, Any]) -> Dict[str, Any]:
        self._count_call()
        pages = document.get("pages") or []
        return parsing.mock_summary(pages, document.get("filename") or "")

    # -- gaps --------------------------------------------------------------
    def generate_gaps(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        self._count_call()
        claims: List[Dict[str, Any]] = []
        by_paper: Dict[int, List[Dict[str, Any]]] = {}
        for paper in context.get("papers") or []:
            paper_id = paper.get("paper_id")
            title = paper.get("title") or paper.get("filename") or "未命名文献"
            try:
                paper_id_int = int(paper_id)
            except (TypeError, ValueError):
                continue
            for claim in paper.get("claims") or []:
                quote = _quote_prefix(claim.get("quote"), 450)
                if not quote:
                    continue
                by_paper.setdefault(paper_id_int, []).append(
                    {
                        "paper_id": paper_id_int,
                        "title": title,
                        "quote": quote,
                        "claim": _truncate(claim.get("claim") or quote, 240),
                    }
                )
        for paper_id in sorted(by_paper):
            if by_paper[paper_id]:
                claims.append(by_paper[paper_id][0])
        for paper_id in sorted(by_paper):
            if len(by_paper[paper_id]) > 1:
                claims.append(by_paper[paper_id][1])
        selected = self._select_claims(claims, limit=5)
        gaps: List[Dict[str, Any]] = []
        for index, item in enumerate(selected):
            gap_type = prompts.GAP_TYPES[index % len(prompts.GAP_TYPES)]
            focus = _truncate(item["claim"] or item["quote"], 90)
            description = self._gap_description(gap_type, item, focus)
            gaps.append(
                {
                    "type": gap_type,
                    "title": _truncate("{}缺口：{}".format(gap_type, focus), 180),
                    "description": description,
                    "confidence": "中",
                    "reason": (
                        "Mock Provider 基于已核验原文证据与结构化摘要按规则生成；"
                        "用于验证证据链与界面，不代表真实研究判断。"
                    ),
                    "counter_evidence": "未发现直接反证；该判断仅基于输入文献。",
                    "possible_direction": self._direction(gap_type),
                    "evidence": [
                        {"paper_id": item["paper_id"], "quote": item["quote"]}
                    ],
                }
            )
        return gaps

    @staticmethod
    def _select_claims(
        claims: List[Dict[str, Any]], limit: int
    ) -> List[Dict[str, Any]]:
        selected: List[Dict[str, Any]] = []
        seen = set()
        used_papers = set()
        for item in claims:
            key = (item["paper_id"], item["quote"])
            if key in seen or item["paper_id"] in used_papers:
                continue
            seen.add(key)
            used_papers.add(item["paper_id"])
            selected.append(item)
            if len(selected) >= limit:
                return selected
        for item in claims:
            key = (item["paper_id"], item["quote"])
            if key in seen:
                continue
            seen.add(key)
            selected.append(item)
            if len(selected) >= limit:
                break
        return selected

    @staticmethod
    def _gap_description(
        gap_type: str, item: Dict[str, Any], focus: str
    ) -> str:
        templates = {
            "方法": (
                "已核验证据显示：{quote}。现有方法在该证据覆盖的情境下仍有改进空间，"
                "但需要与更多强基线及消融实验对照，才能确认缺口边界。"
            ),
            "数据": (
                "已核验证据指出：{quote}。相关数据覆盖、样本代表性与评测协议仍需扩展，"
                "可考虑构建新的数据集或进行跨数据集验证。"
            ),
            "理论": (
                "已核验证据表明：{quote}。现有解释机制尚未充分阐明变量之间的关系，"
                "需要可检验的理论模型与实证检验。"
            ),
            "情境": (
                "已核验证据显示：{quote}。该结论主要来自特定情境，跨情境的外推能力"
                "与调节因素仍缺少系统研究。"
            ),
            "结论冲突": (
                "已核验证据提到：{quote}。与既有结论可能存在张力，需要通过系统综述、"
                "元分析或预注册复制研究澄清一致性。"
            ),
            "可复现": (
                "已核验证据指出：{quote}。代码、数据与实验条件的开放程度不足，"
                "复现与泛化验证仍是空白。"
            ),
        }
        template = templates.get(gap_type, templates["方法"])
        return _truncate(
            template.format(quote=_truncate(item["quote"], 220)), 1200
        )

    @staticmethod
    def _direction(gap_type: str) -> str:
        directions = {
            "方法": "设计对照实验与消融研究，比较现有方法与新方法在不同条件下的稳健性。",
            "数据": "构建覆盖不足情境的数据集，制定标注规范，并做跨数据集基准测试。",
            "理论": "提出机制假设，结合实证数据或仿真进行检验。",
            "情境": "开展跨情境复制研究，检验情境变量的调节效应。",
            "结论冲突": "先做系统综述与元分析，再以统一协议开展重复实验。",
            "可复现": "采用预注册、开放代码与数据、多环境稳健性检验。",
        }
        return directions.get(gap_type, directions["方法"])

    # -- topics ------------------------------------------------------------
    def generate_topics(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        self._count_call()
        summaries = {
            int(paper["paper_id"]): paper
            for paper in context.get("papers") or []
            if str(paper.get("paper_id", "")).isdigit()
        }
        topics: List[Dict[str, Any]] = []
        for gap in (context.get("gaps") or [])[:5]:
            gap_id = gap.get("id")
            if not isinstance(gap_id, int):
                continue
            evidences: List[Dict[str, Any]] = []
            for evidence in gap.get("evidence") or []:
                document_id = evidence.get("document_id", evidence.get("paper_id"))
                try:
                    document_id_int = int(document_id)
                except (TypeError, ValueError):
                    continue
                quote = _quote_prefix(evidence.get("quote"), 450)
                if quote:
                    evidences.append(
                        {"paper_id": document_id_int, "quote": quote}
                    )
            if not evidences:
                continue
            gap_type = gap.get("type") or "方法"
            gap_title = _truncate(gap.get("title") or "研究空白", 120)
            data_fields: List[str] = []
            for evidence in evidences:
                paper = summaries.get(int(evidence["paper_id"]))
                if not paper:
                    continue
                data_value = (paper.get("summary") or {}).get("data") or ""
                if data_value and not data_value.startswith("未报告"):
                    data_value = _truncate(data_value, 120)
                    if data_value not in data_fields:
                        data_fields.append(data_value)
            data_sources = "；".join(data_fields[:3]) or (
                "建议使用公开数据集，并在研究设计中说明样本、采集与预处理流程。"
            )
            topics.append(
                {
                    "title": _truncate("面向{}空白的实证研究：{}".format(gap_type, gap_title), 220),
                    "gap_id": gap_id,
                    "research_question": (
                        "在给定研究方向下，如何针对“{}”设计可检验、可复现的研究，"
                        "并与现有方法进行对照？".format(gap_title)
                    ),
                    "methods": self._topic_methods(gap_type),
                    "data_sources": data_sources,
                    "innovation": (
                        "将已核验证据所指出的空白转化为可检验的研究问题，"
                        "明确对照基线、评价指标与证据链。"
                    ),
                    "feasibility": (
                        "中：可在硕士论文周期内以公开数据和受控实验完成；"
                        "需要预留数据整理、复核与写作时间。"
                    ),
                    "risks": (
                        "证据覆盖与样本代表性有限；外部效度、测量误差与实现差异"
                        "可能影响结论，需要预注册与敏感性分析。"
                    ),
                    "confidence": "中",
                    "evidence": evidences,
                }
            )
        return topics

    @staticmethod
    def _topic_methods(gap_type: str) -> str:
        methods = {
            "方法": "对照实验（至少 2 个强基线）+ 消融实验 + 统计显著性检验。",
            "数据": "构建或整理数据集 + 标注一致性检验 + 跨数据集基准测试。",
            "理论": "机制建模 + 可检验假设 + 实证或仿真验证。",
            "情境": "跨情境复制研究 + 情境变量调节效应分析。",
            "结论冲突": "系统综述与元分析 + 预注册的重复实验。",
            "可复现": "预注册复制研究 + 开放代码与数据 + 多环境稳健性检验。",
        }
        return methods.get(gap_type, methods["方法"])


class OpenAICompatProvider:
    """OpenAI-compatible chat-completions provider.

    DeepSeek and user-defined endpoints share the same client; only the
    endpoint, model and display label differ.  The key stays in memory.
    """

    name = "custom"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        name: str = "custom",
        label: str = "自定义模型",
    ) -> None:
        self.name = name
        self.label = label or "自定义模型"
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "").strip().rstrip("/")
        self.model = (model or "").strip()
        if not self.api_key:
            raise LLMConfigError(
                "未配置 {} 的 API Key。".format(self.label)
            )
        if not self.base_url or not self.model:
            raise LLMConfigError(
                "{} 的 Base URL 或模型名未配置。".format(self.label)
            )
        self._lock = threading.Lock()
        self._usage = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self._client = httpx.Client(
            timeout=httpx.Timeout(120.0, connect=15.0),
            headers={
                "Authorization": "Bearer {}".format(self.api_key),
                "Content-Type": "application/json",
            },
        )

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass

    def usage_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._usage)

    def _record_usage(self, usage: Dict[str, Any]) -> None:
        with self._lock:
            self._usage["calls"] += 1
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                try:
                    self._usage[key] += int(usage.get(key) or 0)
                except (TypeError, ValueError):
                    pass

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        message = ""
        try:
            data = response.json()
            if isinstance(data, dict):
                error = data.get("error")
                if isinstance(error, dict):
                    message = str(error.get("message") or "")
                elif error:
                    message = str(error)
        except ValueError:
            message = ""
        if not message:
            message = response.reason_phrase or ""
        return parsing.normalize_ws(message)[:200]

    def _chat(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 1200,
        temperature: float = 0.2,
    ) -> str:
        url = "{}/chat/completions".format(self.base_url)
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
            "response_format": {"type": "json_object"},
        }
        last_error = "未知错误"
        for attempt in range(3):
            try:
                response = self._client.post(url, json=payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = "{}: {}".format(exc.__class__.__name__, str(exc)[:160])
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                break

            if response.status_code in (401, 403):
                raise LLMConfigError(
                    "{} API Key 无效或没有权限，请检查模型设置。".format(self.label)
                )
            if response.status_code == 402:
                raise LLMError("{} 账户余额不足或计费受限。".format(self.label))
            if response.status_code == 429 or response.status_code >= 500:
                last_error = "HTTP {}: {}".format(
                    response.status_code, self._error_message(response)
                )
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            if response.status_code >= 400:
                raise LLMError(
                    "{} 请求被拒绝（HTTP {}）：{}".format(
                        self.label,
                        response.status_code,
                        self._error_message(response),
                    )
                )

            try:
                data = response.json()
            except ValueError:
                last_error = "响应不是合法 JSON"
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                break

            try:
                choice = data["choices"][0]
                content = choice["message"]["content"]
                finish_reason = choice.get("finish_reason") or "unknown"
            except (KeyError, IndexError, TypeError):
                content = None
                finish_reason = "unknown"
            if not content:
                last_error = (
                    "模型返回空内容（finish_reason={}；"
                    "可能是 reasoning 占满 max_tokens）".format(finish_reason)
                )
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                break

            usage = data.get("usage") if isinstance(data, dict) else None
            self._record_usage(usage if isinstance(usage, dict) else {})
            return str(content)

        raise LLMError(
            "{} 请求失败（已重试 2 次）：{}".format(self.label, last_error[:300])
        )

    def _request_json(
        self,
        messages: List[Dict[str, str]],
        validator: Any,
        stage: str,
        max_tokens: int,
    ) -> Any:
        content = self._chat(messages, max_tokens=max_tokens, temperature=0.2)
        try:
            payload = prompts.parse_json_response(content)
            return validator(payload)
        except (prompts.JSONPayloadError, ValueError) as first_error:
            repair_messages = list(messages)
            repair_messages.append(
                {"role": "assistant", "content": content[:8000]}
            )
            repair_messages.append(
                {
                    "role": "user",
                    "content": prompts.REPAIR_INSTRUCTION.format(
                        error=str(first_error)[:300]
                    ),
                }
            )
            repaired = self._chat(
                repair_messages, max_tokens=max_tokens, temperature=0.0
            )
            try:
                payload = prompts.parse_json_response(repaired)
                return validator(payload)
            except (prompts.JSONPayloadError, ValueError) as second_error:
                raise LLMError(
                    "{} JSON 解析失败（已尝试修复）：{}".format(
                        stage, str(second_error)[:300]
                    )
                )

    # -- provider interface ------------------------------------------------
    def summarize(self, document: Dict[str, Any]) -> Dict[str, Any]:
        messages = [
            {"role": "system", "content": prompts.SUMMARY_SYSTEM},
            {"role": "user", "content": prompts.build_summary_prompt(document)},
        ]
        # Reasoning models count hidden reasoning tokens against max_tokens;
        # a low cap can leave an empty content field.  Keep a generous cap.
        result = self._request_json(
            messages,
            prompts.validate_summary_payload,
            "文献结构化",
            max_tokens=12000,
        )
        logger.info(
            "%s summarized document_id=%s title=%s",
            self.label,
            document.get("id"),
            _truncate(document.get("title") or document.get("filename"), 80),
        )
        return result

    def generate_gaps(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        messages = [
            {"role": "system", "content": prompts.GAPS_SYSTEM},
            {"role": "user", "content": prompts.build_gaps_prompt(context)},
        ]
        return self._request_json(
            messages,
            prompts.validate_gaps_payload,
            "研究缺口",
            max_tokens=12000,
        )

    def generate_topics(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        messages = [
            {"role": "system", "content": prompts.TOPICS_SYSTEM},
            {"role": "user", "content": prompts.build_topics_prompt(context)},
        ]
        return self._request_json(
            messages,
            prompts.validate_topics_payload,
            "候选选题",
            max_tokens=12000,
        )


class DeepSeekProvider(OpenAICompatProvider):
    name = "deepseek"

    def __init__(self) -> None:
        super().__init__(
            config.DEEPSEEK_API_KEY,
            config.DEEPSEEK_BASE_URL,
            config.DEEPSEEK_MODEL,
            name="deepseek",
            label="DeepSeek",
        )


def create_provider(name: str):
    normalized = (name or "mock").strip().lower()
    if normalized == "mock":
        return MockProvider()
    if normalized == "deepseek":
        return DeepSeekProvider()
    if normalized in ("custom", "openai"):
        saved = model_config.load()
        return OpenAICompatProvider(
            saved.get("api_key") or "",
            saved.get("base_url") or "",
            saved.get("model") or "",
            name="custom",
            label=saved.get("label") or "自定义模型",
        )
    raise LLMConfigError("不支持的 Provider：{}".format(name))
