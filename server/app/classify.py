"""归类引擎：学科 → 知识点 → 错因 → 题型 → 难度 → 置信度，以及同题去重。

生产替换：`rule_based_classify` 换成 LLM 结构化输出（见 ai_adapter.LLMClassifier.PROMPT_HINT），
知识点匹配换成「向量召回 + LLM 重排」三路融合；本文件其余逻辑可保留。
"""
import re
from .db import get_conn, jload, _fingerprint
from .ai_adapter import vector

DEDUP_THRESHOLD = 0.86  # 字符 bigram 默认；真实 embedding 时取 vector.thresholds()["dedup"]

SUBJECT_KEYWORDS = {
    1: ["函数", "二次函数", "不等式", "抛物线", "导数", "方程", "三角形", "向量", "数列",
        "概率", "x²", "f(x)", "解集", "顶点", "配方", "值域", "对称轴"],
    2: ["牛顿", "受力", "加速度", "摩擦力", "质量", "斜面", "电路", "电流", "电压",
        "磁场", "m/s", "kg", "动量", "匀加速", "合力"],
    3: ["配平", "氧化还原", "离子方程式", "KMnO", "HCl", "HNO", "摩尔", "电子转移",
        "化合价", "溶液", "Cl₂", "FeS", "系数"],
    4: ["默写", "古诗", "阅读", "作文", "文言", "补写", "李白", "句子"],
    5: ["the ", "though", "however", "___", "完形", "语法填空", "by the time", "findings", "context"],
    6: ["细胞", "光合", "呼吸", "遗传", "dna", "酶"],
    7: ["历史", "近代", "条约", "革命", "朝代"],
    8: ["地理", "气候", "经纬", "地貌", "洋流"],
    9: ["经济", "政治", "价值", "供求", "市场"],
}

KP_KEYWORDS = {
    3: ["顶点", "对称轴", "图像", "抛物线", "交点", "配方", "开口", "二次函数的图像"],
    4: ["解析式", "交点式", "待定系数", "过点", "求其解析式"],
    5: ["最大值", "最小值", "值域", "最值", "区间", "范围"],
    6: ["不等式", "解集", "恒成立", "< 0", "> 0", "关于 x 的不等式"],
    7: ["导数", "单调", "极值", "f'(x)", "f(x) ="],
    9: ["直线", "圆", "位置关系", "相切", "3x"],
    10: ["焦点", "弦长", "圆锥", "y²", "抛物线交于"],
    13: ["加速度", "牛顿第二定律", "合力", "拉力", "摩擦", "质量", "kg"],
    14: ["受力", "斜面", "静摩擦", "示意图", "受力分析"],
    15: ["匀加速", "位移", "运动学", "第 1s", "由静止"],
    17: ["电路", "电流", "电阻", "电压"],
    20: ["配平", "KMnO", "HNO", "化合价", "系数", "Cl₂", "FeS", "化学计量数"],
    21: ["电子转移", "转移电子", "得失电子"],
    22: ["离子方程式", "离子反应", "不可拆"],
    23: ["默写", "补写", "李白", "空缺部分"],
    24: ["阅读", "赏析", "主旨"],
    25: ["though", "however", "完形", "findings", "confirmed", "上下文"],
    26: ["by the time", "语法填空", "时态", "___ (end)"],
    27: ["细胞", "光合", "呼吸"],
}

CAUSES = ["概念不清", "计算失误", "审题偏差", "思路卡壳", "知识遗忘",
          "表达不规范", "时间不够", "完全不会"]


def _hits(text, words):
    low = str(text or "").lower()
    return sum(1 for w in words if w.lower() in low)


def detect_subject(stem, hint_subject_id=None):
    if hint_subject_id:
        return hint_subject_id, 0.99
    scores = {sid: _hits(stem, ws) for sid, ws in SUBJECT_KEYWORDS.items()}
    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        return 1, 0.45
    conf = min(0.98, 0.72 + 0.08 * scores[best])
    return best, conf


