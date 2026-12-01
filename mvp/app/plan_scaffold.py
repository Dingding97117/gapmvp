"""RED-05 compliant research-plan scaffolds.

This module builds writing scaffolds only: questions the user must answer,
suggested section structure, verified evidence pointers, a suggested word
range and a self-check list.  It never generates plan paragraphs or
ready-to-paste prose, and it does not make research judgements for the user.
"""

from typing import Any, Dict, Iterable, List, Sequence, Set, Tuple


MAX_TOPIC_CHARS = 200
MAX_QUOTE_CHARS = 600

SCAFFOLD_NOTE = (
    "写作脚手架只提供要回答的问题、建议结构、段落安排、可引用证据、"
    "建议字数区间与自查项，不生成正文；请用你自己的话完成，"
    "并逐条核对引用原文。"
)

SECTION_TITLES = [
    "研究背景与问题",
    "文献综述要点",
    "研究问题与假设",
    "研究内容与目标",
    "研究方法与技术路线",
    "可能的创新方向",
    "可行性与风险",
    "进度安排",
    "参考文献",
]

# Kept in the same order as PLAN_SECTIONS in main.py.
SECTION_GUIDES: List[Dict[str, Any]] = [
    {
        "goal": "说明该缺口为何值得研究，并把选题收敛为一个可回答的研究问题。",
        "questions": [
            "这个缺口在理论或现实中的重要性是什么？",
            "这个缺口影响谁、在什么场景下出现？",
            "你的研究问题能否用一句话说清？",
            "现有研究最薄弱的一环在哪里？",
            "已有研究在哪些情境下成立、哪些情境下不成立？",
            "如果研究成功，最直接的贡献是什么？",
            "本次研究不做什么（边界）？",
        ],
        "structure": [
            "现实 / 理论背景，落到具体问题",
            "已有研究做到了什么、还缺什么（引 2–3 条证据）",
            "你的研究问题与目标（各 1 句）",
            "研究意义与边界",
        ],
        "paragraphs": [
            "第 1 段：用 2–3 句交代现实或理论背景，落到具体问题。",
            "第 2 段：用 2–3 条证据说明已有研究做到哪、缺什么。",
            "第 3 段：给出研究问题与目标各 1 句，点明与缺口的关系。",
            "第 4 段：说明研究意义、适用边界与不做什么。",
        ],
        "word_range": "400–600 字",
        "checklist": [
            "每个判断都有证据，或明确标注为你的推断",
            "研究问题具体、可检验，不是口号",
            "没有把 AI 候选选题直接当作自己的结论",
        ],
    },
    {
        "goal": "按「问题—方法—证据」梳理已有研究，指出共识、分歧与缺口。",
        "questions": [
            "这一领域的主要研究脉络有哪几条？",
            "检索了哪些数据库、时间范围和关键词？",
            "代表性研究用了什么方法、得到什么结论？",
            "哪些研究是绕不开的核心文献？",
            "哪些结论有分歧或证据不足？",
            "方法上的主要局限是什么？",
            "你的选题补上哪一块？",
        ],
        "structure": [
            "检索范围与纳入 / 排除标准",
            "按主题或方法分组，每组 2–4 篇代表文献",
            "各组结论、方法局限与相互矛盾之处",
            "归纳缺口，承接下一节",
        ],
        "paragraphs": [
            "第 1 段：交代检索范围、纳入 / 排除标准。",
            "第 2 段：按主题或方法分组，每组给 2–4 篇代表文献。",
            "第 3 段：比较各组结论与方法，指出分歧和证据不足。",
            "第 4 段：归纳缺口，自然过渡到研究问题。",
        ],
        "word_range": "600–900 字",
        "checklist": [
            "每条综述要点都能落到具体文献",
            "区分作者原意与你的评价",
            "不是逐篇摘要的堆砌",
        ],
    },
    {
        "goal": "把缺口转成 1 个主研究问题、2–3 个子问题与可检验的假设。",
        "questions": [
            "主研究问题是什么？",
            "主问题与子问题之间是什么逻辑关系？",
            "子问题如何拆解主问题？",
            "每个假设对应哪个子问题？",
            "每个假设的依据是什么、怎样才算被否定？",
            "关键概念如何定义和操作化？",
            "数据结果在什么情况下支持 / 否定假设？",
        ],
        "structure": [
            "主研究问题（1 句）",
            "子问题（2–3 条，彼此不重叠）",
            "研究假设与理论 / 证据依据",
            "概念界定与操作化指标",
        ],
        "paragraphs": [
            "第 1 段：提出主研究问题，说明它与缺口的关系。",
            "第 2 段：列出 2–3 个子问题，彼此不重叠。",
            "第 3 段：给出假设及理论 / 证据依据。",
            "第 4 段：界定核心概念与操作化指标。",
        ],
        "word_range": "300–400 字",
        "checklist": [
            "每个假设都有可能被数据否定",
            "概念定义前后一致",
            "假设由你本人提出，不是照抄 AI 候选",
        ],
    },
    {
        "goal": "列出 2–3 项可完成、可验证的研究工作，并明确不做什么。",
        "questions": [
            "具体完成哪几项工作？",
            "每项工作的产出是什么？",
            "每项工作的最小可交付物是什么？",
            "各项工作之间是什么关系？",
            "三项工作是否有先后依赖？",
            "哪些工作可以并行？",
            "哪些内容明确不做？",
        ],
        "structure": [
            "总目标（1 句）",
            "研究内容 1–3（每项写清任务与产出）",
            "各项工作的衔接关系",
            "不做事项与原因",
        ],
        "paragraphs": [
            "第 1 段：总目标 1 句。",
            "第 2 段：研究内容 1（任务、方法、产出）。",
            "第 3 段：研究内容 2–3（同上）。",
            "第 4 段：说明衔接关系与不做事项。",
        ],
        "word_range": "300–400 字",
        "checklist": [
            "每项工作都能在计划周期内完成",
            "每项工作有可检查的产出",
            "没有把整篇论文都塞进研究内容",
        ],
    },
    {
        "goal": "说明数据、样本、方法、评估与可行性，形成可执行的技术路线。",
        "questions": [
            "数据从哪里来、是否有获取权限？",
            "样本如何抽取、量级是否够用？",
            "样本量如何确定、是否做功效分析？",
            "数据清洗 / 标注 / 质量控制怎么做？",
            "为什么选这个方法，替代方法是什么？",
            "用什么指标评估、如何保证伦理合规？",
            "结果不显著或数据缺失时怎么办？",
        ],
        "structure": [
            "研究设计（总体思路）",
            "数据来源、样本与获取方式",
            "方法 / 工具与选择理由",
            "评估指标与验证方式",
            "技术路线（文字或流程）与可行性",
        ],
        "paragraphs": [
            "第 1 段：研究设计与总体思路。",
            "第 2 段：数据来源、样本、获取权限与伦理。",
            "第 3 段：方法 / 工具、选择理由与替代方案。",
            "第 4 段：评估指标、验证方式与技术路线。",
            "第 5 段：可行性、预实验与风险缓冲。",
        ],
        "word_range": "500–700 字",
        "checklist": [
            "数据确实可得，不依赖未授权的数据",
            "方法与研究问题匹配",
            "至少有一个备选方案",
            "伦理、隐私与授权已考虑",
        ],
    },
    {
        "goal": "提出你本人判断的创新点，并说明它与既有研究的差异。",
        "questions": [
            "你的创新属于理论、方法、数据还是应用？",
            "与最接近的研究相比，差异在哪里？",
            "如果审稿人问「这和已有研究有什么不同」，你怎么答？",
            "这个创新点有什么证据或先例支撑？",
            "创新点是否需要额外数据 / 实验验证？",
            "最可能被质疑的地方是什么？",
        ],
        "structure": [
            "创新点 1–2 条（每条 1 句）",
            "与已有研究的差异对比",
            "支撑证据或初步观察",
            "可能的质疑与回应",
        ],
        "paragraphs": [
            "第 1 段：创新点 1–2 条，每条 1 句。",
            "第 2 段：与最接近的研究逐条对比。",
            "第 3 段：给出支撑证据或初步观察。",
            "第 4 段：主动写出可能的质疑与回应。",
        ],
        "word_range": "200–300 字",
        "checklist": [
            "创新点由你本人判断，不直接采用 AI 候选",
            "有文献对比，不是自说自话",
            "表述克制，不夸大",
        ],
    },
    {
        "goal": "识别数据、时间、伦理与技术风险，并给出可执行的缓解方案。",
        "questions": [
            "最大的风险是什么？",
            "哪个风险最可能让研究无法完成？",
            "风险发生的概率与影响有多大？",
            "有哪些备选数据或备选方法？",
            "触发备选方案的条件是什么？",
            "时间和资源是否够用？",
            "导师 / 实验室能提供什么支持？",
        ],
        "structure": [
            "可行性：数据、方法、时间、能力",
            "风险清单：风险—概率—影响—缓解",
            "备选方案与触发条件",
        ],
        "paragraphs": [
            "第 1 段：从数据、方法、时间、能力四方面评估可行性。",
            "第 2 段：列出 3–5 条风险，写概率、影响与缓解。",
            "第 3 段：给出备选方案与触发条件。",
        ],
        "word_range": "300–400 字",
        "checklist": [
            "风险写得具体，不是套话",
            "每条缓解措施都能执行",
            "没有隐瞒已知限制",
        ],
    },
    {
        "goal": "把研究工作拆成可按周 / 月检查的里程碑。",
        "questions": [
            "关键节点有哪些？",
            "各节点依赖什么前置工作？",
            "每周 / 每月检查点是什么？",
            "哪些外部依赖可能拖延？",
            "哪里需要留缓冲？",
            "写作与修改留了多少时间？",
            "如何与导师的检查节奏对齐？",
        ],
        "structure": [
            "阶段划分（文献、设计、数据、分析、写作）",
            "里程碑与对应产出",
            "缓冲时间与检查点",
        ],
        "paragraphs": [
            "第 1 段：按阶段列出时间范围与产出。",
            "第 2 段：列出里程碑与检查点。",
            "第 3 段：说明缓冲与外部依赖。",
        ],
        "word_range": "150–250 字",
        "checklist": [
            "每个里程碑都能检查",
            "预留了缓冲，不是满排",
            "与导师确认过关键节点",
        ],
    },
    {
        "goal": "列出与证据卡对应的核心文献，格式统一、可检索。",
        "questions": [
            "核心文献是否覆盖各研究脉络？",
            "格式是否统一（GB/T 7714 或 APA 7）？",
            "每条文献能否对应正文引用与证据卡？",
            "是否包含政策 / 数据来源 / 工具文档？",
            "是否需要分「核心文献」与「扩展阅读」？",
        ],
        "structure": [
            "按主题或时间排序",
            "每条含作者、年份、题名、来源、DOI / URL",
            "与证据卡编号或页码对应",
        ],
        "paragraphs": [
            "第 1 段：说明文献范围与排序方式。",
            "第 2 段：按主题列出核心文献。",
            "第 3 段：列出数据 / 政策 / 工具来源。",
        ],
        "word_range": "15–30 条（不计入正文字数）",
        "checklist": [
            "格式统一，无缺项",
            "每条都能检索到原文",
            "正文引用与文献表一致",
        ],
    },
]

