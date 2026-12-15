"""AI 能力适配层：所有外部模型调用集中在这里，业务层不依赖具体实现。

双通道设计：
  - 配置了 AI_BASE_URL + AI_API_KEY（见 ai_client.py）→ 走真实云 OCR / LLM / embedding
  - 未配置，或调用失败 / 输出不合法 → 自动回落本地 mock / 规则实现

这样服务永远不会因为 AI 服务故障而 500，也便于「填 key 即生效」地平滑上线。
三个替换点：OCRAdapter.cut_questions / TextVector.encode / LLMClassifier.classify
"""
import re
import hashlib
import math
from typing import List, Dict

from . import ai_client

CAUSES = ("概念不清", "计算失误", "审题偏差", "思路卡壳", "知识遗忘",
          "表达不规范", "时间不够", "完全不会")
QTYPES = ("选择", "填空", "解答", "证明", "实验", "作文", "阅读", "听力", "计算")

# embedding 一旦失败就整进程回落到字符向量，避免两种维度混用导致余弦失真
_EMBED_BROKEN = False


class OCRAdapter:
    """图像预处理 + 版面切题。真实通道走视觉模型；未配置时返回预置演示题。"""

    CUT_SYSTEM = "你是 K12 试卷切题与 OCR 助手，只输出 JSON，不输出任何解释文字。"

    CUT_PROMPT = """请对上传的试卷图片完成「切题 + OCR」，只提取**做错的题目**
（有红笔批改、叉号、空白未答，或学生答案与印刷答案明显不一致），答对的题不要提取。

要求：
1. 按题号逐题切分，过滤手写笔迹，只保留印刷体题干；正确答案以印刷答案或批改内容为准。
2. 数学公式用 Unicode 符号或 LaTeX 还原，上下标尽量保留。
3. **题目含图形时必须保留原图**：几何图、函数图像、电路图、表格、示意图等
   无法转成文字，不要编造图形细节，在题干末尾标注「（图形见原图）」即可。
4. 用 regions 数组给出这道题所在的**每个页面区域**，按页序排列，格式：
   [{"page_index":1,"bbox":[x1,y1,x2,y2]}]
   bbox 坐标把该页图片宽和高分别归一化到 0~1000 后的整数（与真实像素无关）。
   每个 bbox 要框住该题在本页的全部内容：题干文字、配图、选项、手写作答区域，
   四周适当留白；**宽度要覆盖本页版心（通常 x 从 50 到 900 以上），不要只框左侧一小段**，
   但也不要框进相邻题目。含图题务必把图形完整框进去。
5. 同时输出兼容字段 bbox 与 page_index，取 regions 第一项的值。
6. has_figure：该题是否含图形/图像/表格（true/false）；
   cross_page：该题是否跨越两页及以上（true/false）。
7. my_answer 是学生手写作答（没有则空字符串），right_answer 是正确答案（没有则空字符串）。
8. ocr_confidence 是 0~1 的小数，表示文字识别把握程度。

严格输出 JSON 数组，不要 markdown 代码块、不要解释文字，格式：
[{"q_no":"12","stem":"...","my_answer":"...","right_answer":"...","ocr_confidence":0.95,
  "handwriting_filtered":true,"has_figure":true,"cross_page":false,
  "regions":[{"page_index":1,"bbox":[50,80,950,320]}],
  "bbox":[50,80,950,320],"page_index":1}]
"""

    CROSS_PAGE_HINT = """
【多页 / 跨页题（重要）】
- 若同一道题的文字与配图、续问、选项分在不同页（例如第 1 页题干写「图见下页」，
  第 2 页出现「Q7 (continued)」和图形），必须**合并成一道题**，不要输出两条。
- 合并后的 stem 要把各页文字拼成完整题干，末尾标注「（图形见原图）」，不要编造图形细节。
- 合并题的 regions 按页序给出**多个区域**（每页一个），并把 cross_page 置为 true；
  单页题的 regions 只有一个元素、cross_page 为 false。
- 不同题号各自独立输出，不要把整页塞进一道题。
"""

    # ---- 手动圈选模式：用户已经框好每道题，模型只负责逐框 OCR ----
    SELECT_SYSTEM = "你是 K12 试卷 OCR 助手，只输出 JSON 数组，不输出任何解释文字。"

    SELECT_PROMPT = """用户已从试卷里手动圈出 %d 道错题，本次传入 %d 张图片，
分别是全局第 %d ~ %d 道（图片顺序与题序严格一致）。每张图片就是一道题的圈选区域，
可能包含印刷题干、图形、选项、手写作答和红笔批改，也可能由多页区域拼接而成。

请逐张识别并输出 JSON 数组，长度必须等于本次图片数 %d，不要 markdown 代码块、不要解释文字。
每项字段：
 - index：全局题号（%d ~ %d），必须与图片顺序一一对应
 - q_no：图上能看清的印刷题号；看不清输出空字符串
 - stem：印刷体题干（含选项），过滤手写笔迹；数学公式用 Unicode 或 LaTeX 还原；
   含几何图/函数图像/表格/示意图时不要编造图形细节，在末尾标注「（图形见原图）」
 - my_answer：学生手写作答；没有则空字符串
 - right_answer：印刷答案或红笔批改给出的正确答案；没有则空字符串
 - has_figure：该题是否含图形/表格/示意图（true/false）
 - ocr_confidence：0~1 的文字识别把握程度
严格示例：
[{"index":1,"q_no":"12","stem":"...","my_answer":"","right_answer":"","has_figure":true,"ocr_confidence":0.92}]
"""

    def _select_prompt(self, total, start, end, count) -> str:
        return self.SELECT_PROMPT % (total, count, start, end, count, start, end)

    def _cut_prompt(self, n_pages: int) -> str:
        """单页 / 多页用不同前缀，避免单页识别被跨页规则干扰。"""
        if n_pages > 1:
            head = ("本次共上传 %d 张试卷图片，按传入顺序依次为第 1 页、第 2 页……第 %d 页"
                    "（page_index 从 1 开始）。" % (n_pages, n_pages))
            return head + self.CUT_PROMPT + self.CROSS_PAGE_HINT
        return "本次只有 1 张试卷图片（page_index 恒为 1）。\n" + self.CUT_PROMPT


    MOCK_ITEMS = [
        {
            "q_no": "12",
            "stem": "已知二次函数 y = x² − 2x − 3，求其图像与 x 轴的交点坐标及顶点坐标。",
            "my_answer": "(−1,0),(3,0)；顶点 (1,−3)",
            "right_answer": "(−1,0),(3,0)；顶点 (1,−4)",
            "ocr_confidence": 0.96,
            "handwriting_filtered": True,
            "has_figure": False, "bbox": None, "page_index": 1,
        },
        {
            "q_no": "15",
            "stem": "若不等式 x² − (a+1)x + a < 0 的解集为 (1, 3)，求实数 a 的值。",
            "my_answer": "",
            "right_answer": "a = 3",
            "image_url": "", "paper_image_url": "",
            "ocr_confidence": 0.93,
            "handwriting_filtered": True,
            "has_figure": False, "bbox": None, "page_index": 1,
        },
        {
            "q_no": "17",
            "stem": "如图，直线与抛物线交于 A、B 两点，求弦长 |AB|。（图形见原图）",
            "my_answer": "",
            "right_answer": "",
            "image_url": "", "paper_image_url": "",
            "ocr_confidence": 0.71,
            "handwriting_filtered": True,
            "has_figure": True, "bbox": [50, 420, 950, 780], "page_index": 1,
        },
    ]

    def cut_questions(self, paper_id: int, mode: str = "整卷扫描",
                      images: List[str] = None, image_refs: List[str] = None,
                      selections: List = None, selection_images: List[str] = None) -> List[Dict]:
        """images 为 data URI / http URL 列表；真实通道调用视觉模型，失败自动回落 mock。

        关键：**空数组是模型的合法回答**（图片里没有错题，或压根不是试卷），
        必须原样返回空结果，绝不能当成解析失败塞回三道演示题——否则用户
        传一张无关照片也会看到「二次函数」假题，误以为识别成功。
        只有「未启用 AI / 没有图片」的离线演示场景才返回 MOCK_ITEMS。

        传了 selections 时进入「手动圈选」模式：不再让模型自己找错题，
        而是逐框 OCR，圈几道就录几道，详见 cut_selected。
        """
        if selections:
            return self.cut_selected(paper_id, mode, selections,
                                     selection_images or [], image_refs)
        if ai_client.enabled() and images:
            try:
                prompt = self._cut_prompt(len(images))
                raw = ai_client.vision_json(self.CUT_SYSTEM, prompt, images)
                return self._normalize(raw, paper_id, mode, image_refs)
            except Exception as e:
                print("[AI] OCR 调用失败，返回空结果（不回落演示题）：%s" % e)
                return []
        return [dict(item, paper_id=paper_id, mode=mode) for item in self.MOCK_ITEMS]

    @staticmethod
    def _select_list(raw) -> List[Dict]:
        """兼容模型把数组包在对象里 / 只返回单个对象的情况。"""
        if isinstance(raw, dict):
            for k in ("items", "questions", "cards", "data", "result"):
                if isinstance(raw.get(k), list):
                    return raw[k]
            return [raw]
        return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []

    def cut_selected(self, paper_id: int, mode: str, groups: List,
                     selection_images: List[str], image_refs: List[str]) -> List[Dict]:
        """手动圈选：每个分组（= 一道题）一张小图，一图一次调用并行逐框 OCR。

        与整卷扫描的区别：
          - 不再让模型判断「哪些题做错了」，用户框出来的全部录入；
          - 结果条数恒等于分组数，模型漏答的题用占位题干补齐，绝不丢题；
          - regions 回填成用户的框，attach_images 从整卷原图裁出同款题图。
        并发而非打包成一批：多图单请求在订阅制视觉通道上极易超时，
        拆成单图后失败只影响该题，其余题目照常识别。
        """
        n = len(groups)
        raw = []
        if ai_client.enabled() and selection_images:
            # 一图一次调用 + 并行：多图打包成一批在方舟 Plan 通道极易超过视觉超时，
            # 拆成单图后单次约 15~40s，多题并发 2~3 路即可覆盖整批裁剪图。
            from concurrent.futures import ThreadPoolExecutor
            tasks = min(len(selection_images), n)

            def one(i):
                try:
                    part = ai_client.vision_json(
                        self.SELECT_SYSTEM,
                        self._select_prompt(n, i + 1, i + 1, 1),
                        [selection_images[i]])
                    return self._select_list(part)
                except Exception as e:
                    print("[AI] 圈选第 %d 题识别失败，占位保留：%s" % (i + 1, e))
                    return []

            with ThreadPoolExecutor(max_workers=3) as ex:
                parts = list(ex.map(one, range(tasks)))
            for i, part in enumerate(parts):
                if part:
                    it = dict(part[0])
                    it["index"] = i + 1   # 一图一题，强制落位，杜绝漏答串题
                    raw.append(it)
        return self._normalize_selected(raw, groups, paper_id, mode, image_refs)

    @staticmethod
    def _normalize_selected(raw, groups, paper_id, mode, image_refs) -> List[Dict]:
        """把模型逐框输出对齐到用户的圈选分组：优先 index，其次按返回顺序补空位。"""
        seq = OCRAdapter._select_list(raw)
        n = len(groups)
        by_index, placed = {}, set()
        for pos, it in enumerate(seq):
            try:
                idx = int(it.get("index"))
            except (TypeError, ValueError):
                idx = 0
            if 1 <= idx <= n and idx not in by_index:
                by_index[idx] = it
                placed.add(pos)
        # 只有「没能按 index 落位」的返回项才补进空位；
        # 已落位的不能重复占用别的题号，否则漏答的题会被上一题覆盖。
        cursor = 1
        for pos, it in enumerate(seq):
            if pos in placed:
                continue
            while cursor <= n and cursor in by_index:
                cursor += 1
            if cursor > n:
                break
            by_index[cursor] = it
            cursor += 1

        refs = [str(r or "") for r in (image_refs or [])]
        out = []
        for i, regs in enumerate(groups, 1):
            it = by_index.get(i) or {}
            stem = str(it.get("stem") or "").strip()
            placeholder = not stem
            if placeholder:
                stem = "（圈选第 %d 题）OCR 未读出文字，请点「编辑题干」补充题目内容" % i
            try:
                conf = float(it.get("ocr_confidence", 0.85))
            except (TypeError, ValueError):
                conf = 0.85
            if placeholder:
                conf = min(conf, 0.58)
            regions = [{"page_index": p, "bbox": [round(x, 1) for x in b]}
                       for p, b in regs]
            pages = {p for p, _ in regs}
            out.append({
                "q_no": str(it.get("q_no") or i),
                "stem": stem,
                "my_answer": str(it.get("my_answer") or "").strip(),
                "right_answer": str(it.get("right_answer") or "").strip(),
                # 题图由 image_crop.attach_images 按 regions 从整卷原图裁出
                "image_url": "",
                "paper_image_url": refs[0] if refs else "",
                "paper_image_urls": refs,
                "regions": regions,
                "bbox": regions[0]["bbox"],
                "page_index": regions[0]["page_index"],
                "cross_page": len(pages) > 1,
                # 圈选快照一律保留原图，前端 question-image 才会展示
                "has_figure": True,
                "ocr_confidence": round(max(0.0, min(1.0, conf)), 3),
                "handwriting_filtered": True,
                "paper_id": paper_id, "mode": mode,
                "ai_powered": True,
                "selection_mode": True,
            })
        return out

    @staticmethod
    def _parse_regions(it, n_pages):
        """把模型输出统一成 [{page_index, bbox}]；兼容旧的单 bbox/page_index 写法。"""
        regs = it.get("regions")
        if not isinstance(regs, list) or not regs:
            regs = [{"page_index": it.get("page_index", 1), "bbox": it.get("bbox")}]
        out, seen = [], set()
        for r in regs:
            if not isinstance(r, dict):
                continue
            try:
                p = int(r.get("page_index") or 1)
            except (TypeError, ValueError):
                p = 1
            p = max(1, min(p, n_pages or 1))
            b = r.get("bbox")
            if b is None:
                continue
            key = (p, str(b))
            if key in seen:
                continue
            seen.add(key)
            out.append({"page_index": p, "bbox": b})
        return out

    @staticmethod
    def _merge_cross_page(items):
        """兜底合并：模型偶尔仍把跨页题拆成两条（同题号），合成一条、区域按页序合并。"""
        merged = {}
        for it in items:
            key = it["q_no"]
            prev = merged.get(key)
            if not prev:
                merged[key] = it
                continue
            # 题干互补则拼接，重复则取较长者
            a, b = prev["stem"], it["stem"]
            if b and b not in a and a not in b:
                prev["stem"] = (a.rstrip("。；; ") + " " + b).strip()[:1600]
            elif len(b) > len(a):
                prev["stem"] = b
            for f in ("my_answer", "right_answer"):
                if not prev.get(f) and it.get(f):
                    prev[f] = it[f]
            regs = prev.get("regions") or []
            for r in it.get("regions") or []:
                if r not in regs:
                    regs.append(r)
            prev["regions"] = sorted(regs, key=lambda x: x["page_index"])
            prev["cross_page"] = bool(prev.get("cross_page")) or bool(it.get("cross_page")) \
                or len({r["page_index"] for r in prev["regions"]}) > 1
            prev["has_figure"] = bool(prev.get("has_figure")) or bool(it.get("has_figure"))
            prev["ocr_confidence"] = max(prev["ocr_confidence"], it["ocr_confidence"])
        return list(merged.values())

    @staticmethod
    def _normalize(raw, paper_id, mode, image_refs) -> List[Dict]:
        if isinstance(raw, dict):
            for k in ("items", "questions", "cards", "data", "result"):
                if isinstance(raw.get(k), list):
                    raw = raw[k]
                    break
        if not isinstance(raw, list):
            return []
        refs = [str(r or "") for r in (image_refs or [])]
        page_count = len(refs) or 1
        out = []
        for i, it in enumerate(raw):
            if not isinstance(it, dict):
                continue
            stem = str(it.get("stem") or "").strip()
            if not stem:
                continue
            try:
                conf = float(it.get("ocr_confidence", 0.85))
            except (TypeError, ValueError):
                conf = 0.85
            regions = OCRAdapter._parse_regions(it, page_count)
            first = regions[0] if regions else {"page_index": 1, "bbox": None}
            cross = bool(it.get("cross_page")) or len({r["page_index"] for r in regions}) > 1
            out.append({
                "q_no": str(it.get("q_no") or i + 1),
                "stem": stem,
                "my_answer": str(it.get("my_answer") or "").strip(),
                "right_answer": str(it.get("right_answer") or "").strip(),
                # 题目原图由 image_crop.attach_images 按 regions 从各页裁图后填充；
                # 不信任模型自己编造的 image_url，避免前端加载到无效地址。
                "image_url": "",
                "paper_image_url": refs[0] if refs else "",
                "paper_image_urls": refs,
                "regions": regions,
                "bbox": first["bbox"],
                "page_index": first["page_index"],
                "cross_page": cross,
                "has_figure": bool(it.get("has_figure", False)),
                "ocr_confidence": round(max(0.0, min(1.0, conf)), 3),
                "handwriting_filtered": bool(it.get("handwriting_filtered", True)),
                "paper_id": paper_id, "mode": mode,
                "ai_powered": True,
            })
        return OCRAdapter._merge_cross_page(out)


