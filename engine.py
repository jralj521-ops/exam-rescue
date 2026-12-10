# -*- coding: utf-8 -*-
"""
期末急救站 · 计划生成引擎

核心思想：不追求"复习完"，只追求"在有限时间里覆盖性价比最高的考点"。
剩下的一律进"放弃清单"，这是产品的爽点，也是它和普通复习计划表的最大区别。

全部为本地启发式算法，不依赖任何第三方库，不联网也能跑。
接上 LLM 时会由 llm.py 覆盖部分环节（见 llm.py）。
"""

import math
import random
import re
from datetime import datetime, timedelta

# 精读速度（字/分钟）：不是"扫一眼"，是逐句读懂并标记
READ_SPEED = 40.0
# 每块的固定投入：整理笔记 + 做配套题 + 自测回顾，跟字数无关
BASE_EFFORT = 38.0
# 单块时间下限，防止碎片化
MIN_BLOCK = 25.0

# 常见虚词 / 高频无意义字，用于过滤关键词。
# 注意：“等”“一”“会”不在里面——“等价无穷小”“一元二次方程”“半殖民地半封建社会”
# 这类术语就是以它们开头或结尾的，之前把它们当停用字，导致完整术语抽不出来，
# 只剩“价无穷小”“殖民地半封建”这种碎片。
STOP_CHARS = set("的了和与及或是在为以及这那你我他它个也就都还可以被把从到而使但并如果所以因为需要进行个这个那个我们他们什么怎么这样那样没很更最又再只先已经能够能一些各种")
# 注意：停用字里不能有“对/不/上/下/有”——它们会出现在真术语的开头
# （“对数阶”“不定积分”“上限”“下限”“有理数”“有序表”），
# 一拦就只剩“数阶”这种碎片；“中/等/一/会”同理，早已不在里面。

# 句式胶水字：出现在长片段中间，说明它只是句子的一部分，不是术语。
# 比如“变上限积分求导是高”里的“是”、“变上限积分求导把积”里的“把”。
# 注意这里只列“是/把/被/了/在/为/有”——“对/先/与”这种字会出现在真术语里
# （“对数阶”“优先搜索”“导数与微分”），不能当胶水，否则会把真术语的
# 上级长词也拦掉，碎片反而漏网。
GLUE_CHARS = set("是把被了在为有")
GENERIC_SUBSTRINGS = (
    "包括", "以及", "例如", "比如", "通过", "利用", "进行", "需要", "可以",
    "应该", "主要", "并且", "或者", "如果", "因为", "所以", "但是", "然而",
    "同时", "此外", "另外", "下面", "上面", "下列", "如下", "这种", "这样",
    "那个", "这个", "掌握", "熟练", "理解", "记住", "背熟", "了解", "熟悉",
    "必须", "结合", "重点", "注意", "常考", "容易",
    # “联系起来”是动词短语不是术语（“把 A 与 B 联系起来”），
    # 不拦它就会混进标志性术语。
    "联系起来",
    # “的”“之”出现在片段中间，基本就是“X 的 Y”这种句式碎片，
    # 比如“积分的应用包”“重积分的计算”；真正的术语里几乎不含它们。
    "的", "之",
)

# 考点信号词：出现在某一块里，说明这块更可能是"会考的"
EXAM_SIGNALS = (
    "定义", "定理", "公式", "性质", "原理", "分类", "步骤", "计算", "证明",
    "考点", "重点", "必考", "例题", "注意", "区别", "特点", "适用", "条件",
    "优点", "缺点", "流程", "模型", "算法", "结构",
)

# 背景 / 水内容信号词：优先级下调
NOISE_SIGNALS = ("简介", "概述", "前言", "背景", "发展史", "历史", "参考文献", "目录", "致谢")

LEVELS = {
    "zero": {"name": "零基础", "factor": 1.45, "adj": -8},
    "once": {"name": "过了一遍", "factor": 1.0, "adj": 0},
    "high": {"name": "想冲高分", "factor": 1.25, "adj": -4},
}

