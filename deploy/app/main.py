"""错题星球 · 服务端 API（FastAPI）

启动： uvicorn app.main:app --reload --port 8000
  /            前端交互原型
  /docs        Swagger 接口文档
  /api/...     业务接口
"""
import os
import re
import json
import time
import base64
import secrets
import datetime
import urllib.request
import urllib.parse
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .db import init_db, get_conn, jload, jdump, today, dstr, _fingerprint
from .schemas import (
    UploadPaperReq, RecognizeReq, ConfirmMistakesReq, TagUpdateReq,
    PracticeGenerateReq, SubmitAnswerReq, ReviewSubmitReq, ExportPaperReq,
    WxLoginReq, WxH5LoginReq, UploadImageReq, QuestionActionReq, SettingsUpdateReq,
    GradeFinalizeReq, QuestionGradingReq,
)
from .ai_adapter import ocr, classifier, vector
from . import ai_client
from .classify import find_duplicate_mistake, kp_path, rule_based_classify
from . import review as review_svc
from . import retrieve as retrieve_svc
from . import stats as stats_svc
from . import image_crop
from . import paper_view
from . import suggest_answer as suggest_svc
from . import grading as grading_svc

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "..", "static")
UPLOAD_DIR = os.path.join(BASE, "..", "data", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# recognize 阶段的 AI 打标结果按 ocr_id 缓存，供 confirm 在客户端未回传 tags 时复用，
# 避免「识别是 LLM 归类、入库却退化成规则打标」。进程内缓存，重启后自然回落规则。
_OCR_TAGS = {}

# recognize 的真实阶段进度（单 worker 内存态）：前端轮询 /api/recognize/status 显示分步进度，
# 不是定时动画。step/total 与下方 recognize() 中的埋点一一对应。
_RECOG_STATUS = {}
_RECOG_TOTAL = 5


def _recog(paper_id, step, stage, **extra):
    d = _RECOG_STATUS.setdefault(paper_id, {"step": 0, "total": _RECOG_TOTAL,
                                            "stage": "准备中", "started": time.time(),
                                            "done": False, "failed": False})
    if step == 1:
        # 新一轮识别（含重试）必须重置计时，否则 status 的 180s 超时兜底
        # 会把刚发起的重试误判为超时，前端立刻退回失败态。
        d.update({"started": time.time(), "done": False, "failed": False})
    d.update({"step": step, "stage": stage, "elapsed": round(time.time() - d["started"], 1)})
    d.update(extra)
    if len(_RECOG_STATUS) > 100:
        _RECOG_STATUS.clear()
        _RECOG_STATUS[paper_id] = d


app = FastAPI(title="错题星球 · 服务端 API", version="1.0.0",
              description="拍照录入 → AI 归类 → 错题本 → 复习计划 → 举一反三题库 → 学情报告")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# 静态主包 356KB 未压缩，开启 gzip 后首屏传输量降到约 1/3
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def _static_cache_headers(request, call_next):
    """带内容 hash 的 assets 可长缓存；入口 HTML 必须 no-cache，否则发版后用户看不到新版。"""
    resp = await call_next(request)
    path = request.url.path
    if "Cache-Control" not in resp.headers:
        if path.startswith("/assets/"):
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path == "/" or path.endswith("/index.html"):
            resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.on_event("startup")
def _startup():
    init_db()
    # 真实 embedding 通道：启动时批量预热题库 / 错题 / 知识点向量，
    # 之后所有相似度计算走进程内缓存，业务请求不再逐条发远程请求。
    try:
        vector.warmup()
    except Exception as e:
        print("[AI] 预热异常（不影响服务）：%s" % e)


def ok(data, msg="ok"):
    return {"code": 0, "msg": msg, "data": data}


def fail(msg, code=400):
    raise HTTPException(status_code=code, detail={"code": code, "msg": msg, "data": None})


# ---------------------------------------------------------------- 基础 / 首页
@app.get("/api/health")
def health():
    c = get_conn()
    n = {t: c.execute(f"SELECT COUNT(*) c FROM {t}").fetchone()["c"]
         for t in ("subjects", "knowledge_points", "questions", "mistakes")}
    c.close()
    from . import ai_client
    return ok({"status": "running", "db": "sqlite", "counts": n,
               "ai_mode": "real" if ai_client.enabled() else "mock"})


@app.get("/api/ai/status")
def ai_status():
    """查看 AI 通道是真实还是 mock，以及脱敏后的配置（不暴露密钥）。"""
    from . import ai_client
    s = ai_client.snapshot()
    return ok({
        "ai": s,
        "mode": "real" if s["enabled"] else "mock",
        "hint": ("未配置 AI_BASE_URL / AI_API_KEY，OCR 与打标走本地 mock。"
                 if not s["enabled"] else
                 "已启用真实通道；识别接口传入真实试卷图片时走视觉模型，失败自动回落。"),
        "check_script": "python3 check_ai.py",
    })


@app.get("/api/subjects")
def list_subjects():
    c = get_conn()
    rows = c.execute("SELECT * FROM subjects WHERE enabled=1 ORDER BY id").fetchall()
    c.close()
    return ok([dict(r) for r in rows])


@app.get("/api/knowledge-points")
def list_kps(subject_id: Optional[int] = None, parent_id: Optional[int] = None):
    c = get_conn()
    sql, args = "SELECT * FROM knowledge_points WHERE 1=1", []
    if subject_id:
        sql += " AND subject_id=?"; args.append(subject_id)
    if parent_id is not None:
        sql += " AND parent_id IS ?" if parent_id == 0 else " AND parent_id=?"
        args.append(None if parent_id == 0 else parent_id)
    rows = c.execute(sql + " ORDER BY id", args).fetchall()
    c.close()
    return ok([{**dict(r), "related_ids": jload(r["related_ids"])} for r in rows])


@app.get("/api/me")
def me(user_id: int = 1):
    c = get_conn()
    u = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not u:
        c.close(); fail("用户不存在", 404)
    d = dict(u)
    d["intervals"] = jload(d["intervals"], [1, 3, 7, 15, 30])
    d["stats"] = {
        "total_mistakes": c.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=?", (user_id,)).fetchone()["c"],
        "week_practiced": c.execute("SELECT COUNT(*) c FROM practice_records WHERE user_id=? AND created_at>=?",
                                    (user_id, dstr(today() - datetime.timedelta(days=7)))).fetchone()["c"],
        "mastered": c.execute("SELECT COUNT(*) c FROM mistakes WHERE user_id=? AND mastery='已掌握'",
                              (user_id,)).fetchone()["c"],
    }
    c.close()
    return ok(d)


@app.get("/api/home")
def home(user_id: int = 1):
    """首页聚合：今日任务 / 薄弱知识点 / 最近录入 / 本周学情。"""
    c = get_conn()
    tasks = review_svc.get_today_tasks(c, user_id)
    # 薄弱知识点（近 30 天未掌握 + 巩固中，按错题数加权）
    kp_cnt, kp_mastery = {}, {}
    rows = c.execute("SELECT kp_ids, mastery, created_at FROM mistakes WHERE user_id=? AND created_at>=?",
                     (user_id, dstr(today() - datetime.timedelta(days=30)))).fetchall()
    for r in rows:
        for k in jload(r["kp_ids"]):
            kp_cnt[k] = kp_cnt.get(k, 0) + (2 if r["mastery"] == "未掌握" else 1)
            kp_mastery.setdefault(k, []).append(r["mastery"])
    kp_names = {r["id"]: r["name"] for r in c.execute("SELECT id,name FROM knowledge_points")}
    weak = [{"kp_id": k, "name": kp_names.get(k, str(k)), "count": v,
             "error_rate": round(sum(1 for m in kp_mastery[k] if m == "未掌握") / len(kp_mastery[k]), 2)}
            for k, v in sorted(kp_cnt.items(), key=lambda x: -x[1])[:3]]
    recent = [dict(r) for r in c.execute(
        "SELECT id,stem,subject_id,kp_ids,cause,mastery,created_at,"
        "image_url,paper_image_url,paper_image_urls,has_figure,cross_page,image_scope,image_regions "
        "FROM mistakes WHERE user_id=? ORDER BY created_at DESC, id DESC LIMIT 3",
        (user_id,)).fetchall()]
    for r in recent:
        r["kp_ids"] = jload(r["kp_ids"])
        r.update(_image_fields(r))
    summary = stats_svc.overview(c, user_id, "week")["summary"]
    c.close()
    return ok({"today": tasks, "weak_knowledge_points": weak,
               "recent_mistakes": recent, "week_summary": summary})


# ---------------------------------------------------------------- 拍照录入 / 归类
@app.get("/api/papers")
def list_papers(user_id: int = 1, limit: int = Query(30, le=100)):
    """错题本「来源」筛选的真实选项：只列出确实产生过错题的试卷。"""
    c = get_conn()
    rows = c.execute("""SELECT * FROM (
                          SELECT p.id, p.name, p.exam_date,
                                 (SELECT COUNT(*) FROM mistakes m WHERE m.paper_id=p.id) AS cnt
                          FROM papers p WHERE p.user_id=?
                        ) WHERE cnt>0 ORDER BY id DESC LIMIT ?""", (user_id, limit)).fetchall()
    c.close()
    items = []
    for r in rows:
        name = r["name"] or ""
        m = re.match(r"试卷_(\d{13})_(.+)$", name)
        label = name
        if m:
            try:
                dt = datetime.datetime.fromtimestamp(int(m.group(1)) / 1000)
                label = dt.strftime("%m/%d %H:%M") + " · " + m.group(2).replace("_", " ")
            except Exception:
                pass
        items.append({"id": r["id"], "name": name, "label": label,
                      "exam_date": r["exam_date"], "count": r["cnt"]})
    return ok(items)


@app.post("/api/papers/upload")
def upload_paper(req: UploadPaperReq):
    c = get_conn()
    # 手动圈选：每个框 = 一道要录入的错题；同 group 的框合并成一道（可跨页）
    selections = [{"page_index": s.page_index, "bbox": s.bbox, "group": s.group}
                  for s in (req.selections or [])]
    cur = c.execute("""INSERT INTO papers(user_id,name,exam_type,exam_date,image_urls,selections,crop_only,status)
                       VALUES(?,?,?,?,?,?,?, 'uploaded')""",
                    (req.user_id, req.name, req.exam_type, req.exam_date or dstr(today()),
                     jdump(req.image_urls), jdump(selections), int(bool(req.crop_only))))
    c.execute("UPDATE users SET quota_used=quota_used+1 WHERE id=?", (req.user_id,))
    c.commit()
    pid = cur.lastrowid
    c.close()
    return ok({"paper_id": pid, "status": "uploaded",
               "next": f"/api/papers/{pid}/recognize"}, "试卷已上传，等待识别")


def _paper_images(row):
    """把试卷图片读成 data URI 供视觉模型使用，返回 (data_uris, refs)。

    前端 /api/upload/image 落盘到 data/uploads/，papers.image_urls 存 /uploads/xxx；
    也兼容 http(s) 远程图片。cos://demo 等伪协议跳过（回落到 mock）。
    """
    import mimetypes
    try:
        urls = jload(row["image_urls"]) if row and row["image_urls"] else []
    except Exception:
        urls = []
    if not isinstance(urls, list):
        urls = []
    uris, refs = [], []
    for u in urls[:5]:   # 最多 5 页：跨页题通常 2 页，留足余量；与 ai_client.vision_json 上限一致
        u = str(u or "")
        blob, mime = None, "image/jpeg"
        if u.startswith("/uploads/"):
            name = os.path.basename(u)
            path = os.path.join(UPLOAD_DIR, name)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    blob = f.read()
                mime = mimetypes.guess_type(name)[0] or "image/jpeg"
        elif u.startswith(("http://", "https://")):
            try:
                with urllib.request.urlopen(u, timeout=10) as r:
                    blob = r.read()
                    mime = (r.headers.get("Content-Type") or "image/jpeg").split(";")[0]
            except Exception:
                blob = None
        else:
            continue
        if not blob or len(blob) > 8 * 1024 * 1024:
            continue
        uris.append(_vision_uri(blob, mime))
        refs.append(u)
    return uris, refs


def _vision_uri(blob, mime, max_side=1200):
    """喂给视觉模型前统一转正+压缩，显著降低订阅制通道的响应耗时。

    落盘/展示仍用原始图片（refs 不变），所以 bbox 是归一化比例坐标，
    attach_images 按原图尺寸换算裁题图不受影响。
    """
    import io
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert("RGB")
        im.thumbnail((max_side, max_side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return "data:%s;base64,%s" % (mime, base64.b64encode(blob).decode())


def _jarr(v):
    """JSON 数组字段（paper_image_urls / image_regions）安全还原成 list。"""
    try:
        a = jload(v) if isinstance(v, str) and v.strip() else v
        return a if isinstance(a, list) else []
    except Exception:
        return []


def _image_fields(d):
    """把 DB 里的图片字段统一成前端可直接用的结构（跨页题全页原图 / 区域列表）。"""
    return {
        "paper_image_urls": _jarr(d.get("paper_image_urls")),
        "image_regions": _jarr(d.get("image_regions")),
        "cross_page": bool(d.get("cross_page")),
        "has_figure": bool(d.get("has_figure")),
    }


@app.post("/api/papers/{paper_id}/recognize")
def recognize(paper_id: int, req: RecognizeReq):
    """OCR 切题 → AI 归类打标 → 返回待确认卡片（含置信度分级）。

    配置 AI_BASE_URL/AI_API_KEY 且试卷带真实图片时走视觉模型；否则回落 mock。
    """
    t0 = time.time()
    _recog(paper_id, 1, "读取试卷图片", done=False, failed=False)
    # 阶段 1：短事务读试卷信息后立刻释放连接。
    # 真实视觉模型 + LLM 可能耗时 20 秒以上，绝不能在此期间持有数据库写锁，
    # 否则并发的上传 / 入库请求会全部 database is locked。
    c = get_conn()
    p = c.execute("SELECT * FROM papers WHERE id=?", (paper_id,)).fetchone()
    c.close()
    if not p:
        fail("试卷不存在", 404)

    # 阶段 2：纯 AI 调用，不碰数据库
    data_uris, refs = _paper_images(p)
    try:
        sel_raw = p["selections"]
    except Exception:
        sel_raw = ""
    try:
        crop_only = bool(p["crop_only"])
    except Exception:
        crop_only = False
    selections = _jarr(sel_raw)
    sel_uris, sel_groups = [], []
    crop_displays, crop_refs = [], []
    if crop_only and selections and refs:
        # 前端已把每道题裁成小图，整页原图没有上传：
        # 直接把这些小图当模型输入（同 group 拼成一张），不再二次裁切。
        try:
            sel_groups = image_crop.selection_groups(selections, len(refs))
            sel_uris, crop_displays, crop_refs = image_crop.build_crop_only_images(
                refs, sel_groups, UPLOAD_DIR)
        except Exception as e:
            print("[IMG] 裁剪图处理失败，回落整卷自动切题：%s" % e)
            sel_uris, sel_groups, crop_displays, crop_refs = [], [], [], []
        if not sel_groups:
            crop_only = False
    elif selections and refs:
        # 兼容旧协议：上传整页图 + 归一化框，服务端按框裁图
        try:
            sel_uris, sel_groups = image_crop.crop_selection_images(
                refs, selections, UPLOAD_DIR)
        except Exception as e:
            print("[IMG] 圈选裁图失败，回落整卷自动切题：%s" % e)
            sel_uris, sel_groups = [], []
    selection_mode = bool(sel_groups)
    _recog(paper_id, 2, "AI 视觉切题")
    t_ocr = time.time()
    raw = ocr.cut_questions(paper_id, req.mode, images=data_uris, image_refs=refs,
                            selections=sel_groups or None,
                            selection_images=sel_uris or None)
    # 题目含几何图 / 函数图像 / 电路图时，纯文本题干是不完整的：
    # 整卷模式按 bbox 从原图裁出「整题图」；crop_only 模式题图就是上传的小图。
    _recog(paper_id, 3, "整理题目原图")
    if crop_only and sel_groups:
        raw = image_crop.attach_crop_only(raw, crop_displays, crop_refs)
    else:
        raw = image_crop.attach_images(raw, refs, paper_id, UPLOAD_DIR)
    t_cut = time.time()
    # 真实通道下 0 道题是合法结果（图片里没有错题 / 不是试卷 / AI 暂时不可用），
    # 不能因为空列表就把 ai_mode 写成 mock。
    real_channel = bool(ai_client.enabled() and data_uris)
    # 整卷题目一次 LLM 调用打标，避免 N 道题串行等待 N × 10 秒
    _recog(paper_id, 4, "知识点与错因归类")
    cls_list = classifier.classify_batch([
        {"stem": i["stem"], "my_answer": i["my_answer"], "right_answer": i["right_answer"]}
        for i in raw
    ]) if raw else []
    print("[AI] 识别耗时：视觉切题 %.1fs，LLM 打标 %.1fs，共 %d 题"
          % (t_cut - t_ocr, time.time() - t_cut, len(raw)))

    # 阶段 3：短事务一次性写库。任何异常都必须关闭连接，否则会长期持有写锁
    _recog(paper_id, 5, "写入待确认卡片")
    c = get_conn()
    try:
        c.execute("DELETE FROM ocr_questions WHERE paper_id=?", (paper_id,))
        cards = []
        for item, cls in zip(raw, cls_list):
            conf = round(min(item["ocr_confidence"], cls["confidence"]), 3)
            needs_review = conf < 0.70 or not item["right_answer"].strip()
            cur = c.execute("""INSERT INTO ocr_questions(paper_id,q_no,stem,my_answer,right_answer,
                               image_url,paper_image_url,paper_image_urls,has_figure,cross_page,
                               bbox,image_scope,image_regions,
                               ocr_confidence,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'pending')""",
                            (paper_id, item["q_no"], item["stem"], item["my_answer"],
                             item["right_answer"], item.get("image_url", ""),
                             item.get("paper_image_url", ""),
                             item.get("paper_image_urls", "[]") or "[]",
                             int(bool(item.get("has_figure"))),
                             int(bool(item.get("cross_page"))),
                             item.get("bbox", "") or "", item.get("image_scope", "none"),
                             item.get("image_regions", "[]") or "[]",
                             item["ocr_confidence"]))
            if len(_OCR_TAGS) > 500:
                _OCR_TAGS.clear()
            _OCR_TAGS[cur.lastrowid] = dict(cls)
            cards.append({
                "ocr_id": cur.lastrowid, "q_no": item["q_no"], "stem": item["stem"],
                "my_answer": item["my_answer"], "right_answer": item["right_answer"],
                "image_url": item.get("image_url", ""),
                "paper_image_url": item.get("paper_image_url", ""),
                "paper_image_urls": _jarr(item.get("paper_image_urls")),
                "image_regions": _jarr(item.get("image_regions")),
                "cross_page": bool(item.get("cross_page")),
                "page_count": len(_jarr(item.get("paper_image_urls"))) or 1,
                "has_figure": bool(item.get("has_figure")),
                "image_scope": item.get("image_scope", "none"),
                "ocr_confidence": item["ocr_confidence"],
                "handwriting_filtered": item["handwriting_filtered"],
                "tags": {**cls, "subject_name": _subject_name(c, cls["subject_id"]),
                         "kp_paths": kp_path(c, cls["kp_ids"])},
                "confidence": conf, "needs_review": needs_review,
                # 裁剪 / 圈选是用户明确指定的错题，置信度低也默认勾选
                "default_selected": (not needs_review) or selection_mode,
                "selection": selection_mode,
                "level": "high" if conf >= 0.85 else "mid" if conf >= 0.70 else "low",
            })
        c.execute("UPDATE papers SET status='recognized' WHERE id=?", (paper_id,))
        c.commit()
    finally:
        c.close()
    _recog(paper_id, _RECOG_TOTAL, "识别完成", done=True)
    return ok({"paper_id": paper_id, "paper_name": p["name"],
               "elapsed": "%.1fs" % (time.time() - t0),
               "ai_powered": real_channel,
               "ai_mode": "real" if real_channel else "mock",
               "hint": ("" if cards else
                        ("未在图片中识别到做错的题目，或本次 AI 识别超时。建议改用「裁剪题目」"
                         "逐题录入，或返回相机重拍后重试（订阅制 AI 通道偶发较慢）。"
                         if real_channel else
                         "未配置 AI 或未上传试卷图片，当前展示的是演示数据。")),
               "image_count": len(data_uris),
               "page_count": len(refs),
               "paper_image_url": refs[0] if refs else "",
               "paper_image_urls": refs,
               "count": len(cards),
               "selection_mode": selection_mode,
               "selection_count": len(sel_groups),
               "selection_box_count": len(selections),
               "crop_only": bool(crop_only and sel_groups),
               "figure_count": sum(1 for x in cards if x["has_figure"]),
               "cross_page_count": sum(1 for x in cards if x["cross_page"]),
               "cross_page_stitched": sum(1 for x in cards if x["image_scope"] == "cross_page"),
               "cropped_count": sum(1 for x in cards if x["image_scope"] in ("crop", "cross_page")),
               "cards": cards})


@app.post("/api/mistakes/confirm")
def confirm_mistakes(req: ConfirmMistakesReq):
    """批量确认入库：同题去重合并 + 生成艾宾浩斯复习计划 + 时间轴。"""
    c = get_conn()
    created, merged, skipped = [], [], []
    for it in req.items:
        row = c.execute("SELECT * FROM ocr_questions WHERE id=? AND paper_id=?",
                        (it.ocr_id, req.paper_id)).fetchone()
        if not row:
            continue
        rd = dict(row)
        if not it.selected:
            c.execute("UPDATE ocr_questions SET status='skipped' WHERE id=?", (it.ocr_id,))
            skipped.append({"ocr_id": it.ocr_id, "q_no": row["q_no"]})
            continue
        stem = it.stem or row["stem"]
        my = it.my_answer if it.my_answer is not None else row["my_answer"]
        right = it.right_answer if it.right_answer is not None else row["right_answer"]
        # 缺标准答案的题明确落 L0，不阻塞入库，也不会静默混进判定链路
        gp = grading_svc.infer_policy({"answer": right, "options": "[]",
                                      "question_type": it.question_type or ""})
        cached = _OCR_TAGS.get(it.ocr_id)
        if cached and it.subject_id is None and it.kp_ids is None:
            cls = dict(cached)   # 客户端未回传标签时，沿用识别阶段的 LLM 打标结果
        else:
            cls = rule_based_classify(stem, my, right, it.subject_id)
        kps = it.kp_ids if it.kp_ids is not None else cls["kp_ids"]
        cause = it.cause or cls["cause"]
        qtype = it.question_type or cls["question_type"]
        diff = it.difficulty or cls["difficulty"]
        subject = it.subject_id or cls["subject_id"]
        note = it.note or ""

        dup, sim = find_duplicate_mistake(c, req.user_id, stem)
        if dup:
            # 同题再次出错：若旧错题没有原图，顺手补上，避免历史数据永远缺图
            old = dict(c.execute("SELECT * FROM mistakes WHERE id=?", (dup,)).fetchone() or {})
            if (rd.get("image_url") or "") and not (old.get("image_url") or ""):
                c.execute("""UPDATE mistakes SET image_url=?, paper_image_url=?, paper_image_urls=?,
                             has_figure=?, cross_page=?, image_scope=?, image_regions=? WHERE id=?""",
                          (rd.get("image_url") or "", rd.get("paper_image_url") or "",
                           rd.get("paper_image_urls") or "[]",
                           int(rd.get("has_figure") or 0), int(rd.get("cross_page") or 0),
                           rd.get("image_scope") or "", rd.get("image_regions") or "[]", dup))
            c.execute("""UPDATE mistakes SET error_count=error_count+1, updated_at=?,
                         note=CASE WHEN ?<>'' THEN ? ELSE note END WHERE id=?""",
                      (dstr(today()), note, note, dup))
            c.execute("""UPDATE review_plans SET stage=0, consecutive_correct=0, due_date=?, status='pending'
                         WHERE mistake_id=? AND status='pending'""",
                      (dstr(today() + datetime.timedelta(days=1)), dup))
            c.execute("""INSERT INTO mistake_timeline(mistake_id,event,detail,created_at)
                         VALUES(?,?,?,?)""",
                      (dup, "同题再次出错", f"识别到重复错题（相似度 {sim}），错误次数 +1，复习间隔重置",
                       dstr(today())))
            merged.append({"mistake_id": dup, "q_no": row["q_no"],
                           "similarity": sim, "action": "合并到已有错题并重置复习计划"})
        else:
            cur = c.execute("""INSERT INTO mistakes(user_id,paper_id,q_no,question_id,stem,my_answer,
                              right_answer,subject_id,kp_ids,cause,sub_cause,question_type,difficulty,
                              mastery,error_count,note,fingerprint,grading_policy,
                              image_url,paper_image_url,paper_image_urls,has_figure,cross_page,
                              image_scope,image_regions,
                              created_at,updated_at)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?, '未掌握',1,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (req.user_id, req.paper_id, row["q_no"], None, stem, my, right,
                             subject, jdump(kps), cause, cls["sub_cause"], qtype, diff,
                             note, _fingerprint(stem), gp,
                             rd.get("image_url") or "", rd.get("paper_image_url") or "",
                             rd.get("paper_image_urls") or "[]",
                             int(rd.get("has_figure") or 0), int(rd.get("cross_page") or 0),
                             rd.get("image_scope") or "none", rd.get("image_regions") or "[]",
                             dstr(today()), dstr(today())))
            mid = cur.lastrowid
            plan_id = review_svc.create_plan(c, mid, req.user_id)
            created.append({"mistake_id": mid, "q_no": row["q_no"], "plan_id": plan_id,
                            "tags": {"subject_id": subject, "kp_ids": kps, "cause": cause,
                                     "question_type": qtype, "difficulty": diff}})
        c.execute("UPDATE ocr_questions SET status='confirmed', grading_policy=? WHERE id=?",
                  (gp, it.ocr_id))
    c.execute("UPDATE papers SET status='confirmed' WHERE id=?", (req.paper_id,))
    c.commit()
    c.close()
    return ok({"created": created, "merged": merged, "skipped": skipped,
               "summary": {"new": len(created), "deduplicated": len(merged), "skipped": len(skipped)}},
              "入库完成，复习计划已生成")


@app.patch("/api/ocr-questions/{ocr_id}")
def edit_ocr_question(ocr_id: int, payload: dict):
    """识别结果人工修正：题干 / 答案 / 补拍图形。"""
    c = get_conn()
    row = c.execute("SELECT * FROM ocr_questions WHERE id=?", (ocr_id,)).fetchone()
    if not row:
        c.close(); fail("识别题目不存在", 404)
    fields, args = [], []
    for k in ("stem", "my_answer", "right_answer", "image_url", "paper_image_url",
              "paper_image_urls", "image_scope", "image_regions", "has_figure", "cross_page"):
        if k in payload:
            fields.append(f"{k}=?"); args.append(payload[k])
    if fields:
        c.execute(f"UPDATE ocr_questions SET {','.join(fields)} WHERE id=?", args + [ocr_id])
        c.commit()
    fresh = c.execute("SELECT * FROM ocr_questions WHERE id=?", (ocr_id,)).fetchone()
    cls = rule_based_classify(fresh["stem"], fresh["my_answer"], fresh["right_answer"])
    c.close()
    return ok({"ocr_id": ocr_id, "reclassified": cls}, "已修正并重新归类")


@app.post("/api/suggest-answer")
def suggest_answer(payload: dict):
    """AI 推荐答案：只生成不写库，由用户在现有补答案弹层里核对/修改后采纳。

    入参 ocr_id 时从识别结果补题干与学生答案；也可直接传 stem / my_answer。
    """
    oid = payload.get("ocr_id")
    stem, my = str(payload.get("stem") or ""), str(payload.get("my_answer") or "")
    if oid:
        c = get_conn()
        row = c.execute("SELECT * FROM ocr_questions WHERE id=?", (int(oid),)).fetchone()
        c.close()
        if not row:
            fail("识别题目不存在", 404)
        stem = stem or (row["stem"] or "")
        my = my or (row["my_answer"] or "")
    d = suggest_svc.suggest(stem, my)
    return ok(d, "已给出 AI 参考答案，请核对后再采纳" if d["answer"]
                 else "这题信息不足，建议手动补答案")


# ---------------------------------------------------------------- 真实聚合字典 / 进度
def _kp_label(row, kid):
    if not row:
        return "知识点 " + str(kid)
    seg = [x for x in str(row["path"] or row["name"] or "").split("/") if x]
    return "·".join(seg[-2:]) if seg else str(kid)


@app.get("/api/filter-options")
def filter_options(user_id: int = 1):
    """筛选面板的真实选项：学科 / 知识点 / 错因 / 掌握度全部由用户自己的错题聚合而来。

    替换前端写死的知识点名与错因字典，新增学科、新知识点、新错因都自动出现在筛选项里。
    """
    c = get_conn()
    subs = {r["id"]: r["name"] for r in c.execute("SELECT id,name FROM subjects")}
    kps = {r["id"]: r for r in c.execute("SELECT id,name,path,subject_id FROM knowledge_points")}
    rows = c.execute("SELECT subject_id,kp_ids,cause,mastery FROM mistakes WHERE user_id=?",
                     (user_id,)).fetchall()
    sub_cnt, kp_cnt, cause_cnt, mastery_cnt = {}, {}, {}, {}
    for r in rows:
        sub_cnt[r["subject_id"]] = sub_cnt.get(r["subject_id"], 0) + 1
        for k in jload(r["kp_ids"]):
            kp_cnt[k] = kp_cnt.get(k, 0) + 1
        cause_cnt[r["cause"]] = cause_cnt.get(r["cause"], 0) + 1
        mastery_cnt[r["mastery"]] = mastery_cnt.get(r["mastery"], 0) + 1
    c.close()
    return ok({
        "subjects": [{"id": 0, "name": "全部学科", "count": len(rows)}] + [
            {"id": k, "name": subs.get(k, str(k)), "count": v}
            for k, v in sorted(sub_cnt.items())],
        "knowledge_points": [{"id": k, "name": _kp_label(kps.get(k), k), "count": v,
                              "subject_id": (kps[k]["subject_id"] if k in kps else 0)}
                             for k, v in sorted(kp_cnt.items(), key=lambda x: -x[1])],
        "causes": [{"name": k, "count": v} for k, v in
                   sorted(cause_cnt.items(), key=lambda x: -x[1])],
        "mastery": [{"name": k, "count": v} for k, v in mastery_cnt.items()],
    })


@app.get("/api/knowledge-progress")
def knowledge_progress(user_id: int = 1, limit: int = Query(12, le=50)):
    """专项突破格子的真实数据：每个知识点的掌握率与错题数，按薄弱优先排序。"""
    c = get_conn()
    kps = {r["id"]: r for r in c.execute("SELECT id,name,path,subject_id FROM knowledge_points")}
    subs = {r["id"]: r["name"] for r in c.execute("SELECT id,name FROM subjects")}
    agg = {}
    for r in c.execute("SELECT kp_ids,mastery FROM mistakes WHERE user_id=?", (user_id,)):
        for k in jload(r["kp_ids"]):
            a = agg.setdefault(k, {"count": 0, "score": 0.0, "unmastered": 0})
            a["count"] += 1
            a["score"] += stats_svc.WEIGHT.get(r["mastery"], 0.3)
            if r["mastery"] == "未掌握":
                a["unmastered"] += 1
    c.close()
    items = []
    for k, a in agg.items():
        row = kps.get(k)
        sid = row["subject_id"] if row else 0
        items.append({
            "kp_id": k, "name": _kp_label(row, k), "subject_id": sid,
            "subject": subs.get(sid, ""), "count": a["count"],
            "pct": round(a["score"] / a["count"] * 100),
            "error_rate": round(a["unmastered"] / a["count"], 2),
        })
    items.sort(key=lambda x: (x["pct"], -x["count"]))
    return ok({"total": len(items), "items": items[:limit]})


@app.get("/api/recognize/status")
def recognize_status(paper_id: int):
    """识别真实阶段进度，供等待页轮询；超过 3 分钟未完成视为失败可重试。"""
    d = dict(_RECOG_STATUS.get(paper_id, {
        "step": 0, "total": _RECOG_TOTAL, "stage": "准备中",
        "elapsed": 0, "done": False, "failed": False}))
    if not d.get("done") and d.get("elapsed", 0) > 180:
        d["failed"] = True
    return ok(d)


# ---------------------------------------------------------------- 错题本
@app.get("/api/mistakes")
def list_mistakes(user_id: int = 1, subject_id: Optional[int] = None,
                  mastery: Optional[str] = None, kp_id: Optional[int] = None,
                  cause: Optional[str] = None, source: Optional[str] = None,
                  days: Optional[int] = None, keyword: Optional[str] = None,
                  due_today: Optional[int] = None, paper_id: Optional[int] = None,
                  limit: int = Query(50, le=200)):
    c = get_conn()
    sql, args = "SELECT * FROM mistakes WHERE user_id=?", [user_id]
    if paper_id: sql += " AND paper_id=?"; args.append(paper_id)
    if subject_id: sql += " AND subject_id=?"; args.append(subject_id)
    if mastery: sql += " AND mastery=?"; args.append(mastery)
    # kp_ids 是 JSON 数组，用 json_each 精确匹配；LIKE '%3%' 会把 13/23/30 一起算进来
    if kp_id:
        sql += " AND EXISTS (SELECT 1 FROM json_each(mistakes.kp_ids) WHERE CAST(value AS INTEGER)=?)"
        args.append(kp_id)
    if cause: sql += " AND cause=?"; args.append(cause)
    if days: sql += " AND created_at>=?"; args.append(dstr(today() - datetime.timedelta(days=days)))
    if keyword:
        # 搜索范围与输入框提示一致：题干 / 试卷名 / 知识点名称
        like = "%" + keyword.strip() + "%"
        kp_hits = [r["id"] for r in c.execute(
            "SELECT id FROM knowledge_points WHERE name LIKE ?", (like,))]
        parts = ["stem LIKE ?", "paper_id IN (SELECT id FROM papers WHERE name LIKE ?)"]
        args += [like, like]
        if kp_hits:
            ph = ",".join("?" * len(kp_hits))
            parts.append("EXISTS (SELECT 1 FROM json_each(mistakes.kp_ids) "
                         "WHERE CAST(value AS INTEGER) IN (%s))" % ph)
            args += kp_hits
        sql += " AND (" + " OR ".join(parts) + ")"
    if source: sql += " AND paper_id IN (SELECT id FROM papers WHERE name LIKE ?)"; args.append(f"%{source}%")
    if due_today:
        sql += " AND id IN (SELECT mistake_id FROM review_plans WHERE status='pending' AND due_date<=?)"
        args.append(dstr(today()))
    rows = c.execute(sql + " ORDER BY created_at DESC, id DESC LIMIT ?", args + [limit]).fetchall()
    counts = {r["mastery"]: r["c"] for r in c.execute(
        "SELECT mastery, COUNT(*) c FROM mistakes WHERE user_id=? GROUP BY mastery", (user_id,))}
    items = []
    for r in rows:
        plan = c.execute("SELECT due_date,stage,status FROM review_plans WHERE mistake_id=? AND status='pending'",
                         (r["id"],)).fetchone()
        rd = dict(r)
        items.append({**rd, **_image_fields(rd), "kp_ids": jload(r["kp_ids"]),
                      "next_review": plan["due_date"] if plan else None,
                      "review_stage": plan["stage"] if plan else None})
    c.close()
    return ok({"total": len(items), "counts": counts, "filters": {
        "subject_id": subject_id, "mastery": mastery, "kp_id": kp_id,
        "cause": cause, "source": source, "days": days, "keyword": keyword,
        "kp_id": kp_id, "due_today": due_today, "paper_id": paper_id},
        "items": items})


@app.get("/api/mistakes/{mistake_id}")
def mistake_detail(mistake_id: int, user_id: int = 1):
    c = get_conn()
    m = c.execute("SELECT * FROM mistakes WHERE id=? AND user_id=?", (mistake_id, user_id)).fetchone()
    if not m:
        c.close(); fail("错题不存在", 404)
    d = dict(m)
    d.update(_image_fields(d))
    d["kp_ids"] = jload(m["kp_ids"])
    d["kp_paths"] = kp_path(c, d["kp_ids"])
    d["subject_name"] = _subject_name(c, m["subject_id"])
    d["timeline"] = [dict(r) for r in c.execute(
        "SELECT event,detail,created_at FROM mistake_timeline WHERE mistake_id=? ORDER BY id DESC",
        (mistake_id,))]
    d["review_plan"] = [dict(r) for r in c.execute(
        "SELECT * FROM review_plans WHERE mistake_id=? ORDER BY id", (mistake_id,))]
    d["analysis"] = _build_analysis(c, m)
    d["similar_questions"] = _similar_count(c, m)
    c.close()
    return ok(d)


@app.patch("/api/mistakes/{mistake_id}/tags")
def update_tags(mistake_id: int, req: TagUpdateReq, user_id: int = 1):
    c = get_conn()
    m = c.execute("SELECT id FROM mistakes WHERE id=? AND user_id=?", (mistake_id, user_id)).fetchone()
    if not m:
        c.close(); fail("错题不存在", 404)
    fields, args = [], []
    mapping = {"kp_ids": ("kp_ids", jdump(req.kp_ids) if req.kp_ids is not None else None),
               "cause": ("cause", req.cause), "question_type": ("question_type", req.question_type),
               "difficulty": ("difficulty", req.difficulty), "note": ("note", req.note)}
    for k, (col, v) in mapping.items():
        if getattr(req, k) is not None:
            fields.append(f"{col}=?"); args.append(v)
    if fields:
        c.execute(f"UPDATE mistakes SET {','.join(fields)}, updated_at=? WHERE id=?",
                  args + [dstr(today()), mistake_id])
        c.execute("""INSERT INTO mistake_timeline(mistake_id,event,detail,created_at)
                     VALUES(?,?,?,?)""", (mistake_id, "修改标签", "用户修正了 AI 归类结果", dstr(today())))
        c.commit()
    c.close()
    return ok({"mistake_id": mistake_id, "updated_fields": [f.split("=")[0] for f in fields]},
              "标签已更新，后续推题与复习将采用新标签")


# ---------------------------------------------------------------- 复习
@app.get("/api/review/today")
def review_today(user_id: int = 1):
    c = get_conn()
    d = review_svc.get_today_tasks(c, user_id)
    c.close()
    return ok(d)


@app.post("/api/review/submit")
def review_submit(req: ReviewSubmitReq):
    c = get_conn()
    r = review_svc.submit_review(c, req.user_id, req.mistake_id, req.correct,
                                 req.self_eval, req.duration)
    if not r:
        c.close(); fail("错题不存在", 404)
    c.commit(); c.close()
    return ok(r, "复习结果已回写")


# ---------------------------------------------------------------- 练习 / 题库
@app.post("/api/practice/generate")
def practice_generate(req: PracticeGenerateReq):
    c = get_conn()
    r = retrieve_svc.generate_practice(c, req.user_id, req.mistake_ids, req.kp_ids,
                                       max(1, min(req.size, 10)))
    if not r:
        c.close(); fail("没有匹配到可练习的题目，请检查知识点标签", 404)
    c.commit(); c.close()
    return ok(r, "举一反三练习已生成（答案已隐藏）")


@app.get("/api/practice/{practice_id}")
def practice_detail(practice_id: int):
    c = get_conn()
    r = retrieve_svc.get_practice(c, practice_id)
    c.close()
    if not r: fail("练习不存在", 404)
    return ok(r)


@app.post("/api/practice/submit")
def practice_submit(req: SubmitAnswerReq):
    """分层判题 + 记录流水；只有定案的判定才回写错题掌握度。"""
    c = get_conn()
    g = retrieve_svc.grade(c, req.question_id, req.answer, req.self_eval)
    if not g:
        c.close(); fail("题目不存在", 404)
    graded = g["correct"] is not None
    c.execute("""INSERT INTO practice_records(user_id,practice_id,question_id,answer,correct,
                 self_eval,duration,needs_grade,created_at) VALUES(?,?,?,?,?,?,?,?,?)""",
              (req.user_id, req.practice_id, req.question_id, req.answer,
               1 if g["correct"] else 0, req.self_eval, req.duration,
               0 if graded else 1, dstr(today())))
    mastery_change = None
    if req.mistake_id and graded:
        mastery_change = review_svc.submit_review(c, req.user_id, req.mistake_id,
                                                  bool(g["correct"]), req.self_eval, req.duration)
    c.commit(); c.close()
    return ok({**g, "mastery_change": mastery_change},
              "判题完成" if graded else "请自己核对答案")


@app.post("/api/practice/grade")
def practice_grade_finalize(req: GradeFinalizeReq):
    """自评 / 申诉回填：唯一可信结果落库，并补上（或修正）一次复习回写。"""
    c = get_conn()
    rec = c.execute("""SELECT * FROM practice_records
                       WHERE user_id=? AND practice_id=? AND question_id=?
                       ORDER BY id DESC LIMIT 1""",
                    (req.user_id, req.practice_id, req.question_id)).fetchone()
    if not rec:
        c.close(); fail("未找到答题记录", 404)
    old, pending = rec["correct"], rec["needs_grade"]
    new = 1 if req.correct else 0
    changed = bool(pending or old != new)
    c.execute("""UPDATE practice_records SET correct=?, self_eval=?, needs_grade=0 WHERE id=?""",
              (new, req.reason or "", rec["id"]))
    mastery_change = None
    if req.mistake_id and changed:
        mastery_change = review_svc.submit_review(c, req.user_id, req.mistake_id,
                                                  req.correct, req.reason, req.duration)
    c.commit(); c.close()
    return ok({"correct": req.correct, "reason": req.reason, "corrected": changed,
               "mastery_change": mastery_change},
              "已按你的判断修正" if changed else "判定未变化")


@app.post("/api/questions/{qid}/key-points")
def prepare_question_grading(qid: int, req: QuestionGradingReq):
    """入库时一次性预生成采分点并定层；支持人工核定后覆盖（运行时不现拆）。"""
    c = get_conn()
    q = c.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
    if not q:
        c.close(); fail("题目不存在", 404)
    policy = req.grading_policy or grading_svc.infer_policy(q, q["grading_policy"] or None)
    pts, need_material = [], False
    generated = False
    if req.key_points is not None:
        pts = [str(x).strip() for x in req.key_points if str(x).strip()]
    elif policy == "L3":
        generated = True
        pts, need_material = grading_svc.generate_key_points(
            q["stem"], q["answer"], q["question_type"] or "")
    material = req.material if req.material is not None else (q["material"] or "")
    c.execute("""UPDATE questions SET grading_policy=?, key_points=?, material=? WHERE id=?""",
              (policy, jdump(pts), material, qid))
    c.commit(); c.close()
    return ok({"question_id": qid, "grading_policy": policy, "key_points": pts,
               "generated": generated, "material_needed": need_material,
               "material": material},
              "采分点已生成，建议人工核对" if generated else "判定配置已保存")


@app.get("/api/questions")
def list_questions(kp_id: Optional[int] = None, subject_id: Optional[int] = None,
                   difficulty: Optional[int] = None, limit: int = 30):
    c = get_conn()
    sql, args = "SELECT * FROM questions WHERE 1=1", []
    if kp_id: sql += " AND kp_ids LIKE ?"; args.append(f"%{kp_id}%")
    if subject_id: sql += " AND subject_id=?"; args.append(subject_id)
    if difficulty: sql += " AND difficulty=?"; args.append(difficulty)
    rows = c.execute(sql + " ORDER BY id LIMIT ?", args + [limit]).fetchall()
    c.close()
    return ok([{**dict(r), "kp_ids": jload(r["kp_ids"]), "options": jload(r["options"]),
                "tags": jload(r["tags"])} for r in rows])


# ---------------------------------------------------------------- 题库题目操作 / 用户设置
@app.get("/api/questions/favorites")
def list_favorites(user_id: int = 1):
    c = get_conn()
    rows = c.execute("""SELECT q.* FROM question_favorites f
                        JOIN questions q ON q.id=f.question_id
                        WHERE f.user_id=? ORDER BY f.id DESC LIMIT 50""", (user_id,)).fetchall()
    c.close()
    return ok([{**dict(r), "kp_ids": jload(r["kp_ids"]), "options": jload(r["options"]),
                "tags": jload(r["tags"])} for r in rows])


@app.post("/api/questions/{question_id}/favorite")
def toggle_favorite(question_id: int, req: QuestionActionReq):
    c = get_conn()
    try:
        q = c.execute("SELECT id FROM questions WHERE id=?", (question_id,)).fetchone()
        if not q:
            fail("题目不存在", 404)
        if req.cancel:
            c.execute("DELETE FROM question_favorites WHERE user_id=? AND question_id=?",
                      (req.user_id, question_id))
        else:
            c.execute("INSERT OR IGNORE INTO question_favorites(user_id,question_id) VALUES(?,?)",
                      (req.user_id, question_id))
        c.commit()
    finally:
        c.close()
    return ok({"question_id": question_id, "favorited": not req.cancel})


@app.get("/api/questions/{question_id}/hint")
def question_hint(question_id: int):
    c = get_conn()
    q = c.execute("SELECT * FROM questions WHERE id=?", (question_id,)).fetchone()
    if not q:
        c.close(); fail("题目不存在", 404)
    kps = kp_path(c, jload(q["kp_ids"]))
    c.close()
    analysis = (q["analysis"] or "").strip()
    # 只给思路、不给最终答案：取解析前半段，太长则截断
    if analysis:
        hint = analysis[:100] + ("…" if len(analysis) > 100 else "")
    else:
        hint = "先回忆「%s」的定义与常用公式，再把已知条件逐一代入推导。" % (
            (kps[0] if kps else "对应知识点"))
    return ok({"question_id": question_id, "hint": hint, "kp_paths": kps})


@app.post("/api/questions/{question_id}/to-mistake")
def question_to_mistake(question_id: int, req: QuestionActionReq):
    """把练习/题库里做错的题真正写入错题本，并建立艾宾浩斯复习计划。"""
    c = get_conn()
    try:
        q = c.execute("SELECT * FROM questions WHERE id=?", (question_id,)).fetchone()
        if not q:
            fail("题目不存在", 404)
        old = c.execute("SELECT id FROM mistakes WHERE user_id=? AND question_id=?",
                        (req.user_id, question_id)).fetchone()
        if old:
            return ok({"mistake_id": old["id"], "created": False}, "该题已在错题本")
        kp_ids = jload(q["kp_ids"])
        cur = c.execute("""INSERT INTO mistakes(user_id,q_no,question_id,stem,my_answer,right_answer,
                           subject_id,kp_ids,cause,question_type,difficulty,mastery,error_count,
                           fingerprint,created_at,updated_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?, '未掌握', 1, ?,?,?)""",
                        (req.user_id, str(question_id), question_id, q["stem"], "", q["answer"],
                         q["subject_id"], jdump(kp_ids), "思路卡壳", q["question_type"],
                         q["difficulty"], _fingerprint(q["stem"]), dstr(today()), dstr(today())))
        mid = cur.lastrowid
        c.execute("INSERT INTO mistake_timeline(mistake_id,event,detail) VALUES(?,?,?)",
                  (mid, "加入错题本", "来自举一反三练习 / 题库"))
        review_svc.create_plan(c, mid, req.user_id)
        c.commit()
    finally:
        c.close()
    return ok({"mistake_id": mid, "created": True}, "已加入错题本并生成复习计划")


@app.get("/api/me/settings")
def get_settings(user_id: int = 1):
    c = get_conn()
    r = c.execute("SELECT settings FROM user_settings WHERE user_id=?", (user_id,)).fetchone()
    c.close()
    return ok(jload(r["settings"], {}) if r else {})


@app.patch("/api/me/settings")
def update_settings(req: SettingsUpdateReq):
    c = get_conn()
    try:
        row = c.execute("SELECT settings FROM user_settings WHERE user_id=?", (req.user_id,)).fetchone()
        s = jload(row["settings"], {}) if row else {}
        s[req.key] = req.value
        c.execute("""INSERT INTO user_settings(user_id,settings,updated_at)
                     VALUES(?,?,datetime('now','localtime'))
                     ON CONFLICT(user_id) DO UPDATE SET settings=excluded.settings,
                     updated_at=excluded.updated_at""", (req.user_id, jdump(s)))
        c.commit()
    finally:
        c.close()
    return ok(s, "设置已保存")


# ---------------------------------------------------------------- 报告 / 导出
@app.get("/api/report")
def report(user_id: int = 1, period: str = "week"):
    c = get_conn()
    d = stats_svc.overview(c, user_id, period)
    c.close()
    return ok(d)


@app.post("/api/export/paper")
def export_paper(req: ExportPaperReq):
    c = get_conn()
    d = retrieve_svc.export_paper(c, req.user_id, req.mistake_ids, req.kp_ids,
                                  req.include_answer, req.title)
    c.close()
    # 服务端直出可打印页：微信内置浏览器 / iOS 不触发前端 <a download>，打开链接即可打印
    token = paper_view.store(d, req.sharecode)
    d["print_url"] = "/api/paper/view?token=" + token
    if req.sharecode:
        d["print_url"] += "&sharecode=" + urllib.parse.quote(req.sharecode)
    return ok(d, "组卷成功，已生成可打印试卷")


@app.get("/api/paper/view")
def paper_view_page(token: str, sharecode: Optional[str] = None):
    rec = paper_view.get(token)
    if not rec:
        return HTMLResponse('<meta charset="utf-8"><p>试卷链接已过期，请返回组卷页重新生成。</p>',
                            status_code=404)
    share = rec.get("share") or sharecode or ""
    return HTMLResponse(paper_view.render(rec["data"], share),
                        headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- 微信能力
@app.post("/api/wx/login")
def wx_login(req: WxLoginReq):
    """wx.login -> code2session -> 建立会话。

    未配置 WX_APPID / WX_SECRET 时走演示模式，方便本地开发；
    生产环境从 .env 注入，并把 token 换成 JWT / Redis 会话。
    """
    appid = os.getenv("WX_APPID", "")
    secret = os.getenv("WX_SECRET", "")
    if not appid or not secret:
        return ok({
            "openid": "demo_openid_001", "token": secrets.token_urlsafe(24),
            "user_id": 1, "is_new": False, "mode": "demo",
            "hint": "未配置 WX_APPID/WX_SECRET，当前为演示登录",
        })
    url = ("https://api.weixin.qq.com/sns/jscode2session?appid=" + appid +
           "&secret=" + secret + "&js_code=" + req.code + "&grant_type=authorization_code")
    try:
        with urllib.request.urlopen(url, timeout=6) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        fail("微信接口调用失败: " + str(e), 502)
    if "openid" not in data:
        fail("微信登录失败: " + str(data.get("errmsg", "unknown")), 401)
    openid = data["openid"]
    c = get_conn()
    u = c.execute("SELECT id FROM users WHERE openid=?", (openid,)).fetchone()
    if u:
        uid = u["id"]
        is_new = False
    else:
        uid = c.execute("""INSERT INTO users(openid,nickname,grade,textbook_version)
                           VALUES(?,?,?,?)""", (openid, "新同学", "高二", "人教版")).lastrowid
        is_new = True
    c.commit()
    c.close()
    return ok({"openid": openid, "token": secrets.token_urlsafe(24),
               "user_id": uid, "is_new": is_new, "mode": "wechat"})


@app.post("/api/wx/h5-login")
def wx_h5_login(req: WxH5LoginReq):
    """H5 端登录（uni-app 一码双端新增）。

    两种模式：
      1) 游客会话（默认）：无需任何微信资质，openid 固定为 h5_guest_001，
         方便 H5 端本地联调与演示；生产环境请改为按设备/手机号生成唯一 ID。
      2) 微信网页授权：配置环境变量 WX_H5_APPID / WX_H5_SECRET 并传入
         snsapi_base 授权回调的 code，走 sns/oauth2/access_token 换 openid。
         需已备案域名 + 认证服务号或微信开放平台网站应用。
    """
    appid = os.getenv("WX_H5_APPID", "")
    secret = os.getenv("WX_H5_SECRET", "")
    openid, mode, hint = "h5_guest_001", "guest", ""

    if req.code and appid and secret:
        url = ("https://api.weixin.qq.com/sns/oauth2/access_token?appid=" + appid +
               "&secret=" + secret + "&code=" + req.code + "&grant_type=authorization_code")
        try:
            with urllib.request.urlopen(url, timeout=6) as r:
                data = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            fail("微信网页授权接口调用失败: " + str(e), 502)
        if "openid" not in data:
            fail("微信网页授权失败: " + str(data.get("errmsg", "unknown")), 401)
        openid, mode = data["openid"], "wechat-oauth"
    else:
        hint = "未配置 WX_H5_APPID/WX_H5_SECRET 或未提供 code，当前为 H5 游客会话"

    c = get_conn()
    u = c.execute("SELECT id FROM users WHERE openid=?", (openid,)).fetchone()
    if u:
        uid, is_new = u["id"], False
    else:
        uid = c.execute("""INSERT INTO users(openid,nickname,grade,textbook_version)
                           VALUES(?,?,?,?)""", (openid, "H5 同学", "高二", "人教版")).lastrowid
        is_new = True
    c.commit()
    c.close()
    return ok({"openid": openid, "token": secrets.token_urlsafe(24),
               "user_id": uid, "is_new": is_new, "mode": mode, "hint": hint})


@app.post("/api/upload/image")
def upload_image(req: UploadImageReq):
    """小程序拍照图 base64 上传。生产环境替换为 COS 直传 + 签名 URL。"""
    raw = req.data or ""
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[1] if "," in raw else raw
    try:
        blob = base64.b64decode(raw)
    except Exception:
        fail("图片 base64 非法", 400)
    if not blob:
        fail("图片内容为空", 400)
    if len(blob) > 8 * 1024 * 1024:
        fail("图片超过 8MB，请压缩后上传", 413)
    name = re.sub(r"[^a-zA-Z0-9_.-]", "_", req.name or "paper.jpg")
    # 多页并发上传时毫秒时间戳会撞车 → 加随机后缀，避免第 2 页覆盖第 1 页
    name = f"{int(time.time() * 1000)}_{secrets.token_hex(4)}_{name}"
    # 手机相册常带 EXIF Orientation（如 6），视觉模型不会自动旋转，
    # 直接发原字节会造成版面理解偏差；4032×3024 大图还会让识别变成 60s+。
    # 落盘前统一转正 + 限长边 2000 + JPEG 压缩，兼顾识别准确率、延迟与存储。
    try:
        import io
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert("RGB")
        if max(im.size) > 2000:
            im.thumbnail((2000, 2000), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=88, optimize=True)
        out = buf.getvalue()
        if out and len(out) < len(blob) * 1.1:
            blob = out
            name = os.path.splitext(name)[0] + ".jpg"
    except Exception:
        pass  # 非图片或处理失败时保留原字节，不影响原有流程
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(blob)
    public = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    return ok({"url": public + "/uploads/" + name, "path": "/uploads/" + name,
               "name": name, "size": len(blob), "storage": "local"}, "图片已保存")


# ---------------------------------------------------------------- 内部工具
def _subject_name(c, subject_id):
    r = c.execute("SELECT name FROM subjects WHERE id=?", (subject_id,)).fetchone()
    return r["name"] if r else "未分类"


def _build_analysis(c, m):
    """优先取题库解析，否则基于相似题 + 错因生成分步解析。"""
    th = vector.thresholds()
    best, best_sim = None, 0.0
    for q in c.execute("SELECT * FROM questions WHERE subject_id=?", (m["subject_id"],)):
        sim = vector.similarity(m["stem"], q["stem"])
        if sim > best_sim:
            best, best_sim = q, sim
    matched = bool(best and best_sim > th["analysis_ref"])
    steps = []
    if matched:
        steps.append({"step": 1, "text": f"思路定位：本题与题库「{best['source']}」同类，"
                                          f"考查知识点 {jload(best['kp_ids'])}。"})
        steps.append({"step": 2, "text": best["analysis"]})
    else:
        steps.append({"step": 1, "text": "本题解析待补充，可点「举一反三」查看同类题的标准解法。"})
    steps.append({"step": len(steps) + 1,
                  "text": f"正确答案：{m['right_answer'] or '待补充'}；"
                          f"你的答案：{m['my_answer'] or '未作答'}。"})
    steps.append({"step": len(steps) + 1,
                  "text": f"易错提醒：本题错因归类为「{m['cause']}」，"
                          f"复习时请重点检查这一环节，不要只背答案。"})
    return {"source": "题库解析 + 错因提示" if matched else "错因提示",
            "reference_similarity": round(best_sim, 3), "steps": steps}


def _similar_count(c, m):
    kps = jload(m["kp_ids"])
    th = vector.thresholds()["similar_exclude"]
    n = 0
    for q in c.execute("SELECT id,stem,kp_ids,difficulty FROM questions WHERE subject_id=?",
                       (m["subject_id"],)):
        if set(jload(q["kp_ids"])) & set(kps) and abs(q["difficulty"] - m["difficulty"]) <= 1:
            if vector.similarity(q["stem"], m["stem"]) < th:
                n += 1
    return n


# ---------------------------------------------------------------- 前端页面
@app.get("/")
def index():
    """uni-app H5 产物首页（hash 路由，所有页面都落在 / 上）"""
    path = os.path.join(STATIC, "index.html")
    if not os.path.exists(path):
        return ok({"hint": "H5 产物未放置到 static/，接口仍可通过 /docs 访问"})
    return FileResponse(path)


@app.get("/prototype")
def prototype():
    """早期独立高保真原型，离线自包含，便于对比查看"""
    return FileResponse(os.path.join(STATIC, "prototype.html"))


@app.get("/favicon.ico")
def favicon():
    """浏览器自动请求；缺文件会在控制台留下 404 噪音。"""
    p = os.path.join(STATIC, "favicon.ico")
    if not os.path.isfile(p):
        return Response(status_code=204)
    return FileResponse(p, media_type="image/x-icon")


# uni-app 构建的 JS/CSS 全在 /assets 下；hash 路由不需要 SPA fallback
ASSETS_DIR = os.path.join(STATIC, "assets")
if os.path.isdir(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


# 上传的图片（生产环境改由 COS / CDN 提供）
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
