"""端到端链路演示：跑一遍「拍照 → 归类 → 入库 → 复习 → 推题 → 判题 → 报告」。

用法：先启动服务（uvicorn app.main:app --port 8000），再执行 python3 demo_flow.py
"""
import os
import sys
import json
import requests

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
S = requests.Session()
S.headers.update({"Content-Type": "application/json"})


def call(method, path, payload=None, title=""):
    url = BASE + path
    try:
        r = S.request(method, url, json=payload, timeout=10)
    except requests.exceptions.RequestException as e:
        print(f"\n无法连接服务 {BASE}：{e}\n请先执行： uvicorn app.main:app --port 8000")
        sys.exit(1)
    try:
        body = r.json()
    except ValueError:
        print(f"[{method}] {path} 返回非 JSON：{r.text[:200]}")
        sys.exit(1)
    if r.status_code >= 400 or body.get("code") not in (0, None):
        print(f"✗ {method} {path} -> HTTP {r.status_code} {body}")
        sys.exit(1)
    data = body.get("data", body)
    if title:
        print(f"\n{'─' * 66}\n▶ {title}\n{'─' * 66}")
    return data


def brief(v, n=110):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + "…"


def main():
    h = call("GET", "/api/health", title="0. 健康检查")
    print("   数据量:", h["counts"])

    home = call("GET", "/api/home?user_id=1", title="1. 首页 / 今日任务")
    t = home["today"]
    print(f"   今日待复习 {t['pending_count']} 题，完成率 {t['completion_rate']}")
    print("   薄弱知识点:", [(w["name"], w["count"]) for w in home["weak_knowledge_points"]])
    for x in t["tasks"][:3]:
        print(f"     · [{x['priority']}] #{x['mistake_id']} {brief(x['stem'], 40)}")

    up = call("POST", "/api/papers/upload", {
        "user_id": 1, "name": "12月月考_数学_第2页", "exam_type": "月考",
        "image_urls": ["cos://demo/paper_math_p2.jpg"]}, title="2. 上传试卷")
    pid = up["paper_id"]
    print("   paper_id =", pid)

    rec = call("POST", f"/api/papers/{pid}/recognize", {"user_id": 1, "mode": "整卷扫描"},
               title="3. OCR 切题 + AI 自动归类")
    print(f"   切出 {rec['count']} 道题：")
    for c in rec["cards"]:
        tg = c["tags"]
        print(f"     · 第{c['q_no']}题 置信度 {c['confidence']} ({c['level']}) "
              f"默认勾选={c['default_selected']}")
        print(f"       {tg['subject_name']} / {[k['name'] for k in tg['kp_paths']]} / "
              f"{tg['cause']} / {tg['question_type']} / 难度{tg['difficulty']}")
    low = [c for c in rec["cards"] if c["needs_review"]][0]
    print(f"   ⚠ 低置信度题 第{low['q_no']}题 需人工核对")

    call("PATCH", f"/api/ocr-questions/{low['ocr_id']}", {
        "right_answer": "|AB| 最小值为 4（通径）",
        "stem": "如图，抛物线 y²=4x 的焦点为 F，过 F 的直线交抛物线于 A、B，求弦长 |AB| 的最小值。"
    }, title="4. 人工补拍/补全低置信度题，并重新归类")
    print("   已补全正确答案与几何描述")

    items = []
    for c in rec["cards"]:
        sel = c["default_selected"] or c["ocr_id"] == low["ocr_id"]
        it = {"ocr_id": c["ocr_id"], "selected": sel}
        if c["ocr_id"] == low["ocr_id"]:
            it["right_answer"] = "|AB| 最小值为 4（通径）"
        items.append(it)
    res = call("POST", "/api/mistakes/confirm", {"user_id": 1, "paper_id": pid, "items": items},
               title="5. 确认入库（同题去重 + 生成复习计划）")
    print("   ", res["summary"])
    for m in res["merged"]:
        print(f"     ♻ 第{m['q_no']}题 命中同题 #{m['mistake_id']}，相似度 {m['similarity']}，{m['action']}")
    for m in res["created"]:
        print(f"     ✓ 第{m['q_no']}题 新建错题 #{m['mistake_id']}，复习计划 #{m['plan_id']}")

    lst = call("GET", "/api/mistakes?user_id=1&mastery=未掌握&limit=5", title="6. 错题本（多维筛选）")
    print("   掌握度分布:", lst["counts"], " 本次筛出", lst["total"], "条")

    mid = lst["items"][0]["id"]
    det = call("GET", f"/api/mistakes/{mid}?user_id=1", title=f"7. 错题详情 #{mid}")
    print("   知识点路径:", [k["path"] for k in det["kp_paths"]])
    print("   错因:", det["cause"], " 掌握度:", det["mastery"], " 错误次数:", det["error_count"])
    print("   解析步骤:", len(det["analysis"]["steps"]), "步， 同类题:", det["similar_questions"], "道")
    print("   时间轴:", [x["event"] for x in det["timeline"]])

    tasks = call("GET", "/api/review/today?user_id=1", title="8. 今日复习任务")
    print("   待复习", tasks["pending_count"], "题，其中逾期",
          sum(1 for x in tasks["tasks"] if x["overdue_days"] > 0), "题")

    # 选一道题库覆盖充足的错题（知识点 3 = 二次函数图像与性质）演示完整 5 题小练
    practice_mid = next((x["id"] for x in lst["items"] if 3 in x["kp_ids"]), 1)
    pr = call("POST", "/api/practice/generate", {"user_id": 1, "mistake_ids": [practice_mid], "size": 5},
              title=f"9. 举一反三（基于错题 #{practice_mid} 召回题库）")
    print(f"   {pr['title']} 共 {pr['size']} 题，目标知识点 {pr['target_kp_ids']}，"
          f"平均难度 {pr['avg_difficulty']}")
    for q in pr["questions"]:
        print(f"     {q['no']}. [难度{q['difficulty']}] {brief(q['stem'], 48)}")
    assert all("answer" not in q for q in pr["questions"]), "练习列表不应返回答案"

    q0 = pr["questions"][0]
    bank = call("GET", "/api/questions?subject_id=1&limit=50")
    ans = next((q["answer"] for q in bank if q["id"] == q0["question_id"]), "B")
    sub = call("POST", "/api/practice/submit", {
        "user_id": 1, "practice_id": pr["practice_id"], "question_id": q0["question_id"],
        "answer": ans, "duration": 95, "mistake_id": practice_mid}, title="10. 提交答案（判题 + 回写掌握度）")
    print(f"   判题方式={sub['mode']} 结果={'正确' if sub['correct'] else '错误'}")
    print("   掌握度变化:", brief(sub["mastery_change"], 160))

    rv = call("POST", "/api/review/submit", {"user_id": 1, "mistake_id": mid, "correct": True,
                                            "duration": 88}, title="11. 复习打卡（答对晋级）")
    print("   ", rv["detail"], " 当前掌握度:", rv["mastery"])

    rep = call("GET", "/api/report?user_id=1&period=week", title="12. 学情报告")
    print("   总览:", brief(rep["summary"]))
    print("   学科雷达:", [(r["subject"], r["score"]) for r in rep["radar"]])
    print("   错因 TOP3:", [(c["cause"], c["count"]) for c in rep["cause_distribution"][:3]])
    print("   6 周正确率:", [r["accuracy"] for r in rep["accuracy_trend"]])
    print("   建议:", brief(rep["advice"], 100))

    paper = call("POST", "/api/export/paper", {"user_id": 1,
                                               "include_answer": False, "title": "错题重做卷（隐藏答案）"},
                 title="13. 组卷导出")
    print(f"   生成 {paper['count']} 题，含答案={paper['include_answer']}，"
          f"首题留白行数={paper['items'][0]['answer_space'] if paper['items'] else 0}")

    print(f"\n{'=' * 66}\n全链路跑通 ✓  接口文档：{BASE}/docs   原型：{BASE}/\n{'=' * 66}")


if __name__ == "__main__":
    main()
