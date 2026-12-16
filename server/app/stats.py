"""学情报告聚合：总览 / 学科雷达 / 错因分布 / 正确率趋势 / 薄弱排行 / 建议。

P0：period 对**全部**统计维度生效——错题集合、练习流水、雷达、错因、
趋势分桶、薄弱排行、待复习数与建议文案，都按同一时间窗口计算。
"""
import datetime
from .db import jload, today, dstr

WEIGHT = {"未掌握": 0.30, "巩固中": 0.65, "已掌握": 1.00}
PERIOD_LABEL = {"week": "本周", "month": "本月", "term": "本学期"}
PERIOD_DAYS = {"week": 7, "month": 30, "term": 120}


def _buckets(period, since):
    """按周期返回 (start, end, label) 分桶，趋势图与周期严格一致。"""
    out = []
    if period == "week":
        for i in range(7):
            s = since + datetime.timedelta(days=i)
            out.append((s, s + datetime.timedelta(days=1), "%d/%d" % (s.month, s.day)))
    elif period == "month":
        for i in range(5):
            s = since + datetime.timedelta(days=i * 6)
            out.append((s, s + datetime.timedelta(days=6), "第%d周" % (i + 1)))
    else:
        for i in range(4):
            s = since + datetime.timedelta(days=i * 30)
            out.append((s, s + datetime.timedelta(days=30), "第%d月" % (i + 1)))
    return out


def overview(conn, user_id, period="week"):
    period = period if period in PERIOD_DAYS else "week"
    days = PERIOD_DAYS[period]
    since = today() - datetime.timedelta(days=days)
    since_s = dstr(since)
    label = PERIOD_LABEL[period]

    # 错题与练习流水都按同一窗口取，period 才能影响所有字段
    all_m = conn.execute(
        "SELECT * FROM mistakes WHERE user_id=? AND created_at>=?", (user_id, since_s)).fetchall()
    mastered = [m for m in all_m if m["mastery"] == "已掌握"]
    recs = conn.execute("SELECT * FROM practice_records WHERE user_id=? AND created_at>=?",
                        (user_id, since_s)).fetchall()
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

    # 正确率趋势：分桶数随周期变化，直接由窗口内真实流水统计
    rows = conn.execute(
        "SELECT correct, created_at FROM practice_records WHERE user_id=? AND created_at>=?",
        (user_id, since_s)).fetchall()
    trend = []
    for s, e, name in _buckets(period, since):
        rs = [r for r in rows if dstr(s) <= str(r["created_at"]) < dstr(e)]
        trend.append({"label": name, "week": name,
                      "accuracy": round(sum(x["correct"] for x in rs) / len(rs), 3) if rs else None,
                      "count": len(rs)})

    # 薄弱排行（按掌握度得分升序，取前 3）
    weak = sorted([dict(x) for x in radar], key=lambda x: x["score"])[:3]
    for i, w in enumerate(weak, 1):
        kps = {}
        for m in by_sub.get(w["subject_id"], []):
            for k in jload(m["kp_ids"]):
                kps[k] = kps.get(k, 0) + 1
        w["rank"] = i
        w["top_kp_ids"] = [k for k, _ in sorted(kps.items(), key=lambda x: -x[1])[:2]]

    top_cause = cause_dist[0]["cause"] if cause_dist else "概念不清"
    top_weak = weak[0]["subject"] if weak else "数学"
    advice = (f"{label}「{top_cause}」类错题占比最高（{cause_dist[0]['count'] if cause_dist else 0} 题），"
              f"且集中在{top_weak}。建议每天安排 5 分钟限时专项训练，"
              f"并在录入时准确勾选错因标签，以便系统生成针对性练习。")

    return {
        "period": period,
        "period_label": label,
        "since": since_s,
        "bucket_unit": "天" if period == "week" else ("周" if period == "month" else "月"),
        "summary": {
            "total_mistakes": len(all_m), "mastered": len(mastered),
            "mastery_rate": round(len(mastered) / len(all_m), 3) if all_m else 0,
            "practiced": len(recs), "accuracy": accuracy,
            "pending_review": conn.execute(
                "SELECT COUNT(*) c FROM review_plans WHERE user_id=? AND status='pending'"
                " AND due_date>=?", (user_id, since_s)).fetchone()["c"],
        },
        "radar": radar,
        "cause_distribution": cause_dist,
        "accuracy_trend": trend,
        "weak_ranking": weak,
        "advice": advice,
    }