SECTION_KEYWORDS = {
    0: ("重要", "背景", "现状", "问题", "挑战", "不足", "lack", "challenge", "problem", "important"),
    1: ("研究", "文献", "综述", "已有", "方法", "previous", "study", "review", "approach"),
    2: ("问题", "假设", "question", "hypothesis", "research"),
    3: ("目标", "内容", "objective", "aim", "task"),
    4: ("方法", "数据", "样本", "实验", "模型", "method", "data", "experiment", "sample"),
    5: ("创新", "贡献", "novel", "contribution", "first", "difference"),
    6: ("风险", "限制", "局限", "limitation", "risk", "threat", "challenge"),
}


def _clip(text: Any, limit: int) -> str:
    value = " ".join(str(text or "").split())
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 1)].rstrip() + "…"


def _evidence_key(item: Dict[str, Any]) -> Tuple[str, Any, str]:
    return (
        str(item.get("filename") or ""),
        item.get("page_no"),
        str(item.get("quote") or ""),
    )


def _score(item: Dict[str, Any], keywords: Sequence[str]) -> int:
    haystack = "{} {}".format(
        item.get("filename") or "", item.get("quote") or ""
    ).lower()
    return sum(1 for keyword in keywords if keyword.lower() in haystack)


def _pick_evidence(
    pool: Sequence[Dict[str, Any]],
    index: int,
    used: Set[Tuple[str, Any, str]],
    limit: int = 3,
) -> List[Dict[str, Any]]:
    keywords = SECTION_KEYWORDS.get(index, ())
    order = {_evidence_key(item): position for position, item in enumerate(pool)}
    candidates = sorted(
        pool,
        key=lambda item: (
            -_score(item, keywords),
            1 if _evidence_key(item) in used else 0,
            order.get(_evidence_key(item), 0),
        ),
    )
    picked: List[Dict[str, Any]] = []
    for item in candidates:
        key = _evidence_key(item)
        if key in used and len(candidates) - len(used) >= limit:
            continue
        picked.append(item)
        if len(picked) >= limit:
            break
    for item in picked:
        used.add(_evidence_key(item))
    return picked


