"""判题四层路由：按「答案空间是否封闭」分层，不按题型标签一刀切。

L0 无标准答案   → 不机判，转用户自评
L1 选择题       → 归一化后严格全等
L2 短确定答案   → 归一化 + 数值/单位/书写等价，严格（不做语义宽容）
L3 多采分点/开放文本 → 录题时预生成 key_points，答题时 LLM 逐点判定，用户可申诉

判定结果会驱动 review.submit_review 的晋级/归档，假阳性代价最大，
因此 L3 的 LLM 输出要被 hits 校验，且超时/失败一律降级为「待用户核对」，
绝不静默判对。
"""
import json
import os
import re

from .db import jload
from . import ai_client

# ---------------------------------------------------------------- 分层推断
_TAG_WORDS = re.compile(r"顶点|区间|极大|极小|最大值|最小值|增区间|减区间")


def infer_policy(q, override=None):
    """从答案结构自动推断层级，允许人工用 grading_policy 覆盖。"""
    if override in ("L0", "L1", "L2", "L3"):
        return override
    ans = str(q["answer"] or "").strip()
    if not ans:
        return "L0"
    if jload(q["options"]):
        return "L1"
    qt = str(q["question_type"] or "")
    if qt == "选择" and re.fullmatch(r"[A-Da-d]", ans):
        return "L1"
    if (";" in ans or "；" in ans or len(ans) >= 40 or _TAG_WORDS.search(ans)
            or qt in ("阅读", "简答", "论述")):
        return "L3"
    return "L2"


# ---------------------------------------------------------------- 归一化
def canon(v):
    """全角/Unicode 数学符号、空白与装饰标点归一，供规则判定使用。"""
    out = []
    for ch in str(v or "").strip():
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:          # 全角 ASCII → 半角
            out.append(chr(code - 0xFEE0))
        elif ch in ("−", "–", "—", "﹣", "－"):
            out.append("-")
        elif ch == "²":
            out.append("^2")
        elif ch == "³":
            out.append("^3")
        elif ch in "₀₁₂₃₄₅₆₇₈₉":       # 化学式下标 → 普通数字
            out.append(str("₀₁₂₃₄₅₆₇₈₉".index(ch)))
        else:
            out.append(ch)
    s = "".join(out).upper()
    # 保留半角小数点（3 与 3.0 要做数值等价），只删中文/全角标点与装饰符
    return re.sub(r"[\s，,。；;：:＝=（）()\[\]{}、]", "", s)


def _numunit(s):
    """拆出 (数值, 单位/后缀)：1 m/s² / 1M/S2 / 3.0 → 可比。"""
    t = re.sub(r"[一-鿿]+", "", s)          # 剥掉「通径」「约」「顶点」等中文注释/标签
    t = re.sub(r"^[A-Z](?=[+-]?\d)", "", t)  # x=2 ↔ 2
    m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)([A-Z/^0-9+\-]*)", t)
    if not m:
        return None
    return (float(m.group(1)), m.group(2).replace("^", ""))


def equivalent(answer, std):
    """L2 严格等价：不做语义宽容，只抹平书写差异。"""
    a, s = canon(answer), canon(std)
    if not a or not s:
        return False
    if a == s:
        return True
    na, ns = _numunit(a), _numunit(s)
    return na is not None and ns is not None and na == ns


def _rule_grade(answer, std, policy):
    a, s = canon(answer), canon(std)
    if not a:
        return False
    if a == s:
        return True
    return policy == "L2" and equivalent(answer, std)


# ---------------------------------------------------------------- L3 采分点
_GEN_SYS = """你是题库标注助手。把一道题的标准答案拆成 3~6 个「采分点」：
每个采分点是学生必须答到的一个独立结论/数值/坐标/表达式，用最简短的字符串表示，
去掉「顶点」「最大值」等标签词与解释性文字。
严格输出 JSON：{"key_points":["...","..."],"material_needed":true/false}
material_needed 仅在题干依赖一段阅读原文/图表才能作答时为 true。
采分点只写结论本身，不要把多个结论合并成一项，不要输出解析过程。"""


