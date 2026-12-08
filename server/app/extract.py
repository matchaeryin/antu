"""论文文本提取：PDF -> 纯文本。只依赖 pypdf，不引入系统级依赖。"""

import re
from pathlib import Path

from pypdf import PdfReader

from . import config

_NUMBER_PREFIX = re.compile(r"^\d+(\.\d+)*\.?\s*")

_START_TITLES = {
    "materials and methods",
    "material and methods",
    "materials & methods",
    "methods",
    "method",
    "materials and method",
    "材料与方法",
    "方法与材料",
    "实验方法",
    "方法",
}

_END_TITLES = {
    "results",
    "result",
    "discussion",
    "references",
    "conclusion",
    "conclusions",
    "acknowledgements",
    "acknowledgments",
    "结果",
    "讨论",
    "结论",
    "参考文献",
    "致谢",
}


def extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            parts.append(text)
    full = "\n".join(parts).strip()
    if not full:
        raise ValueError("PDF 未提取到文字，可能是扫描件，请改粘贴 Methods 文本")
    return full[: config.MAX_SOURCE_CHARS]


def _title_of(line: str) -> str:
    return _NUMBER_PREFIX.sub("", line.strip().lower()).strip(" .:：\t")


def guess_methods_section(text: str) -> str:
    """按章节标题定位 Materials and Methods，避免把整篇论文塞给模型。"""
    lines = text.splitlines()

    start = -1
    for i, line in enumerate(lines):
        title = _title_of(line)
        if title in _START_TITLES:
            start = i
            break

    if start < 0:
        # 退化为关键词首次出现的位置（旧逻辑）
        lowered = text.lower()
        idx = lowered.find("materials and methods")
        if idx < 0:
            idx = lowered.find("材料与方法")
        if idx < 0:
            return text
        start = text[:idx].count("\n")

    end = len(lines)
    for j in range(start + 1, len(lines)):
        if _title_of(lines[j]) in _END_TITLES:
            end = j
            break

    section = "\n".join(lines[start:end]).strip()
    return section if len(section) >= 300 else text