def match_knowledge_points(stem, subject_id, top_n=2):
    c = get_conn()
    try:
        rows = c.execute("SELECT * FROM knowledge_points WHERE subject_id=?", (subject_id,)).fetchall()
    finally:
        c.close()
    scored = []
    for r in rows:
        kws = KP_KEYWORDS.get(r["id"], [])
        hit = _hits(stem, kws)
        name_sim = vector.similarity(stem, r["name"] + " " + (r["path"] or ""))
        score = hit * 0.42 + name_sim * 0.58
        scored.append((score, hit, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    picked = [x for x in scored[:top_n] if x[0] > 0.20]
    if not picked and scored:
        picked = scored[:1]
    kp_ids = [int(x[2]["id"]) for x in picked]
    top_hit = picked[0][1] if picked else 0
    conf = min(0.96, 0.52 + 0.18 * top_hit + 0.12 * (picked[0][0] if picked else 0))
    return kp_ids, round(conf, 3)


def infer_cause(stem, my_answer, right_answer):
    """由「我的答案 vs 正确答案」的差异特征推断错因。"""
    my, right = str(my_answer or "").strip(), str(right_answer or "").strip()
    low = str(stem or "").lower()
    if not my or my in ("空题未作答", "未填写"):
        return "思路卡壳", ["空题/未作答"]
    if not right:
        return "完全不会", ["缺正确答案，需人工补充"]
    nums_my = set(re.findall(r"-?\d+\.?\d*", my))
    nums_right = set(re.findall(r"-?\d+\.?\d*", right))
    if re.fullmatch(r"[A-Da-d]", my) and re.fullmatch(r"[A-Da-d]", right):
        return "概念不清", ["客观题选项判断错误"]
    if nums_my & nums_right and nums_my != nums_right:
        return "计算失误", ["过程思路正确，结果数值有误"]
    if any(k in stem for k in ("最大值与最小值", "分别", "并求", "及", "和")) and (
            len(nums_my) < len(nums_right)):
        return "审题偏差", ["答案不完整，疑似漏看设问"]
    if any(k in low for k in ("the ", "though", "by the time", "___")):
        return "知识遗忘", ["语法/逻辑知识点遗忘"]
    if any(k in stem for k in ("默写", "补写", "书写", "方程式")):
        return "表达不规范", ["书写或格式不规范"]
    if nums_my != nums_right and (nums_my or nums_right):
        return "计算失误", ["答案数值与正确答案不一致"]
    return "概念不清", ["未能定位到具体差异，建议人工确认"]


def estimate_difficulty(stem, kp_ids, qtype):
    c = get_conn()
    try:
        base = 3.0
        if kp_ids:
            qs = ",".join("?" * len(kp_ids))
            rows = c.execute(f"SELECT AVG(difficulty_base) a FROM knowledge_points WHERE id IN ({qs})",
                             kp_ids).fetchone()
            base = float(rows["a"] or 3.0)
    finally:
        c.close()
    d = base
    if len(str(stem or "")) > 60:
        d += 0.4
    if any(k in str(stem) for k in ("证明", "讨论", "关于 x", "恒成立", "求实数")):
        d += 0.6
    if qtype in ("选择", "填空"):
        d -= 0.3
    return max(1, min(5, int(round(d))))


def detect_question_type(stem):
    s = str(stem or "")
    if "（　）" in s or re.search(r"[（(]\s*[）)]", s) or "下列" in s:
        return "选择"
    if "______" in s or "___" in s or "补写" in s:
        return "填空"
    if re.search(r"求(实数)?\s*[a-zA-Z]\s*的值", s) or "求实数" in s:
        return "填空"
    if "证明" in s:
        return "证明"
    return "解答"


def rule_based_classify(stem, my_answer="", right_answer="", hint_subject_id=None):
    """返回统一结构的打标结果。"""
    subject_id, subj_conf = detect_subject(stem, hint_subject_id)
    kp_ids, kp_conf = match_knowledge_points(stem, subject_id)
    cause, reasons = infer_cause(stem, my_answer, right_answer)
    qtype = detect_question_type(stem)
    difficulty = estimate_difficulty(stem, kp_ids, qtype)
    confidence = round(min(subj_conf, kp_conf, 0.97), 3)
    needs_review = confidence < 0.70 or not str(right_answer or "").strip()
    return {
        "subject_id": subject_id,
        "kp_ids": kp_ids,
        "cause": cause,
        "sub_cause": reasons[0] if reasons else "",
        "question_type": qtype,
        "difficulty": difficulty,
        "confidence": confidence,
        "needs_review": needs_review,
        "default_selected": not needs_review,
        "reason": "；".join(reasons) + f"；学科命中置信 {subj_conf}，知识点命中置信 {kp_conf}",
    }


def find_duplicate_mistake(conn, user_id, stem):
    """同题去重：> 阈值判为同一道错题，返回已有记录 id。"""
    fp = _fingerprint(stem)
    rows = conn.execute("SELECT id, stem, fingerprint FROM mistakes WHERE user_id=?", (user_id,)).fetchall()
    fps = [r["fingerprint"] or _fingerprint(r["stem"]) for r in rows]
    vector.prefetch([fp] + fps, mark_broken=False)
    th = vector.thresholds()["dedup"]
    best, best_sim = None, 0.0
    for r, other in zip(rows, fps):
        sim = vector.similarity(fp, other)
        if sim > best_sim:
            best, best_sim = r["id"], sim
    return (best, round(best_sim, 4)) if best_sim >= th else (None, round(best_sim, 4))


def kp_path(conn, kp_ids):
    if not kp_ids:
        return []
    qs = ",".join("?" * len(kp_ids))
    rows = conn.execute(f"SELECT id,name,path,subject_id FROM knowledge_points WHERE id IN ({qs})",
                        kp_ids).fetchall()
    return [{"id": r["id"], "name": r["name"], "path": r["path"], "subject_id": r["subject_id"]}
            for r in rows]
