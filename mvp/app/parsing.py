"""PDF parsing, page text access, text selection and quote verification.

The evidence chain depends on one rule: a quote is only usable when its
whitespace-normalized form occurs in that document's extracted page text.
For CJK text, extraction-inserted spaces are ignored during the match; no page
numbers are ever guessed.
"""

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pypdf import PdfReader

from . import config


_WS_RE = re.compile(r"\s+")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])")
_TERMINAL_RE = re.compile(r"[.!?。！？]$")
_CJK_RE = re.compile(r"[一-鿿]")

MIN_CHARS_FOR_ANALYSIS = 200
MIN_QUOTE_CHARS = 1


def normalize_ws(text: Optional[str]) -> str:
    if not text:
        return ""
    text = text.replace(" ", " ").replace("　", " ")
    return _WS_RE.sub(" ", text).strip()


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _classify_error(exc: Exception) -> Tuple[str, str]:
    message = "{}: {}".format(exc.__class__.__name__, str(exc))
    lowered = message.lower()
    if "encrypt" in lowered or "decrypt" in lowered or "password" in lowered:
        return "encrypted", "PDF 已加密，无法解析。请先解除密码保护。"
    if any(
        token in lowered
        for token in ("xref", "trailer", "startxref", "eof", "damaged", "broken")
    ):
        return "corrupted", "PDF 文件损坏或结构异常，无法解析。"
    short = normalize_ws(str(exc))[:160]
    return "parse_error", "PDF 解析失败：{}".format(short or exc.__class__.__name__)


def extract_pdf(path: str) -> Dict[str, Any]:
    """Extract page text from a PDF.

    Returns a dict with ``ok``, ``pages`` (list of ``(page_no, text)``),
    ``page_count``, ``char_count``, ``error_code`` and ``error``.
    """
    result: Dict[str, Any] = {
        "ok": False,
        "pages": [],
        "page_count": 0,
        "char_count": 0,
        "error_code": None,
        "error": None,
    }
    if not Path(path).is_file():
        result["error_code"] = "file_not_found"
        result["error"] = "PDF 文件不存在"
        return result

    try:
        reader = PdfReader(str(path), strict=False)
        try:
            encrypted = bool(getattr(reader, "is_encrypted", False))
        except Exception:
            encrypted = False
        if encrypted:
            result["error_code"] = "encrypted"
            result["error"] = "PDF 已加密，无法解析。请先解除密码保护。"
            return result

        page_count = len(reader.pages)
        result["page_count"] = page_count
        if page_count == 0:
            result["error_code"] = "empty_pdf"
            result["error"] = "PDF 没有页面"
            return result

        pages: List[Tuple[int, str]] = []
        char_count = 0
        for index, page in enumerate(reader.pages):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            page_no = index + 1
            pages.append((page_no, text))
            char_count += len(normalize_ws(text))

        result["pages"] = pages
        result["char_count"] = char_count
        if char_count < MIN_CHARS_FOR_ANALYSIS:
            result["error_code"] = "scanned_or_empty"
            result["error"] = (
                "未提取到足够文本（{} 字符，可能是扫描件或空文件）；"
                "系统将尝试本地 OCR（若已启用）。".format(char_count)
            )
            return result

        result["ok"] = True
        return result
    except Exception as exc:  # pypdf raises several exception types
        code, message = _classify_error(exc)
        result["error_code"] = code
        result["error"] = message
        return result


_OCR_PAGE_RE = re.compile(r"^=== PAGE (\d+) ===$")
_OCR_META_RE = re.compile(r"^=== META pages (\d+) ===$")


def ocr_available() -> bool:
    return bool(config.OCR_ENABLED) and Path(config.OCR_BIN).is_file()