class TextVector:
    """题干向量：配置 AI_EMBED_MODEL 走真实 embedding，否则用字符 bigram 哈希。

    真实通道下逐题调用 embedding 会让「举一反三」产生上百次 HTTP 请求，因此：
      1. 进程内向量缓存，同一文本只算一次；
      2. 启动时 warmup() 批量预热题库 / 错题 / 知识点，业务请求零远程向量调用；
      3. prefetch() 供新题干批量入库，避免零散请求。

    生产环境可进一步落 pgvector + HNSW；接口保持不变。
    """
    DIM = 96
    _CACHE = {}          # text -> vector，仅缓存真实 embedding
    _MAX_CACHE = 4000

    @classmethod
    def real(cls):
        """当前是否使用真实 embedding（决定相似度阈值的口径）。"""
        return not _EMBED_BROKEN and ai_client.embed_enabled()

    @classmethod
    def thresholds(cls):
        """真实 embedding 与字符 bigram 的数值分布不同，业务阈值按模式取值。

        实测 doubao-embedding-vision 余弦：同一题改写 0.93，同知识点不同题
        0.50~0.65，跨学科 0.29；字符 bigram 的分布则低得多。
        """
        if cls.real():
            return {"dedup": 0.90, "exclude_original": 0.82,
                    "analysis_ref": 0.60, "similar_exclude": 0.90}
        return {"dedup": 0.86, "exclude_original": 0.82,
                "analysis_ref": 0.35, "similar_exclude": 0.90}

    @classmethod
    def prefetch(cls, texts, mark_broken=True):
        """批量预热向量缓存。失败时可选不置降级标志，允许后续请求重试。"""
        global _EMBED_BROKEN
        if not cls.real():
            return
        todo, seen = [], set()
        for t in texts or []:
            k = str(t or "")
            if k and k not in cls._CACHE and k not in seen:
                seen.add(k)
                todo.append(k)
        if not todo:
            return
        try:
            vecs = ai_client.embed_batch(todo)
            if not vecs or len(vecs) != len(todo):
                raise ai_client.AIError("批量向量返回条数不匹配")
            if len(cls._CACHE) + len(todo) > cls._MAX_CACHE:
                cls._CACHE.clear()
            cls._CACHE.update(zip(todo, vecs))
        except Exception as e:
            if mark_broken:
                _EMBED_BROKEN = True
            print("[AI] 批量 embedding 失败，回落字符向量：%s" % e)

    @classmethod
    def warmup(cls):
        """启动时一次性预热，之后所有 similarity 都命中本地缓存。"""
        if not cls.real():
            return
        try:
            from .db import get_conn
            c = get_conn()
            texts = []
            for r in c.execute("SELECT stem FROM questions"):
                texts.append(r["stem"])
            for r in c.execute("SELECT stem, fingerprint FROM mistakes"):
                texts.append(r["stem"])
                texts.append(r["fingerprint"] or "")
            for r in c.execute("SELECT stem FROM ocr_questions"):
                texts.append(r["stem"])
            for r in c.execute("SELECT name, path FROM knowledge_points"):
                texts.append((r["name"] or "") + " " + (r["path"] or ""))
            c.close()
            cls.prefetch(texts, mark_broken=False)
            print("[AI] 向量预热完成，缓存 %d 条" % len(cls._CACHE))
        except Exception as e:
            print("[AI] 向量预热跳过（不影响服务）：%s" % e)

    @classmethod
    def encode(cls, text: str) -> List[float]:
        global _EMBED_BROKEN
        s = str(text or "")
        if not _EMBED_BROKEN and ai_client.embed_enabled():
            if s in cls._CACHE:
                return cls._CACHE[s]
            try:
                v = ai_client.embed(s)
                if v and len(v) > 1:
                    if len(cls._CACHE) >= cls._MAX_CACHE:
                        cls._CACHE.clear()
                    cls._CACHE[s] = v
                    return v
            except Exception as e:
                _EMBED_BROKEN = True
                print("[AI] embedding 调用失败，回落字符向量：%s" % e)
        t = re.sub(r"[\s，。、（）()：:；;？?！!．.＋+\-−=＝]", "", s)
        grams = [t[i:i + 2] for i in range(max(0, len(t) - 1))] or [t or " "]
        v = [0.0] * cls.DIM
        for g in grams:
            v[hashlib.md5(g.encode("utf-8")).digest()[0] % cls.DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    @classmethod
    def similarity(cls, a: str, b: str) -> float:
        va, vb = cls.encode(a), cls.encode(b)
        if len(va) != len(vb):   # 维度混用时宁可判不相似，也不做静默截断
            return 0.0
        return round(sum(x * y for x, y in zip(va, vb)), 4)


class LLMClassifier:
    """结构化打标。真实通道走 LLM（从知识点清单中选 ID）；失败回落本地规则。

    返回契约：
      {subject_id, kp_ids, cause, sub_cause, question_type, difficulty,
       confidence, needs_review, reason}
    """

    CLASSIFY_SYSTEM = "你是 K12 题库标注员，严格依据给定知识点清单输出 JSON，不输出解释文字。"

    PROMPT_HINT = (
        "你是 K12 题库标注员。根据题干、我的答案、正确答案，输出 JSON："
        "subject_id / kp_ids(1-2个知识点ID) / cause / question_type / difficulty(1-5) / confidence。"
        "错因只能从：概念不清、计算失误、审题偏差、思路卡壳、知识遗忘、表达不规范、时间不够、完全不会 中选。"
    )

    @staticmethod
    def _catalog():
        """从知识点树生成候选清单，约束 LLM 只能选库里真实存在的 ID。"""
        try:
            from .db import get_conn
            c = get_conn()
            rows = c.execute(
                "SELECT id,name,path,subject_id FROM knowledge_points ORDER BY id"
            ).fetchall()
            c.close()
            lines = ["%s|%s|%s|学科%s" % (r["id"], r["name"], r["path"], r["subject_id"])
                     for r in rows]
            subject_of = {r["id"]: r["subject_id"] for r in rows}
            return "\n".join(lines[:80]), set(subject_of.keys()), subject_of
        except Exception:
            return "", set(), {}

    def classify(self, stem: str, my_answer: str = "", right_answer: str = "",
                 hint_subject_id: int = None) -> Dict:
        from .classify import rule_based_classify
        base = rule_based_classify(stem, my_answer, right_answer, hint_subject_id)
        if not ai_client.enabled():
            return base
        try:
            catalog, valid_ids, subject_of = self._catalog()
            prompt = (
                self.PROMPT_HINT + "\n\n知识点清单（格式：ID|名称|路径|学科），kp_ids 只能从中选 1-2 个 ID：\n"
                + (catalog or "（清单暂不可用，kp_ids 输出空数组）")
                + "\n\n请标注下面这道题，严格输出 JSON 对象：\n"
                + "题干：" + str(stem or "")[:800] + "\n"
                + "我的答案：" + str(my_answer or "")[:300] + "\n"
                + "正确答案：" + str(right_answer or "")[:300] + "\n"
                + '输出示例：{"subject_id":1,"kp_ids":[3],"cause":"计算失误",'
                  '"question_type":"解答","difficulty":3,"confidence":0.9,"reason":"..."}'
            )
            ai = ai_client.chat_json(self.CLASSIFY_SYSTEM, prompt)
            return self._merge(base, ai, valid_ids, subject_of)
        except Exception as e:
            print("[AI] 打标调用失败，回落规则：%s" % e)
            return base

    BATCH_SYSTEM = ("你是 K12 题库标注员，严格依据给定知识点清单为多道题逐条打标，"
                    "只输出 JSON 数组，不输出任何解释文字。")

    BATCH_HINT = (
        "请为下面每一道题打标，严格输出 JSON 数组：数组长度必须等于题目数量，"
        "顺序与题目编号一一对应，不要 markdown 代码块、不要解释文字。\n"
        '每项格式：{"index":1,"subject_id":1,"kp_ids":[3],"cause":"计算失误",'
        '"question_type":"解答","difficulty":3,"confidence":0.9,"reason":"一句话理由"}\n'
        "约束：\n"
        "- subject_id 为 1~9 的整数；difficulty 为 1~5 的整数；confidence 为 0~1 小数。\n"
        "- kp_ids 只能从下方知识点清单中选 1-2 个真实存在的 ID。\n"
        "- cause 只能从：概念不清、计算失误、审题偏差、思路卡壳、知识遗忘、"
        "表达不规范、时间不够、完全不会 中选。\n"
        "- question_type 只能从：选择、填空、解答、证明、实验、作文、阅读、听力、计算 中选。\n"
    )

    def classify_batch(self, items) -> List[Dict]:
        """一次 LLM 调用为整张试卷的多道题打标。

        逐题调用会让「扫一次试卷」等待 N × 8~10 秒；批量后固定约一次调用耗时。
        失败或返回条数不符时整批回落规则打标，保证识别接口始终有结果。
        """
        items = list(items or [])
        if not items:
            return []
        from .classify import rule_based_classify
        from .db import _fingerprint
        stems = [str(it.get("stem") or "") for it in items]
        # 先预热新题干，规则打标里的知识点匹配 / 同题去重才不会逐条发 HTTP
        vector.prefetch(stems + [_fingerprint(s) for s in stems], mark_broken=False)
        bases = [rule_based_classify(s, str(it.get("my_answer") or ""),
                                     str(it.get("right_answer") or ""))
                 for it, s in zip(items, stems)]
        if not ai_client.enabled():
            return bases
        try:
            catalog, valid_ids, subject_of = self._catalog()
            blocks = []
            for i, (it, s) in enumerate(zip(items, stems), 1):
                blocks.append(
                    "第%d题｜题干：%s｜我的答案：%s｜正确答案：%s"
                    % (i, s[:800], str(it.get("my_answer") or "")[:300],
                       str(it.get("right_answer") or "")[:300]))
            prompt = (
                self.BATCH_HINT + "\n知识点清单（ID|名称|路径|学科）：\n"
                + (catalog or "（清单暂不可用，kp_ids 输出空数组）")
                + "\n\n题目：\n" + "\n".join(blocks)
                + '\n\n输出示例：[{"index":1,"subject_id":1,"kp_ids":[3],'
                  '"cause":"计算失误","question_type":"解答","difficulty":3,'
                  '"confidence":0.9,"reason":"..."}]'
            )
            ai = ai_client.chat_json(self.BATCH_SYSTEM, prompt)
            if isinstance(ai, dict):
                for k in ("items", "results", "data", "cards", "questions"):
                    if isinstance(ai.get(k), list):
                        ai = ai[k]
                        break
            if not isinstance(ai, list) or len(ai) != len(items):
                raise ai_client.AIError("批量打标返回条数与题目数不符")
            return [self._merge(b, a, valid_ids, subject_of) for b, a in zip(bases, ai)]
        except Exception as e:
            print("[AI] 批量打标失败，整批回落规则：%s" % e)
            return bases

    @staticmethod
    def _merge(base: Dict, ai, valid_ids, subject_of) -> Dict:
        if not isinstance(ai, dict):
            return base
        out = dict(base)
        try:
            sid = int(ai.get("subject_id"))
            if 1 <= sid <= 9:
                out["subject_id"] = sid
        except (TypeError, ValueError):
            pass
        kps = ai.get("kp_ids")
        if isinstance(kps, list):
            ids = []
            for x in kps:
                try:
                    i = int(x)
                except (TypeError, ValueError):
                    continue
                if (not valid_ids or i in valid_ids) and i not in ids:
                    ids.append(i)
            if ids:
                out["kp_ids"] = ids[:2]
                if subject_of.get(ids[0]):
                    out["subject_id"] = subject_of[ids[0]]
        if ai.get("cause") in CAUSES:
            out["cause"] = ai["cause"]
        if ai.get("question_type") in QTYPES:
            out["question_type"] = ai["question_type"]
        try:
            out["difficulty"] = max(1, min(5, int(ai.get("difficulty"))))
        except (TypeError, ValueError):
            pass
        try:
            conf = float(ai.get("confidence"))
            out["confidence"] = round(max(0.0, min(1.0, conf)), 3)
        except (TypeError, ValueError):
            pass
        out["needs_review"] = out["confidence"] < 0.70
        out["sub_cause"] = str(ai.get("sub_cause") or out.get("sub_cause") or "")
        out["reason"] = str(ai.get("reason") or "AI 结构化打标")
        out["tag_source"] = "llm"
        return out


ocr = OCRAdapter()
vector = TextVector()
classifier = LLMClassifier()
