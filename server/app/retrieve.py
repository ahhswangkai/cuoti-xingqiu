"""题库检索：举一反三召回、组卷、判题。

召回策略（对应设计方案 §6.3）：
  知识点硬过滤 → 难度 ±1 → 排除近 30 天做过 → 排除与原题高度相似
  → 按「知识点覆盖 + 难度梯度 + 区分度 + 文本差异」重排 → 由易到难 + 末题迁移变式
"""
import datetime
from .db import jload, jdump, today, dstr
from .ai_adapter import vector
from . import grading as grading_svc


def _jarr(v):
    """跨页题的 JSON 数组字段安全还原成 list。"""
    try:
        a = jload(v) if isinstance(v, str) and v.strip() else v
        return a if isinstance(a, list) else []
    except Exception:
        return []


def _targets(conn, user_id, mistake_ids, kp_ids):
    stems, diffs, kp_weight, subj_ids = [], [], {}, set()
    if mistake_ids:
        qs = ",".join("?" * len(mistake_ids))
        rows = conn.execute(f"SELECT * FROM mistakes WHERE user_id=? AND id IN ({qs})",
                            [user_id] + list(mistake_ids)).fetchall()
        for r in rows:
            stems.append(r["stem"])
            diffs.append(r["difficulty"])
            subj_ids.add(r["subject_id"])
            for k in jload(r["kp_ids"]):
                kp_weight[k] = kp_weight.get(k, 0) + (3 if r["mastery"] == "未掌握" else 1)
    for k in kp_ids:
        kp_weight[k] = kp_weight.get(k, 0) + 2
    if not kp_weight:
        rows = conn.execute("""SELECT kp_ids, difficulty, subject_id FROM mistakes
                               WHERE user_id=? AND mastery='未掌握' LIMIT 5""", (user_id,)).fetchall()
        for r in rows:
            diffs.append(r["difficulty"])
            subj_ids.add(r["subject_id"])
            for k in jload(r["kp_ids"]):
                kp_weight[k] = kp_weight.get(k, 0) + 3
    if kp_ids and not subj_ids:
        qs = ",".join("?" * len(kp_ids))
        for r in conn.execute(f"SELECT subject_id FROM knowledge_points WHERE id IN ({qs})",
                              list(kp_ids)):
            subj_ids.add(r["subject_id"])
    return stems, (sum(diffs) / len(diffs) if diffs else 3.0), kp_weight, subj_ids


def _related_kps(conn, kp_weight):
    related = {}
    ids = list(kp_weight.keys())
    if not ids:
        return related
    qs = ",".join("?" * len(ids))
    for r in conn.execute(f"SELECT id, related_ids FROM knowledge_points WHERE id IN ({qs})", ids):
        for k in jload(r["related_ids"]):
            related[int(k)] = related.get(int(k), 0) + 1
    for k in ids:
        related.pop(k, None)
    return related


def generate_practice(conn, user_id, mistake_ids=None, kp_ids=None, size=5):
    mistake_ids, kp_ids = mistake_ids or [], kp_ids or []
    orig_stems, avg_diff, kp_weight, subj_ids = _targets(conn, user_id, mistake_ids, kp_ids)
    if not kp_weight and not subj_ids:
        return None
    all_questions = list(conn.execute("SELECT * FROM questions").fetchall())
    # 真实 embedding 下逐题发 HTTP 会拖垮接口；这里一次批量预热，rank 内全部命中缓存
    vector.prefetch([q["stem"] for q in all_questions] + list(orig_stems), mark_broken=False)

    def rank(recent, diff_tol, strict=True):
        scored = []
        for q in all_questions:
            qk = set(jload(q["kp_ids"]))
            overlap = len(qk & set(kp_weight.keys()))
            if (strict and overlap == 0) or q["id"] in recent:
                continue
            # 兜底级：知识点在题库暂无覆盖时，退到同学科召回，避免整批候选被排空
            if not strict and subj_ids and q["subject_id"] not in subj_ids:
                continue
            if abs(q["difficulty"] - avg_diff) > diff_tol:
                continue
            sim = max([vector.similarity(q["stem"], s) for s in orig_stems], default=0.0)
            if sim > vector.thresholds()["exclude_original"]:  # 排除原题重现，按向量口径取阈值
                continue
            kp_score = overlap / max(1, len(qk)) * 0.45
            diff_score = (1 - min(1, abs(q["difficulty"] - avg_diff) / 3)) * 0.20
            disc_score = (1 - min(1, abs((q["correct_rate"] or 0.6) - 0.60) / 0.60)) * 0.20
            text_score = (1 - sim) * 0.15
            scored.append((round(kp_score + diff_score + disc_score + text_score, 4), q))
        scored.sort(key=lambda x: (-x[0], x[1]["difficulty"]))
        return [q for _, q in scored[:size]]

    # 分级放宽：优先排除近 30 天做过的题；候选不足时依次缩短窗口、放宽难度带，
    # 最后一级按同学科兜底，保证冷门知识点 / 题库覆盖不足时也能推出题。
    picked = []
    for window, tol, strict in ((30, 1.6, True), (7, 2.0, True),
                                (0, 2.6, True), (0, 5.0, False)):
        recent = set() if window == 0 else {r["question_id"] for r in conn.execute(
            "SELECT question_id FROM practice_records WHERE user_id=? AND created_at>=?",
            (user_id, dstr(today() - datetime.timedelta(days=window)))).fetchall()}
        picked = rank(recent, tol, strict)
        if len(picked) >= min(size, 3):
            break
    if not picked:
        return None

    # 末题替换为「关联知识点」迁移变式题（若有）
    related = _related_kps(conn, kp_weight)
    if related and picked:
        cand = [q for q in conn.execute("SELECT * FROM questions").fetchall()
                if set(jload(q["kp_ids"])) & set(related.keys())
                and q["id"] not in [x["id"] for x in picked]]
        if cand:
            cand.sort(key=lambda q: abs(q["difficulty"] - avg_diff))
            picked[-1] = cand[0]

    picked.sort(key=lambda q: q["difficulty"])
    if not picked:
        return None
    title = "举一反三练习" if mistake_ids else "知识点专项练习"
    cur = conn.execute("""INSERT INTO practices(user_id,title,question_ids,source)
                          VALUES(?,?,?,?)""",
                       (user_id, title, jdump([q["id"] for q in picked]),
                        "错题知识点：" + ",".join(map(str, kp_weight.keys()))))
    practice_id = cur.lastrowid
    return {
        "practice_id": practice_id, "title": title,
        "size": len(picked), "estimated_minutes": len(picked) * 2,
        "target_kp_ids": list(kp_weight.keys()), "avg_difficulty": round(avg_diff, 2),
        "questions": [_public(q, i) for i, q in enumerate(picked, 1)],
    }