HEAD_RE = re.compile(
    r"^\s*(?:"
    r"第[一二三四五六七八九十百零]+[章节讲课部分篇]"
    r"|[一二三四五六七八九十]+[、．.]"
    r"|\d{1,2}(?:\.\d{1,2}){0,2}[、．.\s]"
    r"|#{1,6}\s"
    r"|[-*●◆◇■·]\s?"
    r"|【.+?】"
    r")"
)


# --------------------------------------------------------------------------
# 关键词
# --------------------------------------------------------------------------

def _ngram_counts(text):
    """抽取 2~9 字中文片段，作为关键词候选。

    上限是 9 字不是 6 字：“变上限积分求导”（7 字）、“半殖民地半封建社会”（9 字）
    这类完整术语必须能被抽出来，否则只剩“变上限积分求”“殖民地半封建”这种碎片。
    """
    counts = {}
    for seg in re.findall(r"[\u4e00-\u9fa5]{2,}", text):
        # 先标出句式词出现的位置：与句式词重叠的片段一律不要。
        # 只拦“含句式词的片段”不够——“联系起来”被拦掉之后，
        # 会剩下“系起来”“联系起”这种尾巴碎片；按位置重叠拦才能连根拔掉。
        bad = [False] * len(seg)
        for g in GENERIC_SUBSTRINGS:
            start = 0
            while True:
                i = seg.find(g, start)
                if i < 0:
                    break
                for j in range(i, i + len(g)):
                    bad[j] = True
                start = i + 1
        n_max = min(9, len(seg))
        for n in range(2, n_max + 1):
            for i in range(len(seg) - n + 1):
                w = seg[i:i + n]
                if w[0] in STOP_CHARS or w[-1] in STOP_CHARS:
                    continue
                if any(bad[i:i + n]):
                    continue
                counts[w] = counts.get(w, 0) + 1
    return counts


def _all_covered(text, w):
    """w 的每一次出现是否都被一个更长的干净术语盖住。

    是就说明 w 从来不是独立出现的，只是个长术语的碎片，丢掉。
    比如“高阶”只出现在“高阶无穷小”“高阶导数”里；“极限”还会在
    “极限是微积分的起点”这种地方独立出现，保留。
    注意不能按“包含它的长片段出现次数加总”来算——“中序遍历和后序遍历”
    一个 9 字片段里就含两次“序遍历”，加总会把同一次出现重复计；
    “兼顾时间复杂度与空间复杂度”也会被左右两个 9 字窗口重复计，
    连“时间复杂度”这种真术语都会被误杀。必须按位置逐次检查。
    """
    start = 0
    while True:
        i = text.find(w, start)
        if i < 0:
            return True  # 没出现过（不应该发生）
        covered = False
        for s in range(max(0, i - (9 - len(w))), i + 1):
            for n in range(len(w) + 1, 10):
                u = text[s:s + n]
                if len(u) < n or s + n < i + len(w):
                    continue
                if not all("\u4e00" <= ch <= "\u9fa5" for ch in u):
                    continue
                if u[0] in STOP_CHARS or u[-1] in STOP_CHARS:
                    continue
                if any(g in u for g in GENERIC_SUBSTRINGS):
                    continue
                if any(ch in GLUE_CHARS for ch in u):
                    continue
                covered = True
                break
            if covered:
                break
        if not covered:
            return False
        start = i + 1


def extract_keywords(text, top=80):
    """整篇资料的高频术语，作为"考点密度"的打分依据。"""
    counts = _ngram_counts(text)
    if not counts:
        return {}

    # 长词优先；一个词如果只是另一个更长术语的碎片，就丢掉
    items = sorted(
        ((w, c) for w, c in counts.items() if c >= 2),
        key=lambda kv: (-len(kv[0]), -kv[1]),
    )
    kept = {}
    for w, c in items:
        if any(w in longer and longer != w for longer in kept):
            continue
        kept[w] = c

    # 二次清理：把总被更长词包住的碎片再筛一遍
    final = {}
    for w, c in kept.items():
        contained = [v for v in kept if v != w and w in v]
        if contained and c <= max(kept[v] for v in contained):
            continue
        final[w] = c

    # 三次清理：碎片的每一次出现如果都被更长的干净术语盖住，
    # 说明它从来不是独立出现的，只是个长术语的碎片，丢掉。
    # 比如“高阶”只出现在“高阶无穷小”“高阶导数”里 → 丢；
    # “极限”还会在“极限是微积分的起点”里独立出现 → 保留。
    for w in list(final):
        if _all_covered(text, w):
            del final[w]

    scored = sorted(final.items(), key=lambda kv: -(kv[1] * (len(kv[0]) ** 0.8)))
    return dict(scored[:top])