def generate_key_points(stem, answer, question_type=""):
    """离线预生成采分点（入库时调用一次）；返回 (list, needs_material)。"""
    user = ("题型：%s\n题干：%s\n标准答案：%s"
            % (question_type or "解答", stem, answer))
    r = ai_client.chat_json(_GEN_SYS, user, temperature=0.1)
    pts = [str(x).strip() for x in (r.get("key_points") or []) if str(x).strip()]
    # 去掉标签词，避免 LLM 拆出「顶点」这种两字词被当作采分点
    pts = [_TAG_WORDS.sub("", p).strip(" ·:：()（）") for p in pts]
    pts = [p for p in pts if p and not re.fullmatch(r"[一-鿿]{1,2}", p)]
    return pts[:6], bool(r.get("material_needed"))


_JUDGE_SYS = """你是严格的判题助手。给定题目、标准答案的采分点列表、学生答案，
逐个采分点判断学生是否「答到」，再给总判定。
规则：
1. 全角减号−、全角括号与半角等价；空格、单位写法差异不算错。
2. 坐标必须数值对一致，但出现顺序无关；(3,0) 与 (0,3) 不同。
3. 每个采分点都答到才算 correct=true；缺任意一点即为 false。
4. 不得因为「意思差不多」就宽容：时态、数值、符号、系数必须一致。
5. reason 用一句简短中文说明差在哪，不要复述题目。
严格输出 JSON：{"hits":[true/false,...],"correct":true/false,"reason":"..."}
hits 的长度必须等于采分点个数。"""


def _llm_judge(stem, answer, key_points, material=""):
    user = ("题目：%s\n%s采分点：%s\n学生答案：%s"
            % (stem, ("阅读原文：%s\n" % material) if material else "",
               json.dumps(key_points, ensure_ascii=False), answer))
    raw = ai_client.chat(
        [{"role": "system", "content": _JUDGE_SYS}, {"role": "user", "content": user}],
        temperature=0.1,
        _timeout=int(os.getenv("AI_GRADE_TIMEOUT", "25")), _retries=0,
    )
    return ai_client.extract_json(raw)


def _point_hit(point, answer):
    """降级时的规则采分点比对：归一化后包含即算答到（仅作提示，不定案）。"""
    p, a = canon(point), canon(answer)
    return bool(p) and p in a


def judge(conn, q, answer, key_points=None):
    """统一入口：返回 (mode, correct|None, hits, reason, degraded)。

    correct=None 表示「不机判 / 待用户核对」，submit 与回填接口据此决定是否
    触发 submit_review，保证唯一可信结果只回写一次。
    """
    policy = infer_policy(q, q["grading_policy"] if "grading_policy" in q.keys() else None)
    std = str(q["answer"] or "")
    pts = key_points if key_points is not None else jload(
        q["key_points"] if "key_points" in q.keys() else "[]", [])
    if policy == "L0":
        return "needs_answer", None, [], "这题还没有标准答案，请自己核对", False
    if policy in ("L1", "L2"):
        return ("auto" if policy == "L1" else "strict",
                _rule_grade(answer, std, policy), [], "", False)

    # L3：没有采分点时退回规则采分点比对 + 自评，不硬上 LLM
    if not pts:
        hits = [_point_hit(p, answer) for p in _fallback_points(std)]
        return "needs_answer", None, hits, "这题要点还没准备好，请自己核对", True
    material = str(q["material"] or "") if "material" in q.keys() else ""
    try:
        r = _llm_judge(q["stem"], answer, pts, material)
        hits = [bool(x) for x in (r.get("hits") or [])][:len(pts)]
        while len(hits) < len(pts):
            hits.append(False)
        # 服务端兜底：LLM 说对但采分点命中不足半数时不采纳（防幻觉假阳性），
        # 又留有余地给「答案有多种等价写法」的题（如解析式的因式分解形式）。
        correct = (bool(r.get("correct")) and bool(hits)
                   and sum(hits) * 2 >= len(hits))
        reason = str(r.get("reason") or "").strip()[:120]
        return "llm", correct, hits, reason, False
    except Exception as e:
        hits = [_point_hit(p, answer) for p in pts]
        return "needs_answer", None, hits, "AI 判定暂不可用，请自己核对（%s）" % type(e).__name__, True


def _fallback_points(std):
    """没有预生成采分点时，按并列分隔符粗拆标准答案，仅用于提示。"""
    parts = re.split(r"[;；,，]", std)
    return [p.strip() for p in parts if p.strip()][:6]