def _public(q, idx, include_answer=False):
    d = {
        "no": idx, "question_id": q["id"], "stem": q["stem"],
        "options": jload(q["options"]), "question_type": q["question_type"],
        "difficulty": q["difficulty"], "kp_ids": jload(q["kp_ids"]),
        "source": q["source"],
    }
    if include_answer:
        d.update({"answer": q["answer"], "analysis": q["analysis"]})
    return d


def get_practice(conn, practice_id, include_answer=False):
    p = conn.execute("SELECT * FROM practices WHERE id=?", (practice_id,)).fetchone()
    if not p:
        return None
    ids = jload(p["question_ids"])
    qs = ",".join("?" * len(ids))
    rows = conn.execute(f"SELECT * FROM questions WHERE id IN ({qs})", ids).fetchall()
    by_id = {r["id"]: r for r in rows}
    return {
        "practice_id": p["id"], "title": p["title"], "source": p["source"],
        "questions": [_public(by_id[i], n, include_answer) for n, i in enumerate(ids, 1) if i in by_id],
    }


def _norm(v):
    """兼容旧调用：归一化走 grading.canon（全角/Unicode 数学符号一并处理）。"""
    return grading_svc.canon(v)


def grade(conn, question_id, answer, self_eval=None):
    """四层路由判题；correct=None 表示不机判、待用户自评/申诉定案。"""
    q = conn.execute("SELECT * FROM questions WHERE id=?", (question_id,)).fetchone()
    if not q:
        return None
    mode, correct, hits, reason, degraded = grading_svc.judge(conn, q, answer)
    # 自评只在不机判的层级生效，不能覆盖客观题的规则判定
    if self_eval and mode == "needs_answer":
        mode, correct, degraded = "self_eval", self_eval == "完全会", False
    return {
        "question_id": question_id, "correct": correct, "mode": mode,
        "policy": grading_svc.infer_policy(q, q["grading_policy"] or None),
        "hits": hits, "reason": reason, "degraded": degraded,
        "key_points": jload(q["key_points"] or "[]", []),
        "answer": q["answer"], "analysis": q["analysis"],
    }


def export_paper(conn, user_id, mistake_ids=None, kp_ids=None, include_answer=False, title="错题重做卷"):
    """组卷：按筛选条件取错题，输出可直接渲染成 PDF 的结构。"""
    sql = "SELECT * FROM mistakes WHERE user_id=?"
    args = [user_id]
    if mistake_ids:
        sql += " AND id IN (" + ",".join("?" * len(mistake_ids)) + ")"
        args += list(mistake_ids)
    if kp_ids:
        sql += " AND (" + " OR ".join(["kp_ids LIKE ?"] * len(kp_ids)) + ")"
        args += [f'%{k}%' for k in kp_ids]
    sql += " ORDER BY subject_id, difficulty, id"
    rows = conn.execute(sql, args).fetchall()
    # 打印页与前端列表都要显示可读的知识点名，而不是内部 ID
    kp_label = {}
    for k in conn.execute("SELECT id,name,path FROM knowledge_points"):
        seg = str(k["path"] or k["name"] or "").split("/")
        seg = [x for x in seg if x]
        kp_label[k["id"]] = "·".join(seg[-2:]) if seg else str(k["id"])
    items = []
    for i, r in enumerate(rows, 1):
        d = dict(r)   # 兼容未迁移的老库：缺图片列时按空处理
        item = {
            "no": i, "mistake_id": r["id"], "stem": r["stem"],
            "question_type": r["question_type"], "difficulty": r["difficulty"],
            "kp_ids": jload(r["kp_ids"]), "cause": r["cause"],
            "kp_names": [kp_label.get(k, str(k)) for k in jload(r["kp_ids"])],
            "image_url": d.get("image_url") or "",
            "paper_image_url": d.get("paper_image_url") or "",
            "paper_image_urls": _jarr(d.get("paper_image_urls")),
            "image_regions": _jarr(d.get("image_regions")),
            "has_figure": bool(d.get("has_figure")),
            "cross_page": bool(d.get("cross_page")),
            "image_scope": d.get("image_scope") or "none",
            "answer_space": 3 if r["question_type"] in ("解答", "证明") else 1,
        }
        if include_answer:
            item.update({"right_answer": r["right_answer"], "my_answer": r["my_answer"]})
        items.append(item)
    return {"title": title, "generated_at": dstr(today()), "count": len(items),
            "include_answer": include_answer, "items": items}