# --------------------------------------------------------------------------
# 切块
# --------------------------------------------------------------------------

def _clean(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_blocks(text):
    """按标题行切块；没有标题就按段落合并成长度接近的块。"""
    lines = [ln.strip() for ln in text.split("\n")]
    blocks = []
    cur_title, cur_body = "", []

    for ln in lines:
        if not ln:
            cur_body.append("")
            continue
        is_head = bool(HEAD_RE.match(ln)) and len(ln) <= 40
        if is_head and (cur_title or any(cur_body)):
            body = "\n".join(cur_body).strip()
            if body or cur_title:
                blocks.append((cur_title or _auto_title(body), body))
            cur_title, cur_body = ln, []
        elif is_head and not cur_title:
            cur_title = ln
        else:
            cur_body.append(ln)

    body = "\n".join(cur_body).strip()
    if body or cur_title:
        blocks.append((cur_title or _auto_title(body), body))

    blocks = [(t, b) for t, b in blocks if len(b) >= 20 or (t and len(b) >= 5)]

    if len(blocks) >= 3:
        return blocks

    # 退化路径：按空行分段，再按字数合并
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) <= 1:
        paras = [p for p in re.split(r"(?<=[。！？])", text) if p.strip()]

    merged, buf = [], ""
    for p in paras:
        buf = (buf + "\n" + p).strip() if buf else p
        if len(buf) >= 400:
            merged.append(buf)
            buf = ""
    if buf:
        merged.append(buf)

    return [(_auto_title(p), p) for p in merged] or [(text[:12] + "…", text)]


def _auto_title(body):
    """没有标题行时，用正文第一句当标题。

    跳过公式行：含 LaTeX 命令（lim、frac、sin、to 等）或几乎没有中文的行
    不能当标题，否则任务列表里会出现一整行公式源码。
    """
    body = body.strip()
    if not body:
        return "未命名段落"
    for part in re.split(r"[。！？\n]", body):
        p = part.strip()
        if not p:
            continue
        if "\\" in p and re.search(r"\\[a-zA-Z]+", p):
            continue
        if sum(1 for ch in p if "\u4e00" <= ch <= "\u9fa5") < 2:
            continue
        return (p[:22] + "…") if len(p) > 22 else p
    return "公式与推导"


def _full_title(title):
    t = re.sub(r"^[#\s\-*●◆◇■·]+", "", title).strip()
    t = re.sub(r"^【(.+?)】$", r"\1", t)
    return t or "未命名段落"


# --------------------------------------------------------------------------
# 打分
# --------------------------------------------------------------------------

def _kw_hits(body, keywords, idf=None):
    """
    这块资料命中了多少"有区分度"的术语。

    用 IDF 的思路：某个术语如果在八九个块里都出现（比如"时间复杂度"），
    它就不能说明哪一块更重要，权重必须压低；只在个别块里出现的术语
    （比如"邻接矩阵""Dijkstra"）才是这一块的真正标志。
    """
    if not keywords:
        return 0.0
    idf = idf or {}
    hit = 0.0
    for w, c in keywords.items():
        if w in body:
            hit += math.log(1 + c) * (0.6 + 0.1 * len(w)) * idf.get(w, 1.0)
    return hit / max(1.0, math.sqrt(len(body) / 240.0))


