"""把论文 Methods 文本抽取成可执行的复现清单。

设计原则：只依据原文，缺失就标缺失。文献没写的参数绝不猜测，
这正是「按图索骥」相对通用 AI 摘要的价值——告诉研究者哪里必须自己确认。
"""

import json

import requests

from . import config

SYSTEM_PROMPT = """你是严谨的实验方法学专家。用户会给你一段论文的 Materials and Methods（或中文「材料与方法」）原文。
你的任务是把这段文字整理成一份可以在实验台上逐步执行的复现清单。

必须遵守：
1. 只依据给定原文。禁止补充原文没有出现的试剂、浓度、温度、时间、转速等参数。
2. 原文没有写清楚的参数，把 confidence 标为 "missing"，并在 missing 数组里单独列出，禁止猜测。
3. 原文能直接读出的参数 confidence 为 "explicit"；需要跨句推理才能得到的为 "inferred"。
4. 每条步骤的 evidence 字段引用支撑该步骤的原文片段，不超过 80 字，必须逐字摘自原文。
5. 专业术语、试剂名、仪器名、数值一律照抄原文，不做同义替换；action 用中文描述，术语保留原文。
6. steps 按真实执行顺序排列，控制在 8-20 条；每条只描述一个可执行动作。
7. 只输出一个 JSON 对象，不要输出 Markdown 代码块、解释或前后缀。

JSON 结构：
{
  "title": "实验名称，简短",
  "summary": "一句话说明复现目标",
  "materials": [
    {"name": "试剂/材料名", "spec": "规格或浓度，没有则留空字符串", "evidence": "原文片段"}
  ],
  "steps": [
    {
      "index": 1,
      "action": "可执行动作",
      "duration": "时长，没有则留空字符串",
      "condition": "温度/转速/pH 等条件，没有则留空字符串",
      "evidence": "原文片段",
      "confidence": "explicit",
      "warning": "该步骤的风险提示，没有则留空字符串"
    }
  ],
  "cautions": [
    {"text": "注意事项", "evidence": "原文片段"}
  ],
  "missing": [
    "原文未说明、复现前必须自行确认的信息"
  ]
}"""


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


def _fallback(source: str) -> dict:
    return {
        "title": "未命名复现实验",
        "summary": "模型未配置或抽取失败，以下为原文摘录",
        "materials": [],
        "steps": [
            {
                "index": 1,
                "action": source[:300].strip() or "请粘贴实验方法文本",
                "duration": "",
                "condition": "",
                "evidence": "",
                "confidence": "missing",
                "warning": "",
            }
        ],
        "cautions": [],
        "missing": ["未能自动抽取，请人工整理"],
        "_degraded": True,
    }


def structure(source: str) -> dict:
    if not config.LLM_API_KEY:
        return _fallback(source)

    payload = {
        "model": config.LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": source[: config.MAX_SOURCE_CHARS]},
        ],
        "temperature": 0.2,
        "max_tokens": config.LLM_MAX_TOKENS,
        # hy3 默认会输出大量 reasoning 占用输出额度，长 Methods 下正文会被截断
        "thinking": {"type": "disabled"},
    }
    try:
        resp = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config.LLM_TIMEOUT,
        )
        resp.raise_for_status()
        choice = resp.json()["choices"][0]
        content = choice["message"].get("content") or ""
        if not content.strip():
            reason = choice.get("finish_reason") or "unknown"
            raise ValueError(f"模型未返回正文（finish_reason={reason}），请缩短 Methods 文本后重试")
        plan = _parse_json(content)
    except Exception as exc:
        fallback = _fallback(source)
        fallback["_error"] = str(exc)[:300]
        return fallback

    plan.setdefault("title", "未命名复现实验")
    plan.setdefault("summary", "")
    plan.setdefault("materials", [])
    plan.setdefault("steps", [])
    plan.setdefault("cautions", [])
    plan.setdefault("missing", [])
    for i, step in enumerate(plan["steps"]):
        step.setdefault("index", i + 1)
        step.setdefault("duration", "")
        step.setdefault("condition", "")
        step.setdefault("evidence", "")
        step.setdefault("confidence", "explicit")
        step.setdefault("warning", "")
    return plan