def ocr_pdf(path: str, max_pages: Optional[int] = None) -> Dict[str, Any]:
    """Run the local macOS Vision OCR helper.

    Returns ``ok``, ``pages`` (list of page_no/text), ``page_count`` and
    ``error``.  No PDF content leaves this machine.
    """
    result: Dict[str, Any] = {
        "ok": False,
        "pages": [],
        "page_count": 0,
        "error": None,
    }
    if not config.OCR_ENABLED:
        result["error"] = "OCR 未启用（OCR_ENABLED=false）"
        return result
    binary = Path(config.OCR_BIN)
    if not binary.is_file():
        result["error"] = "OCR helper 未构建：请运行 mvp/scripts/build_ocr.sh"
        return result
    limit = int(max_pages or config.OCR_MAX_PAGES)
    try:
        completed = subprocess.run(
            [str(binary), str(path), str(limit)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=config.OCR_TIMEOUT_SEC,
        )
    except subprocess.TimeoutExpired:
        result["error"] = "OCR 超时（{} 秒）".format(config.OCR_TIMEOUT_SEC)
        return result
    except Exception as exc:
        result["error"] = "OCR 启动失败：{}".format(exc)
        return result
    if completed.returncode != 0:
        result["error"] = (
            completed.stderr.strip() or
            "OCR helper 退出码 {}".format(completed.returncode)
        )[:500]
        return result

    page_count = 0
    pages: List[Tuple[int, str]] = []
    current_page: Optional[int] = None
    buffer: List[str] = []
    for line in (completed.stdout or "").splitlines():
        meta = _OCR_META_RE.match(line.strip())
        if meta:
            page_count = int(meta.group(1))
            continue
        page_match = _OCR_PAGE_RE.match(line.strip())
        if page_match:
            if current_page is not None and buffer:
                pages.append(
                    (current_page, "\n".join(buffer).strip())
                )
            current_page = int(page_match.group(1))
            buffer = []
            continue
        if current_page is not None:
            buffer.append(line)
    if current_page is not None and buffer:
        pages.append((current_page, "\n".join(buffer).strip()))

    pages = [(page_no, text) for page_no, text in pages if text]
    result["pages"] = pages
    result["page_count"] = page_count or (max((p[0] for p in pages), default=0))
    result["ok"] = bool(pages)
    if not pages:
        result["error"] = "OCR 未识别到文本"
    return result


def select_text_for_llm(
    pages: List[Tuple[int, str]], max_chars: int
) -> Tuple[str, bool]:
    """Select first 3 pages, last 2 pages and limitation-related pages."""
    if not pages:
        return "", False
    page_numbers: List[int] = []
    page_numbers.extend(page_no for page_no, _ in pages[:3])
    page_numbers.extend(page_no for page_no, _ in pages[-2:])
    keywords = (
        "limitation",
        "future work",
        "future research",
        "局限",
        "展望",
        "未来工作",
    )
    for page_no, text in pages:
        lowered = (text or "").lower()
        if any(keyword in lowered for keyword in keywords):
            page_numbers.append(page_no)

    selected = sorted(set(page_numbers))
    by_number = {page_no: text for page_no, text in pages}
    blocks: List[str] = []
    used = 0
    truncated = False
    for page_no in selected:
        text = normalize_ws(by_number.get(page_no, ""))
        block = "[Page {}]\n{}".format(page_no, text)
        if used + len(block) > max_chars:
            remaining = max_chars - used
            if remaining > 40:
                blocks.append(block[:remaining])
            truncated = True
            break
        blocks.append(block)
        used += len(block) + 2
    return "\n\n".join(blocks), truncated


def locate_quote(
    quote: str, pages: List[Tuple[int, str]]
) -> Tuple[Optional[int], Optional[str]]:
    """Find a quote in page texts after whitespace normalization.

    Chinese PDF extraction often inserts spaces between characters.  For CJK
    quotes, fall back to a whitespace-insensitive comparison so a real quote
    is not marked ``quote_not_found`` just because of extraction spacing.

    Returns ``(page_no, stored_quote)`` or ``(None, None)``.  Surrounding
    quotation marks accidentally added by a model are removed only when the
    stripped version actually matches the source text.
    """
    raw = normalize_ws(quote)
    if len(raw) < MIN_QUOTE_CHARS:
        return None, None
    candidates = [raw]
    stripped = raw.strip("\"'“”‘’").strip()
    if stripped and stripped != raw:
        candidates.append(stripped)
    normalized_pages = [(page_no, normalize_ws(text)) for page_no, text in pages]
    compact_pages = [
        (page_no, _WS_RE.sub("", text)) for page_no, text in normalized_pages
    ]
    for candidate in candidates:
        if len(candidate) < MIN_QUOTE_CHARS:
            continue
        for page_no, text in normalized_pages:
            if candidate in text:
                return page_no, candidate
        if _CJK_RE.search(candidate):
            compact = _WS_RE.sub("", candidate)
            if compact:
                for page_no, text in compact_pages:
                    if compact in text:
                        return page_no, candidate
    return None, None


def split_sentences(text: str) -> List[str]:
    normalized = normalize_ws(text)
    if not normalized:
        return []
    parts = _SENTENCE_RE.split(normalized)
    sentences: List[str] = []
    for part in parts:
        sentence = part.strip()
        if len(sentence) >= 20:
            sentences.append(sentence)
    return sentences


_SYNTHETIC_RE = re.compile(
    r"(synthetic research article|not a real publication|does not describe real research|"
    r"generated for software testing|demo corpus|synthetic corpus)",
    re.IGNORECASE,
)


def sentence_list(pages: List[Tuple[int, str]]) -> List[Tuple[str, int]]:
    items: List[Tuple[str, int]] = []
    for page_no, text in pages:
        for sentence in split_sentences(text):
            if _SYNTHETIC_RE.search(sentence):
                continue
            items.append((sentence, page_no))
    return items


def detect_language(pages: List[Tuple[int, str]]) -> str:
    sample = " ".join(text or "" for _, text in pages[:3])[:6000]
    if not sample:
        return "other"
    cjk = len(_CJK_RE.findall(sample))
    letters = sum(1 for char in sample if char.isalpha())
    if cjk >= 20 and cjk >= max(1, int(letters * 0.2)):
        return "zh"
    if letters >= 20:
        return "en"
    return "other"


def extract_abstract(pages: List[Tuple[int, str]]) -> str:
    if not pages:
        return ""
    text = normalize_ws(pages[0][1])
    match = re.search(r"\babstract\b", text, re.IGNORECASE)
    if match:
        tail = text[match.end() :]
        stop = re.search(
            r"\b(keywords?|index terms|1\s+introduction|introduction)\b",
            tail,
            re.IGNORECASE,
        )
        if stop:
            tail = tail[: stop.start()]
        tail = tail.lstrip(" :.-—")
        if len(tail) >= 80:
            return tail[:2000]
    return text[:2000]


def _pick_sentence(
    sentences: List[Tuple[str, int]],
    keywords: Tuple[str, ...],
    exclude: Optional[str] = None,
) -> Optional[str]:
    for sentence, _page_no in sentences:
        if len(sentence) < 25:
            continue
        if exclude and sentence == exclude:
            continue
        lowered = sentence.lower()
        if any(keyword in lowered for keyword in keywords):
            return sentence
    return None


def _short(value: str, limit: int = 500) -> str:
    value = normalize_ws(value)
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


def derive_title(pages: List[Tuple[int, str]], filename: str) -> str:
    if pages:
        lines = [line.strip() for line in pages[0][1].splitlines() if line.strip()]
        if lines:
            candidate = normalize_ws(lines[0])
            if 10 <= len(candidate) <= 220 and not candidate.lower().startswith(
                "synthetic"
            ):
                return candidate
    return title_from_filename(filename)


def title_from_filename(filename: str) -> str:
    stem = Path(filename or "未命名文献").stem
    stem = re.sub(r"^sample[_\-\s]*\d+[_\-\s]*", "", stem, flags=re.IGNORECASE)
    cleaned = re.sub(r"[_\-]+", " ", stem)
    cleaned = normalize_ws(cleaned)
    if not cleaned:
        return filename or "未命名文献"
    return cleaned[:1].upper() + cleaned[1:]


def mock_summary(pages: List[Tuple[int, str]], filename: str) -> Dict[str, Any]:
    """Rule-based summary used by the Mock provider.

    Everything returned here is derived from the actual extracted page text;
    no synthetic citation is introduced.
    """
    sentences = sentence_list(pages)
    abstract = extract_abstract(pages)
    abstract_sentences = split_sentences(abstract)

    research_question = _pick_sentence(
        sentences,
        (
            "this study investigates",
            "this study examines",
            "we investigate",
            "we examine",
            "this paper examines",
            "research question",
            "aims to",
            "we ask",
            "whether",
        ),
    )
    if not research_question and abstract_sentences:
        research_question = abstract_sentences[0]

    method = _pick_sentence(
        sentences,
        (
            "we propose",
            "we present",
            "we develop",
            "our method",
            "our approach",
            "method",
            "approach",
            "experiment",
            "interview",
            "survey",
        ),
    )
    data = _pick_sentence(
        sentences,
        (
            "dataset",
            "data set",
            "corpus",
            "sample",
            "participants",
            "we collected",
            "benchmark",
            "records",
        ),
    )
    findings = _pick_sentence(
        sentences,
        (
            "results show",
            "we find",
            "findings",
            "indicate",
            "suggest",
            "outperform",
            "improve",
            "demonstrate",
        ),
    )
    limitations = _pick_sentence(
        sentences,
        ("limitation", "limited", "caveat", "drawback", "constraint"),
    )
    future_work = _pick_sentence(
        sentences,
        (
            "future work",
            "future research",
            "further research",
            "next step",
            "should be explored",
            "follow-up",
        ),
    )

    if not research_question and abstract_sentences:
        research_question = abstract_sentences[0]
    if not method and len(abstract_sentences) > 1:
        method = abstract_sentences[1]
    if not findings and len(abstract_sentences) > 2:
        findings = abstract_sentences[-1]

    claims = _mock_claims(sentences, pages)

    return {
        "language": detect_language(pages),
        "research_question": _short(research_question or "未报告") or "未报告",
        "method": _short(method or "未报告") or "未报告",
        "data": _short(data or "未报告") or "未报告",
        "findings": _short(findings or "未报告") or "未报告",
        "limitations": _short(limitations or "未报告") or "未报告",
        "future_work": _short(future_work or "未报告") or "未报告",
        "claims": claims,
        "title": derive_title(pages, filename),
    }


def _mock_claims(
    sentences: List[Tuple[str, int]], pages: List[Tuple[int, str]]
) -> List[Dict[str, Any]]:
    scored: List[Tuple[int, int, str, int]] = []
    seen = set()
    for order, (sentence, page_no) in enumerate(sentences):
        if len(sentence) < 40 or len(sentence) > 450:
            continue
        if not _TERMINAL_RE.search(sentence):
            continue
        normalized = normalize_ws(sentence)
        if normalized in seen:
            continue
        seen.add(normalized)
        lowered = sentence.lower()
        score = 4
        if any(
            token in lowered
            for token in ("results show", "we find", "findings", "indicate", "suggest")
        ):
            score = 0
        elif "limitation" in lowered or "limited" in lowered:
            score = 1
        elif any(
            token in lowered
            for token in ("we propose", "we present", "method", "approach")
        ):
            score = 2
        elif any(token in lowered for token in ("dataset", "data", "sample")):
            score = 3
        scored.append((score, order, sentence, page_no))

    scored.sort(key=lambda item: (item[0], item[1]))
    selected: List[Tuple[str, int]] = []
    used_pages = set()
    for _score, _order, sentence, page_no in scored:
        if page_no in used_pages:
            continue
        selected.append((sentence, page_no))
        used_pages.add(page_no)
        if len(selected) >= 2:
            break
    for _score, _order, sentence, page_no in scored:
        if len(selected) >= 2:
            break
        if all(existing[0] != sentence for existing in selected):
            selected.append((sentence, page_no))

    claims: List[Dict[str, Any]] = []
    for sentence, page_no in selected[:3]:
        # Guard: the stored quote must be an exact normalized substring.
        located_page, stored = locate_quote(sentence, pages)
        if located_page is None or not stored:
            continue
        claims.append({"quote": stored, "claim": stored, "page_no": located_page})
    if not claims:
        for page_no, text in pages:
            normalized = normalize_ws(text)
            if len(normalized) >= 60:
                stored = normalized[:200]
                claims.append({"quote": stored, "claim": stored, "page_no": page_no})
                break
    return claims