def _build_candidates(text, level):
    keywords = extract_keywords(text)
    raw = _split_blocks(_clean(text))
    factor = LEVELS.get(level, LEVELS["once"])["factor"]

    # 文档频率：这个术语出现在多少个块里
    n_blocks = max(1, len(raw))
    df = {}
    for w in keywords:
        df[w] = sum(1 for _, body in raw if w in body) or 1
    idf = {w: math.log(1 + n_blocks / d) for w, d in df.items()}

    cands = []
    for idx, (title, body) in enumerate(raw):
        chars = len(re.sub(r"\s", "", body))
        if chars < 15:
            continue
        minutes = max(MIN_BLOCK, chars / READ_SPEED + BASE_EFFORT) * factor

        hits = _kw_hits(body, keywords, idf)
        title_plain = _full_title(title)

        # 倍率型加分：命中考点结构信号
        bonus = 1.0
        signal_n = sum(1 for s in EXAM_SIGNALS if s in body)
        bonus += min(0.75, 0.22 * signal_n)
        if len(title_plain) <= 18:
            bonus += 0.1

        # 倍率型减分：背景 / 总结 / 附录这类内容，压到很低
        noise_n = sum(1 for s in NOISE_SIGNALS if s in body or s in title_plain)
        if noise_n:
            bonus *= 0.35 ** min(noise_n, 2)
        if re.search(r"总结|展望|课程安排|后续|参考文献|考试须知", title_plain):
            bonus *= 0.3
        if re.search(r"绪论|导论|引言|概述|简介|前言", title_plain):
            bonus *= 0.55

        value = (1.0 + hits) * max(0.08, bonus)
        cands.append({
            "idx": idx,
            "title": _full_title(title),
            "body": body,
            "chars": chars,
            "minutes": round(minutes, 1),
            "value": round(value, 3),
            "score": round(value / minutes, 4),
        })

    if not cands:
        cands = [{"idx": 0, "title": "全部资料", "body": text, "chars": len(text),
                  "minutes": 60.0, "value": 1.0, "score": 1.0}]
    return cands, keywords


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------

def _study_dates(exam_at, now=None):
    """今天到考试前一天，每一天都算一个可复习日。"""
    now = now or datetime.now()
    try:
        exam = datetime.fromisoformat(exam_at)
    except ValueError:
        exam = now + timedelta(days=4)

    start = datetime(now.year, now.month, now.day)
    end = datetime(exam.year, exam.month, exam.day)
    n = (end - start).days
    n = max(1, min(n, 30))
    return [start + timedelta(days=i) for i in range(n)], exam


def _label(d, now):
    delta = (datetime(d.year, d.month, d.day) - datetime(now.year, now.month, now.day)).days
    return {0: "今天", 1: "明天", 2: "后天"}.get(delta, f"第 {delta + 1} 天")


