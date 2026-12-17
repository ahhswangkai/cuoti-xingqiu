"""AI 推荐答案：为缺标准答案的错题生成「参考答案」，只生成、不写库。

产品约定：
- 显式标注来源为 AI，绝不冒充卷面上老师的批改答案；采纳权在用户。
- 只给填空式最终答案，不给解题过程，避免孩子写对了却被一大段解析判错。
- 题干信息不足（需要看图、需要阅读原文、条件缺失）时返回空答案 + 原因，不硬编。
- 由前端填入现有「编辑题干 / 补正确答案」弹层，用户核对或修改后走 PATCH 通路落库。
"""
import re
from . import ai_client

SYSTEM = """你是 K12 作业辅导助手，任务是为一道错题推荐一个「参考答案」。

严格要求：
1. 只给该题空格里应填的最终答案，不要解题过程、不要讲解、不要 markdown，不超过 20 个字。
2. 选择题只给选项字母（A/B/C/D）。
3. 坐标、区间、公式等用最简形式；多个要点用分号分隔。符号统一用半角，减号用 - 。
4. 「学生答案」只是参考，说明他错在哪里，绝对不要照抄。
5. 若题干信息不足（必须看图、需要阅读原文材料、条件缺失、题意不明），answer 必须返回空字符串，
   并在 reason 里用一句中文说明缺什么，不要猜测、不要编答案。
6. 严格输出 JSON：{"answer":"最终答案或空串","reason":"一句话依据，或为何无法作答"}，不要其它文字。"""

MAX_LEN = 40


def _clean(s):
    """兜底清洗：模型偶尔仍会吐过程/代码块，这里只保留可当答案的短文本。"""
    s = str(s or "").strip()
    s = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", s).strip()
    s = next((x.strip() for x in s.splitlines() if x.strip()), "")
    s = re.sub(r"^(答案|正确答案|参考答案|答|结果为|最终答案)\s*[:：是]?\s*", "", s)
    return s.strip()


def suggest(stem, my_answer=""):
    """返回 {answer, reason, source, ok}；answer 为空表示这题不适合 AI 补答案。"""
    stem = str(stem or "").strip()
    if not stem:
        return {"answer": "", "reason": "题干为空，无法推荐答案", "source": "ai", "ok": False}
    user = ("题目：%s\n学生写错的答案：%s（仅供参考，不要照抄）\n请推荐正确答案。"
            % (stem[:800], str(my_answer or "")[:200] or "未作答"))
    try:
        out = ai_client.chat_json(SYSTEM, user)
    except Exception as e:
        return {"answer": "", "reason": "AI 暂时没能给出答案，请稍后重试或手动补：%s" % str(e)[:80],
                "source": "ai", "ok": False}
    if not isinstance(out, dict):
        return {"answer": "", "reason": "AI 返回的格式不对，建议手动补答案", "source": "ai", "ok": False}
    ans = _clean(out.get("answer"))
    reason = str(out.get("reason") or "").strip()[:200]
    if len(ans) > MAX_LEN:
        return {"answer": "", "reason": "AI 给的是解题过程而不是填空答案，这题建议手动补",
                "source": "ai", "ok": False}
    if not ans:
        return {"answer": "", "reason": reason or "这题信息不足，AI 不敢瞎猜，建议手动补答案",
                "source": "ai", "ok": False}
    return {"answer": ans, "reason": reason, "source": "ai", "ok": True}
