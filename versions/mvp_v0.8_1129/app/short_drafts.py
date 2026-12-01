"""RED-05 conditional short drafts.

The feature is disabled by default and must be enabled explicitly with
SHORT_DRAFT_ENABLED=true.  Drafts are deliberately short (<=200 chars per
section), are labelled as AI drafts in the UI, and must be rewritten by the
user.  This module only produces writing prompts / suggestions, never full
chapters or paper text.
"""

from typing import Any, Dict, List


MAX_CHARS = 200


def _clip(text: Any, limit: int = MAX_CHARS) -> str:
    value = str(text or "").strip()
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 1)].rstrip() + "…"


def generate(topic: Dict[str, Any]) -> List[Dict[str, Any]]:
    gap = _clip(topic.get("gap_title") or "研究缺口", 80)
    rq = _clip(topic.get("research_question") or "你的研究问题", 100)
    methods = _clip(topic.get("methods") or "方法", 90)
    data = _clip(topic.get("data_sources") or "数据来源", 70)
    risks = _clip(topic.get("risks") or "数据、时间、伦理与技术风险", 70)
    evidence = topic.get("evidence") or []
    paper = "输入文献"
    if evidence:
        paper = _clip(evidence[0].get("filename") or "输入文献", 50)
    drafts = [
        "可从缺口「{}」切入：说明它为何重要，并用 {} 的原文证据支撑；背景控制在 1–2 段。".format(
            gap, paper
        ),
        "综述可按「问题—方法—证据」三条线组织；每条列 1–2 篇代表文献，并标注其局限。",
        "可把 RQ 写成：{}。假设请用自己的话改写，并说明它与缺口的对应关系。".format(rq),
        "研究内容建议聚焦 2–3 项可验证工作，并明确本次不做什么；不要把整篇论文都写进来。",
        "方法可参考：{}；数据：{}；先做小样本预实验，再确认可行性。".format(methods, data),
        "可能的创新方向：把缺口级证据链与跨语言对齐结合；请自行判断是否成立，不要直接采用。",
        "风险：{}；缓解：先做 10 篇预实验，并请导师抽查证据与引用。".format(risks),
        "进度建议 8 周：文献 2 周、流程 2 周、案例 2 周、分析与写作 2 周；按周检查。",
        "参考文献先列 4–6 篇核心文献；格式按 GB/T 7714 / APA 7，逐条与证据卡对应。",
    ]
    return [
        {"index": index, "text": _clip(text, MAX_CHARS), "length": len(_clip(text, MAX_CHARS))}
        for index, text in enumerate(drafts)
    ]