def build_plan(course, exam_at, hours_per_day, level, source_text, now=None):
    now = now or datetime.now()
    hours_per_day = max(0.5, min(12.0, float(hours_per_day or 2)))
    level = level if level in LEVELS else "once"

    dates, exam = _study_dates(exam_at, now)
    days = len(dates)

    cands, keywords = _build_candidates(source_text, level)
    total_need = sum(c["minutes"] for c in cands)
    available = days * hours_per_day * 60.0

    # 只填 85% 的可用时间，留缓冲：人不是机器
    budget = available * 0.85

    ranked = sorted(cands, key=lambda c: -c["score"])
    chosen, used = [], 0.0
    for c in ranked:
        if used + c["minutes"] <= budget:
            chosen.append(c)
            used += c["minutes"]
        elif not chosen:
            chosen.append(c)
            used += c["minutes"]
            break

    chosen_idx = {c["idx"] for c in chosen}
    dropped = [c for c in cands if c["idx"] not in chosen_idx]

    # 按原资料顺序排，保留学习时的连贯感
    chosen.sort(key=lambda c: c["idx"])

    # 分配到每一天
    per_day = hours_per_day * 60.0
    schedule = []
    pool = list(chosen)
    for i, d in enumerate(dates):
        left = len(dates) - i
        remaining = sum(c["minutes"] for c in pool)
        # 平均摊到剩下的每一天，避免前两天吃光、最后一天空转
        target = remaining / left if left else remaining
        target = min(target, per_day)
        buf, buf_min = [], 0.0
        while pool and buf_min < target:
            c = pool.pop(0)
            buf.append({
                "title": c["title"],
                "minutes": int(round(c["minutes"])),
                "why": _why(c, keywords),
                "chars": c["chars"],
            })
            buf_min += c["minutes"]
        schedule.append({
            "day": i + 1,
            "date": d.strftime("%Y-%m-%d"),
            "weekday": "周" + "一二三四五六日"[d.weekday()],
            "label": _label(d, now),
            "minutes": int(round(buf_min)),
            "blocks": buf,
        })
    # 万一还有剩余，压到最后一天
    if pool:
        last = schedule[-1]
        for c in pool:
            last["blocks"].append({
                "title": c["title"],
                "minutes": int(round(c["minutes"])),
                "why": _why(c, keywords),
                "chars": c["chars"],
            })
            last["minutes"] += int(round(c["minutes"]))

    # 只保留有任务的天：资料量小、天数多时，后面的天本来就是 0 分钟，
    # 渲染出来像“没排完”。天数（days）本身不变，考试倒计时照旧。
    schedule = [d for d in schedule if d["blocks"]]

    covered = sum(c["minutes"] for c in chosen)
    coverage = covered / total_need if total_need else 1.0
    ratio = available / total_need if total_need else 2.0

    adj = LEVELS[level]["adj"]
    survival = 28 + 62 * (1 - math.exp(-2.2 * ratio)) + adj
    if hours_per_day < 1:
        survival -= 8
    if hours_per_day > 5:
        survival += 3
    survival = int(max(8, min(93, round(survival))))

    drop_minutes = sum(c["minutes"] for c in dropped)
    verdict = _verdict(round(coverage * 100), dropped, days, hours_per_day)

    return {
        "course": course.strip()[:40] or "这门课",
        "exam_at": exam.strftime("%Y-%m-%dT%H:%M"),
        "level": level,
        "level_name": LEVELS[level]["name"],
        "hours_per_day": hours_per_day,
        "days": days,
        "survival": survival,
        "coverage": round(coverage * 100),
        "total_need_hours": round(total_need / 60.0, 1),
        "available_hours": round(available / 60.0, 1),
        "chosen_hours": round(covered / 60.0, 1),
        "drop_hours": round(drop_minutes / 60.0, 1),
        "schedule": schedule,
        "drop_list": [
            {"title": c["title"], "minutes": int(round(c["minutes"])), "reason": _drop_reason(c, keywords)}
            for c in sorted(dropped, key=lambda c: c["minutes"])[:14]
        ],
        "verdict": verdict,
        "keywords": list(keywords)[:12],
        "source_text": source_text,
        "quizzes": {},
    }


STRONG_SIGNALS = ("必考", "考点", "重点", "定理", "公式", "证明", "例题", "算法", "区别")


def _why(c, keywords):
    """给出"为什么这块值得花这个时间"的一句依据，措辞必须站得住。"""
    strong = [s for s in STRONG_SIGNALS if s in c["body"]]
    if strong:
        return f"出现「{strong[0]}」这类信号，是典型的会考内容"
    top_kw = [w for w in keywords if w in c["body"]][:2]
    if top_kw:
        return "密集出现 " + "、".join(top_kw) + " 等术语"
    if c["chars"] >= 400:
        return "篇幅占比大，绕开它就等于放弃这一章"
    return "体量小、耗时短，先拿下"


def _drop_reason(c, keywords):
    """不说"这块不重要"这种没依据的话，只解释"为什么在有限时间里排在后面"。"""
    if any(s in c["body"] for s in NOISE_SIGNALS):
        return "背景 / 概述类内容，多数情况下只出选择题干扰项"
    if c["chars"] < 120:
        return "篇幅太短，单独占一块不划算"
    return "在「考点密度 ÷ 耗时」里排名靠后，时间不够时先放它"


def _verdict(coverage, dropped, days, hours_per_day):
    if coverage >= 90:
        head = "这门的量你是能覆盖完的，别慌，按表走。"
    elif coverage >= 65:
        head = f"你只够覆盖 {coverage}% 的内容。下面这份表已经帮你砍掉了性价比最低的部分，先保这 {coverage}%。"
    elif coverage >= 35:
        head = f"坦白说，时间很紧：只能覆盖 {coverage}%。别再从头翻书了，直接按今天的任务块啃。"
    else:
        head = f"只能覆盖 {coverage}%。目标从「复习完」改成「保住及格线」，只做表里的，其他全部放弃。"

    tail_parts = [f"{days} 天", f"每天 {hours_per_day:g} 小时"]
    if dropped:
        tail_parts.append(f"放弃 {len(dropped)} 块内容")
    return head + "（" + "，".join(tail_parts) + "）"