def _public_evidence(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "filename": item.get("filename") or "未知文献",
        "page_no": item.get("page_no"),
        "quote": _clip(item.get("quote"), MAX_QUOTE_CHARS),
        "verification_status": item.get("verification_status") or "unverified",
    }


def _references(
    pool: Sequence[Dict[str, Any]], limit: int = 8
) -> List[Dict[str, Any]]:
    seen: Set[str] = set()
    rows: List[Dict[str, Any]] = []
    for item in pool:
        filename = str(item.get("filename") or "")
        if not filename or filename in seen:
            continue
        seen.add(filename)
        rows.append(
            {
                "filename": filename,
                "page_no": item.get("page_no"),
                "quote": _clip(item.get("quote"), 160),
            }
        )
        if len(rows) >= limit:
            break
    return rows


def build(
    topic_text: str, evidence_pool: Iterable[Dict[str, Any]]
) -> Dict[str, Any]:
    """Return nine scaffolds; no prose paragraphs are produced."""
    topic = _clip(topic_text, MAX_TOPIC_CHARS)
    pool = [
        item
        for item in evidence_pool
        if item.get("verification_status") == "verified"
    ]
    used: Set[Tuple[str, Any, str]] = set()
    sections: List[Dict[str, Any]] = []
    for index, guide in enumerate(SECTION_GUIDES):
        evidence: List[Dict[str, Any]] = []
        references: List[Dict[str, Any]] = []
        if index == 8:
            references = _references(pool)
        elif index == 7:
            evidence = []
        else:
            evidence = [
                _public_evidence(item)
                for item in _pick_evidence(pool, index, used)
            ]
        sections.append(
            {
                "index": index,
                "title": SECTION_TITLES[index],
                "goal": guide["goal"],
                "questions": list(guide["questions"]),
                "structure": list(guide["structure"]),
                "paragraphs": list(guide["paragraphs"]),
                "word_range": guide["word_range"],
                "checklist": list(guide["checklist"]),
                "evidence": evidence,
                "references": references,
            }
        )
    return {
        "topic": topic,
        "note": SCAFFOLD_NOTE,
        "evidence_count": len(pool),
        "sections": sections,
    }
