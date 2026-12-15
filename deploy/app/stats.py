"""学情报告聚合：总览 / 学科雷达 / 错因分布 / 正确率趋势 / 薄弱排行 / 建议。"""
import datetime
from .db import jload, today, dstr

WEIGHT = {"未掌握": 0.30, "巩固中": 0.65, "已掌握": 1.00}


def overview(conn, user_id, period="week"):
    days = {"week": 7, "month": 30, "term": 120}.get(period, 7)
    since = dstr(today() - datetime.timedelta(days=days))
    all_m = conn.execute("SELECT * FROM mistakes WHERE user_id=?", (user_id,)).fetchall()
    mastered = [m for m in all_m if m["mastery"] == "已掌握"]
    recs = conn.execute("SELECT * FROM practice_records WHERE user_id=? AND created_at>=?",
                        (user_id, since)).fetchall()
    accuracy = round(sum(r["correct"] for r in recs) / len(recs), 3) if recs else 0.0

    # 学科掌握度
    subs = {r["id"]: r["name"] for r in conn.execute("SELECT id,name FROM subjects")}
    by_sub = {}
    for m in all_m:
        by_sub.setdefault(m["subject_id"], []).append(m)
    radar = []
    for sid, ms in by_sub.items():
        score = round(sum(WEIGHT.get(x["mastery"], 0.3) for x in ms) / len(ms) * 100)
        radar.append({"subject_id": sid, "subject": subs.get(sid, str(sid)),
                      "score": score, "mistakes": len(ms)})
    radar.sort(key=lambda x: x["subject_id"])

    # 错因分布
    causes = {}
    for m in all_m:
        causes[m["cause"]] = causes.get(m["cause"], 0) + 1
    cause_dist = [{"cause": k, "count": v} for k, v in
                  sorted(causes.items(), key=lambda x: -x[1])]

    # 近 6 周正确率趋势
    trend = []
    for w in range(6):
        start = today() - datetime.timedelta(days=(5 - w) * 7)
        end = start + datetime.timedelta(days=7)
        rs = [r for r in conn.execute(
            "SELECT correct FROM practice_records WHERE user_id=? AND created_at>=? AND created_at<?",
            (user_id, dstr(start), dstr(end))).fetchall()]
        trend.append({"week": f"第{w + 1}周" if w < 5 else "本周",
                      "accuracy": round(sum(x["correct"] for x in rs) / len(rs), 3) if rs else None,
                      "count": len(rs)})

    # 薄弱排行（按掌握度得分升序，取前 3）
    weak = sorted(radar, key=lambda x: x["score"])[:3]
    for i, w in enumerate(weak, 1):
        kps = {}
        for m in by_sub.get(w["subject_id"], []):
            for k in jload(m["kp_ids"]):
                kps[k] = kps.get(k, 0) + 1
        w["rank"] = i
        w["top_kp_ids"] = [k for k, _ in sorted(kps.items(), key=lambda x: -x[1])[:2]]

    top_cause = cause_dist[0]["cause"] if cause_dist else "概念不清"
    top_weak = weak[0]["subject"] if weak else "数学"
    advice = (f"本周「{top_cause}」类错题占比最高（{cause_dist[0]['count'] if cause_dist else 0} 题），"
              f"且集中在{top_weak}。建议每天安排 5 分钟限时专项训练，"
              f"并在录入时准确勾选错因标签，以便系统生成针对性练习。")

    return {
        "period": period,
        "summary": {
            "total_mistakes": len(all_m), "mastered": len(mastered),
            "mastery_rate": round(len(mastered) / len(all_m), 3) if all_m else 0,
            "practiced": len(recs), "accuracy": accuracy,
            "pending_review": conn.execute(
                "SELECT COUNT(*) c FROM review_plans WHERE user_id=? AND status='pending'",
                (user_id,)).fetchone()["c"],
        },
        "radar": radar,
        "cause_distribution": cause_dist,
        "accuracy_trend": trend,
        "weak_ranking": weak,
        "advice": advice,
    }
