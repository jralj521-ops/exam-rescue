# -*- coding: utf-8 -*-
"""
可选的大模型增强层。

设计原则：**没有 API Key 时整个应用必须完整可用**，LLM 只是加分项。
任何一次调用失败（超时、限流、返回格式不对）都会静默回退到本地引擎，
不会让用户看到报错。

支持任意 OpenAI 兼容接口：
  OPENAI_API_KEY  必填（不填则自动降级）
  OPENAI_BASE_URL 默认 https://api.openai.com/v1
  OPENAI_MODEL    默认 gpt-4o-mini
"""

import json
import os
import re
import urllib.request
import urllib.error

TIMEOUT = 25


def is_enabled():
    return bool(os.environ.get("OPENAI_API_KEY"))


def _cfg():
    return (
        os.environ.get("OPENAI_API_KEY", "").strip(),
        os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip(),
    )


def _chat(messages, temperature=0.4, max_tokens=1600):
    key, base, model = _cfg()
    if not key:
        return None

    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }).encode("utf-8")

    req = urllib.request.Request(
        base + "/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return _parse_json(content)
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
            IndexError, ValueError, TimeoutError, OSError):
        return None


def _parse_json(text):
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except ValueError:
            return None


# --------------------------------------------------------------------------

PLAN_PROMPT = """你是一个帮大学生做期末抢救的助教。用户离考试时间很短，你的任务不是"全面复习"，
而是判断哪些内容最可能考、性价比最高，帮他砍掉不必要的部分。

只输出 JSON，不要任何解释文字。格式：
{"blocks":[{"title":"这块的简短标题","minutes":25,"priority":0.85,"why":"一句话说明为什么值这个时间"}],
 "drop":[{"title":"建议放弃的标题","reason":"为什么可以放弃"}],
 "verdict":"给这个学生的一句忠告，40字以内，直接、不客套"}

要求：
- blocks 总量控制在他能承受的时间里，剩下的都放进 drop
- minutes 是该块建议投入的分钟数，整数
- priority 0~1，越高越该先看
- 标题用资料里的原标题，不要自己编
- 最多 16 个 blocks，最多 10 个 drop"""


def enhance_plan(course, hours_total_minutes, level_name, source_text):
    """让模型重新划分优先级。失败返回 None。"""
    if not is_enabled():
        return None

    text = source_text[:9000]
    user = (
        f"课程：{course}\n"
        f"学生水平：{level_name}\n"
        f"总共能投入约 {int(hours_total_minutes)} 分钟\n\n"
        f"资料内容：\n{text}"
    )
    data = _chat([
        {"role": "system", "content": PLAN_PROMPT},
        {"role": "user", "content": user},
    ], temperature=0.3)

    if not isinstance(data, dict):
        return None
    blocks = data.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return None

    clean_blocks = []
    for b in blocks[:16]:
        if not isinstance(b, dict) or not b.get("title"):
            continue
        try:
            minutes = int(float(b.get("minutes", 20)))
        except (TypeError, ValueError):
            minutes = 20
        clean_blocks.append({
            "title": str(b["title"])[:40],
            "minutes": max(5, min(180, minutes)),
            "why": str(b.get("why", ""))[:80],
        })

    clean_drop = []
    for d in (data.get("drop") or [])[:10]:
        if isinstance(d, dict) and d.get("title"):
            clean_drop.append({
                "title": str(d["title"])[:40],
                "reason": str(d.get("reason", ""))[:60],
            })

    if not clean_blocks:
        return None

    return {
        "blocks": clean_blocks,
        "drop": clean_drop,
        "verdict": str(data.get("verdict", ""))[:80],
    }


QUIZ_PROMPT = """根据给定资料出 3 道单选题，用于检验学生是否记住了关键概念。

只输出 JSON：
{"questions":[{"q":"题干，把关键术语挖成____","options":["A","B","C","D"],"answer":0,"from":"对应的知识点标题"}]}

要求：
- 题目必须是单选题，4 个选项
- answer 是正确选项的下标（0 开始）
- 干扰项要像那么回事，不能一眼假
- 题干里的挖空用四个下划线 ____
- 不要出现"以上都对""以上都不对"
- 中文出题"""


def build_quiz_llm(block_texts, n=3):
    """让模型出题。失败返回 None。"""
    if not is_enabled():
        return None

    corpus = "\n\n".join(block_texts)[:6000]
    if len(corpus) < 80:
        return None

    data = _chat([
        {"role": "system", "content": QUIZ_PROMPT},
        {"role": "user", "content": "资料：\n" + corpus},
    ], temperature=0.6)

    if not isinstance(data, dict):
        return None
    qs = data.get("questions")
    if not isinstance(qs, list):
        return None

    out = []
    for item in qs[:n]:
        if not isinstance(item, dict):
            continue
        opts = item.get("options")
        if not isinstance(opts, list) or len(opts) != 4:
            continue
        try:
            ans = int(item.get("answer", 0))
        except (TypeError, ValueError):
            continue
        if not (0 <= ans < 4):
            continue
        q = str(item.get("q", "")).strip()
        if len(q) < 8:
            continue
        out.append({
            "q": q,
            "options": [str(o)[:60] for o in opts],
            "answer": ans,
            "from": str(item.get("from", ""))[:30] or "今日重点",
            "hint": "由模型根据你的资料生成",
        })

    return out or None