"""复习引擎：艾宾浩斯计划 + 掌握度三态流转。"""
import datetime
from .db import today, dstr, jload

INTERVALS = [1, 3, 7, 15, 30]
UP = {"未掌握": "巩固中", "巩固中": "已掌握", "已掌握": "已掌握"}
DOWN = {"未掌握": "未掌握", "巩固中": "未掌握", "已掌握": "巩固中"}


def _jarr(v):
    """跨页题的 JSON 数组字段安全还原成 list。"""
    try:
        a = jload(v) if isinstance(v, str) and v.strip() else v
        return a if isinstance(a, list) else []
    except Exception:
        return []



def create_plan(conn, mistake_id, user_id, intervals=None):
    intervals = intervals or INTERVALS
    row = conn.execute("SELECT id FROM review_plans WHERE mistake_id=? AND status='pending'",
                       (mistake_id,)).fetchone()
    if row:
        return row["id"]
    due = today() + datetime.timedelta(days=intervals[0])
    cur = conn.execute("""INSERT INTO review_plans(mistake_id,user_id,stage,due_date,status)
                          VALUES(?,?,?,?, 'pending')""",
                       (mistake_id, user_id, 0, dstr(due)))
    conn.execute("""INSERT INTO mistake_timeline(mistake_id,event,detail,created_at)
                    VALUES(?,?,?,?)""",
                 (mistake_id, "生成复习计划", f"艾宾浩斯第 1 次复习安排在 {dstr(due)}", dstr(today())))
    return cur.lastrowid


def get_today_tasks(conn, user_id):
    rows = conn.execute("""
        SELECT p.id plan_id, p.stage, p.due_date, p.consecutive_correct,
               m.id mistake_id, m.stem, m.subject_id, m.kp_ids, m.cause,
               m.mastery, m.difficulty, m.error_count, m.question_type,
               m.image_url, m.paper_image_url, m.paper_image_urls,
               m.has_figure, m.cross_page, m.image_scope, m.image_regions
        FROM review_plans p JOIN mistakes m ON m.id = p.mistake_id
        WHERE p.user_id=? AND p.status='pending' AND p.due_date <= ?
        ORDER BY p.due_date ASC, m.error_count DESC
    """, (user_id, dstr(today()))).fetchall()
    tasks = []
    for r in rows:
        due = datetime.date.fromisoformat(r["due_date"])
        d = dict(r)   # 兼容未迁移的老库：缺列时按空处理
        tasks.append({
            "plan_id": r["plan_id"], "mistake_id": r["mistake_id"],
            "stem": r["stem"], "subject_id": r["subject_id"],
            "kp_ids": jload(r["kp_ids"]), "cause": r["cause"],
            "mastery": r["mastery"], "difficulty": r["difficulty"],
            "error_count": r["error_count"], "question_type": r["question_type"],
            "image_url": d.get("image_url") or "",
            "paper_image_url": d.get("paper_image_url") or "",
            "paper_image_urls": _jarr(d.get("paper_image_urls")),
            "image_regions": _jarr(d.get("image_regions")),
            "has_figure": bool(d.get("has_figure")),
            "cross_page": bool(d.get("cross_page")),
            "image_scope": d.get("image_scope") or "none",
            "due_date": r["due_date"], "stage": r["stage"],
            "overdue_days": max(0, (today() - due).days),
            "priority": "已逾期" if due < today() else "今日待复习",
        })
    total = conn.execute("SELECT COUNT(*) c FROM review_plans WHERE user_id=? AND status='pending'",
                         (user_id,)).fetchone()["c"]
    done_today = conn.execute("""SELECT COUNT(*) c FROM mistake_timeline
                                 WHERE date(created_at)=date('now','localtime')
                                   AND event LIKE '复习%'""").fetchone()["c"]
    return {
        "date": dstr(today()),
        "pending_count": len(tasks),
        "total_planned": total,
        "completed_today": done_today,
        "completion_rate": round(done_today / max(1, done_today + len(tasks)), 2),
        "tasks": tasks,
    }


def submit_review(conn, user_id, mistake_id, correct, self_eval=None, duration=0, intervals=None):
    """答对晋级、答错回退；回写掌握度、复习计划与时间轴。"""
    intervals = intervals or INTERVALS
    m = conn.execute("SELECT * FROM mistakes WHERE id=? AND user_id=?", (mistake_id, user_id)).fetchone()
    if not m:
        return None
    p = conn.execute("SELECT * FROM review_plans WHERE mistake_id=? AND status='pending'",
                     (mistake_id,)).fetchone()
    if not p:
        create_plan(conn, mistake_id, user_id, intervals)
        p = conn.execute("SELECT * FROM review_plans WHERE mistake_id=? AND status='pending'",
                         (mistake_id,)).fetchone()

    stage, cc = p["stage"], p["consecutive_correct"]
    mastery = m["mastery"]
    errs = m["error_count"]

    if correct:
        cc += 1
        stage += 1
        if stage >= len(intervals):
            status, due, mastery = "archived", None, "已掌握"
            detail = "连续答对，已完成全部复习间隔，标记「已掌握」并归档"
        else:
            status = "pending"
            due = dstr(today() + datetime.timedelta(days=intervals[stage]))
            if cc >= 2 and mastery != "已掌握":
                mastery = UP[mastery]
            detail = f"第 {stage + 1} 次复习答对，下次复习 {due}"
        event = "复习答对"
    else:
        cc = 0
        stage = max(0, stage - 1)
        status = "pending"
        due = dstr(today() + datetime.timedelta(days=intervals[0]))
        errs += 1
        mastery = DOWN[mastery]
        detail = f"第 {stage + 1} 次复习答错，回退间隔，掌握度降为「{mastery}」"
        event = "复习仍出错"

    conn.execute("""UPDATE review_plans SET stage=?, due_date=?, status=?, consecutive_correct=?
                    WHERE id=?""", (stage, due, status, cc, p["id"]))
    conn.execute("""UPDATE mistakes SET mastery=?, error_count=?, updated_at=?
                    WHERE id=?""", (mastery, errs, dstr(today()), mistake_id))
    conn.execute("""INSERT INTO mistake_timeline(mistake_id,event,detail,created_at)
                    VALUES(?,?,?,?)""", (mistake_id, event, detail, dstr(today())))
    return {
        "mistake_id": mistake_id, "mastery": mastery, "stage": stage,
        "consecutive_correct": cc, "due_date": due, "plan_status": status,
        "error_count": errs, "detail": detail,
    }