# --------------------------------------------------------------------------
# 出题（本地兜底版）
# --------------------------------------------------------------------------

SENT_RE = re.compile(r"[^。！？\n]{12,90}[。！？]?")


WEAK_TERMS = {"基本", "适合", "分析", "主要", "一般", "各种", "常见", "部分",
              "使用", "进行", "实现", "表示", "包括", "对应", "属于"}

# 这些字出现在词的中间/结尾，说明它是从句子中间硬切出来的碎片，不是术语
CONNECTOR = set("用是在和与或及的了解着把被对从到为以则即若当可要使能会就都也还只再更最又先已")


def _is_clean_term(w):
    """判断这个 n-gram 像不像一个真正的术语，而不是句子碎片。"""
    if len(w) < 3 or w in WEAK_TERMS:
        return False
    return not any(ch in CONNECTOR for ch in w[1:])


def _term_pool(keywords):
    """能作为挖空答案的候选术语：至少 3 个字、至少出现两次、形态干净。"""
    return [w for w, c in keywords.items() if c >= 2 and _is_clean_term(w)]


def _best_term(sentence, keywords):
    """在句子里找最长的、像术语的词来挖空。"""
    pool = [w for w in _term_pool(keywords) if w in sentence]
    if pool:
        return max(pool, key=lambda w: (len(w), keywords.get(w, 0)))
    # 退一步：允许 2 字，但必须真的在关键词表里
    cands = [w for w in keywords if w in sentence and len(w) >= 2 and w not in WEAK_TERMS]
    if cands:
        return max(cands, key=lambda w: (len(w), keywords.get(w, 0)))
    return None


def build_quiz(plan, day, n=3, seed=None):
    """从当天任务块里挖空出题；不够就从全文里补。"""
    rnd = random.Random(seed if seed is not None else f"{plan['course']}-{day}-v1")
    keyword_map = {w: 1 for w in plan.get("keywords", [])}

    day_blocks = []
    for d in plan["schedule"]:
        if d["day"] == day:
            day_blocks = d["blocks"]
            break

    # 找到块正文：schedule 里没存正文，从 source_text 重新切
    cands, kw_full = _build_candidates(plan["source_text"], plan.get("level", "once"))
    kw = kw_full or keyword_map

    titles = [b["title"] for b in day_blocks] or [c["title"] for c in cands]
    pool_blocks = [c for c in cands if c["title"] in titles] or cands

    all_terms = [w for w in sorted(kw, key=lambda w: -kw[w])
                 if _is_clean_term(w)][:80]

    questions = []
    used = set()

    def make_from(block):
        sents = [s.strip() for s in SENT_RE.findall(block["body"]) if len(s.strip()) >= 16]
        rnd.shuffle(sents)
        for s in sents:
            term = _best_term(s, kw)
            if not term or term in used or term not in s:
                continue
            q_text = s.replace(term, "____", 1)
            if len(q_text) < 12:
                continue
            distractors = [t for t in all_terms
                           if t != term and t not in s and len(t) >= 2]
            # 优先选长度接近的，看起来才像同一层的概念
            near = [t for t in distractors if abs(len(t) - len(term)) <= 1]
            if len(near) >= 3:
                distractors = near
            if len(distractors) < 3:
                continue
            picks = rnd.sample(distractors, 3)
            opts = picks + [term]
            rnd.shuffle(opts)
            used.add(term)
            return {
                "q": q_text,
                "options": opts,
                "answer": opts.index(term),
                "from": block["title"][:30],
                "hint": "出自你今天的任务块",
            }
        return None

    for b in pool_blocks:
        if len(questions) >= n:
            break
        q = make_from(b)
        if q:
            questions.append(q)

    # 数量不够就整体再来一轮
    if len(questions) < n:
        for b in cands:
            if len(questions) >= n:
                break
            q = make_from(b)
            if q:
                questions.append(q)

    # 极端兜底：判断题写成二选一
    if not questions:
        questions.append({
            "q": f"「{titles[0] if titles else plan['course']}」是本次计划里的重点块吗？",
            "options": ["是，必须看", "不是，可以放弃"],
            "answer": 0,
            "from": "计划本身",
            "hint": "它被排进了任务表",
        })

    return questions