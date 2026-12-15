"""题目原图保留：按视觉模型给出的归一化区域，从整卷原图裁出「整题图」。

为什么必须做：几何图、函数图像、电路图、表格等无法转成文字，OCR 把题目文本化
之后题目就不完整，复习时根本无法作答。因此识别阶段同时保留：

  image_url         裁剪后的整题图（题干 + 图形 + 手写作答），前端优先展示
  paper_image_url   整卷原图（兼容字段，指向第 1 页）
  paper_image_urls  所有页整卷原图（JSON 数组），跨页题可逐页核对上下文
  image_regions     本题用到的每个页区域（JSON），便于追溯 / 重裁
  cross_page        是否跨页题；image_scope 标明题图类型
  has_figure        该题是否含图

跨页题（文字在第 1 页、图形或续问在第 2 页）：
  视觉模型把同一道题合并输出，并给出多个 regions（每页一个 bbox）。
  本模块分别从对应页裁出，再**竖向拼接成一张长图**，随错题全程保留；
  页与页之间留白并画一条浅色分隔线，宽度统一到最宽的一页。
  拼接失败 / 区域缺失时自动回退到整卷原图，原图一定不会丢。

坐标口径：模型把图片宽、高各归一化到 0~1000 后输出 [x1,y1,x2,y2]，
换算回像素时分别乘 W/1000、H/1000。模型偶尔只框住左侧一小段文字，
因此对从左侧起始且明显偏窄的框做宽度补齐，避免题目被切掉半行。
所有裁剪都是本地纯图像操作，不额外调用 AI。
"""
import os
import re
import io
import json
import math
import hashlib
import base64
import urllib.request

from PIL import Image, ImageDraw

COORD = 1000.0        # bbox 归一化基准
PAD_X = 0.020         # 左右留白，避免切掉题号 / 图形边缘
PAD_Y = 0.025         # 上下留白，避免切掉公式上下标
MIN_BBOX_W = 680      # 归一化宽度下限：模型常只框左半行，补到版心宽度
MAX_W = 1800          # 超宽裁剪图等比缩小，控制存储与加载速度
MAX_STITCH_H = 4200   # 跨页拼接长图高度上限
STITCH_GAP = 16       # 页间留白（像素）
JPEG_QUALITY = 88
FIGURE_WORDS = ("图形见原图", "图形未完整识别", "如图", "下图", "上图", "图中",
                "图示", "图像", "坐标系", "示意图", "figure", "fig.", "graph")


def _load_image(ref, upload_dir):
    """ref 形如 /uploads/xxx.jpg 或 http(s) URL → RGB PIL.Image。"""
    if ref.startswith("/uploads/"):
        path = os.path.join(upload_dir, os.path.basename(ref))
        if not os.path.isfile(path):
            return None
        im = Image.open(path)
    elif ref.startswith(("http://", "https://")):
        with urllib.request.urlopen(ref, timeout=10) as r:
            im = Image.open(io.BytesIO(r.read()))
    else:
        return None
    return im.convert("RGB")


def _parse_bbox(v, widen=True):
    """把模型输出的各种 bbox 写法统一成 0~1000 的四元组；非法返回 None。

    兼容 [x1,y1,x2,y2]、{"x1":..}、"x1,y1,x2,y2" 以及 0~1 小数写法。
    widen=True 会把「从左侧起始却明显偏窄」的模型框补到版心宽度；
    用户手动圈选的框是精确意图，必须 widen=False 原样尊重。
    """
    if isinstance(v, str):
        s = v.strip()
        try:
            v = json.loads(s)
        except Exception:
            v = re.split(r"[,，\s]+", s)
    if isinstance(v, dict):
        v = [v.get("x1"), v.get("y1"), v.get("x2"), v.get("y2")]
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        return None
    try:
        nums = [float(x) for x in v]
    except (TypeError, ValueError):
        return None
    if any(math.isnan(x) or math.isinf(x) for x in nums):
        return None
    if max(nums) <= 1.5:      # 模型偶尔输出 0~1 归一化小数
        nums = [n * COORD for n in nums]
    x1, y1, x2, y2 = nums
    x1, y1 = max(0.0, x1), max(0.0, y1)
    x2, y2 = min(COORD, x2), min(COORD, y2)
    if x2 - x1 < 25 or y2 - y1 < 18:   # 太小的框基本是模型胡猜，宁可回退整卷图
        return None
    # 从左侧起始却只框了一小段：补齐到版心宽度，避免题干右半行被切掉
    if widen and x1 < 220 and x2 - x1 < MIN_BBOX_W:
        x2 = min(COORD, max(x2, x1 + MIN_BBOX_W))
    return (x1, y1, x2, y2)


def _page_index(v, n):
    """page_index 为 1-based；越界或缺失时收敛到合法值。"""
    try:
        i = int(v)
    except (TypeError, ValueError):
        i = 1
    if i < 1:
        i = 1
    if n and i > n:
        i = n
    return i


def _crop_image(im, bbox, pad=True):
    """从单页原图裁出一块，返回 PIL.Image；尺寸异常返回 None。"""
    W, H = im.size
    px, py = (PAD_X, PAD_Y) if pad else (0.004, 0.004)
    x1 = max(0, int(bbox[0] / COORD * W - px * W))
    y1 = max(0, int(bbox[1] / COORD * H - py * H))
    x2 = min(W, int(bbox[2] / COORD * W + px * W))
    y2 = min(H, int(bbox[3] / COORD * H + py * H))
    if x2 - x1 < 40 or y2 - y1 < 30:
        return None
    crop = im.crop((x1, y1, x2, y2))
    if crop.width > MAX_W:
        crop = crop.resize((MAX_W, max(1, round(crop.height * MAX_W / crop.width))),
                           Image.LANCZOS)
    return crop


def _save_jpeg(im, out_path):
    if im.height > MAX_STITCH_H:
        im = im.resize((max(1, round(im.width * MAX_STITCH_H / im.height)), MAX_STITCH_H),
                       Image.LANCZOS)
    im.save(out_path, "JPEG", quality=JPEG_QUALITY, optimize=True)
    return True


def _stitch(parts, out_path):
    """多页区域竖向拼接成一张长图：统一宽度、页间留白 + 浅色分隔线。"""
    if not parts:
        return False
    W = max(p.width for p in parts)
    scaled = [p if p.width == W else
              p.resize((W, max(1, round(p.height * W / p.width))), Image.LANCZOS)
              for p in parts]
    H = sum(p.height for p in scaled) + STITCH_GAP * (len(scaled) - 1)
    canvas = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(canvas)
    y = 0
    for i, p in enumerate(scaled):
        if i:
            line_y = y + STITCH_GAP // 2
            draw.line([(0, line_y), (W, line_y)], fill=(226, 230, 238), width=2)
            y += STITCH_GAP
        canvas.paste(p, (0, y))
        y += p.height
    return _save_jpeg(canvas, out_path)


def _has_figure(it):
    if bool(it.get("has_figure")):
        return True
    stem = str(it.get("stem") or "")
    low = stem.lower()
    return any(w.lower() in low for w in FIGURE_WORDS)


def _regions_of(it, n_pages):
    """取本题的区域列表；兼容旧的单个 bbox/page_index 输出。"""
    regs = it.get("regions")
    if not isinstance(regs, list) or not regs:
        regs = [{"page_index": it.get("page_index", 1), "bbox": it.get("bbox")}]
    out, seen = [], set()
    for r in regs:
        if not isinstance(r, dict):
            continue
        p = _page_index(r.get("page_index"), n_pages)
        # 手动圈选的框不能再被「补宽到版心」的规则改写
        bbox = _parse_bbox(r.get("bbox"), widen=not bool(it.get("selection_mode")))
        if not bbox:
            continue
        key = (p, tuple(round(x, 1) for x in bbox))
        if key in seen:
            continue
        seen.add(key)
        out.append((p, bbox))
    return sorted(out, key=lambda x: x[0])


def attach_images(items, refs, paper_id, upload_dir, url_prefix="/uploads"):
    """为每道切出的题附上「整题图 + 全部整卷原图」，原地返回新列表。

    items: OCRAdapter.cut_questions 的结果（含 regions / cross_page / has_figure）
    refs:  _paper_images 返回的整卷图 URL 列表（顺序 = 页序，与喂给模型的一致）
    输出字段里 paper_image_urls / image_regions 为 JSON 字符串，便于直接入库；
    接口层再 jload 成数组返回给前端。
    """
    refs = [str(r or "") for r in (refs or [])]
    crops_dir = os.path.join(upload_dir, "crops")
    os.makedirs(crops_dir, exist_ok=True)
    img_cache, crop_cache = {}, {}
    out = []

    for i, it in enumerate(items or []):
        n_pages = len(refs)
        regions = _regions_of(it, n_pages)
        first_page = regions[0][0] if regions else _page_index(it.get("page_index"), n_pages)
        valid_ref = lambda p: (refs[p - 1] if refs and 1 <= p <= len(refs) else "")
        paper_url = valid_ref(first_page)
        if not paper_url.startswith(("/uploads/", "http://", "https://")):
            paper_url = ""
        # 兜底始终保留：至少指向第 1 页整卷原图
        fallback = paper_url or (refs[0] if refs and refs[0].startswith(("/uploads/", "http")) else "")
        has_fig = _has_figure(it)
        cross = bool(it.get("cross_page")) or len({p for p, _ in regions}) > 1
        url, scope = fallback, ("paper" if fallback else "none")

        parts, used = [], []
        if it.get("ai_powered"):
            for p, bbox in regions:
                ref = valid_ref(p)
                if not ref.startswith(("/uploads/", "http://", "https://")):
                    continue
                if ref not in img_cache:
                    try:
                        img_cache[ref] = _load_image(ref, upload_dir)
                    except Exception as e:
                        print("[IMG] 读取第 %d 页原图失败：%s" % (p, e))
                        img_cache[ref] = None
                im = img_cache[ref]
                if im is None:
                    continue
                try:
                    crop = _crop_image(im, bbox)
                except Exception as e:
                    print("[IMG] 第 %d 页裁剪失败：%s" % (p, e))
                    crop = None
                if crop is not None:
                    parts.append(crop)
                    used.append({"page_index": p,
                                 "bbox": [round(x, 1) for x in bbox], "ref": ref})

        if parts:
            qno = re.sub(r"[^0-9A-Za-z_-]", "", str(it.get("q_no") or i + 1))[:12] or str(i + 1)
            sig = "|".join("%d:%s" % (r["page_index"], r["bbox"]) for r in used)
            token = hashlib.md5(("%s|%s|%s" % (paper_id, qno, sig)).encode("utf-8")).hexdigest()[:10]
            name = "q%s_%s_%s.jpg" % (paper_id, qno, token)
            path = os.path.join(crops_dir, name)
            if token in crop_cache:
                url = crop_cache[token]
                scope = ("selection_cross_page" if it.get("selection_mode") and len(parts) > 1
                         else "selection" if it.get("selection_mode")
                         else "cross_page" if len(parts) > 1 else "crop")
            else:
                try:
                    ok_save = _stitch(parts, path) if len(parts) > 1 else _save_jpeg(parts[0], path)
                    if ok_save or os.path.isfile(path):
                        url = "%s/crops/%s" % (url_prefix.rstrip("/"), name)
                        scope = ("selection_cross_page" if it.get("selection_mode") and len(parts) > 1
                                 else "selection" if it.get("selection_mode")
                                 else "cross_page" if len(parts) > 1 else "crop")
                        crop_cache[token] = url
                except Exception as e:
                    print("[IMG] 题图保存失败，回退整卷原图：%s" % e)

        new = dict(it)
        new.update({
            "image_url": url,
            "paper_image_url": fallback,
            "paper_image_urls": json.dumps(refs, ensure_ascii=False),
            "image_regions": json.dumps(used, ensure_ascii=False),
            "cross_page": int(bool(cross)),
            "has_figure": bool(has_fig),
            "image_scope": scope,
            "page_index": first_page,
            "bbox": json.dumps([round(x, 1) for x in regions[0][1]]) if regions else "",
        })
        out.append(new)
    return out


# ------------------------------------------------------------------ 手动圈选
# 用户拍完后在预览图上拖拽画框：一个框 = 一道要录入的错题。
# 同 group 的多个框（可跨不同页）合并成一道题，复用上面的拼接逻辑。
MAX_SELECTION_GROUPS = 12        # 一次最多录入 12 道题
MAX_SELECTION_REGIONS = 4        # 一道题最多由 4 块区域拼成
SELECTION_IMAGE_SIDE = 1600      # 喂给视觉模型的圈选小图最长边


def _cap_side(im, max_side=SELECTION_IMAGE_SIDE):
    """限制喂给模型的图片分辨率，避免多题一次请求体过大。"""
    w, h = im.size
    m = max(w, h)
    if m <= max_side:
        return im
    s = max_side / m
    return im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)


def selection_groups(selections, n_pages):
    """前端圈选框 → 规范化分组，返回 [[(page_index, bbox), ...], ...]。

    - group > 0 的框按组号合并（跨页题），group = 0 的框各自独立成题；
    - 保持用户圈选顺序（即题序），组内按页序 / 纵向位置排序；
    - 页序越界收敛、bbox 非法丢弃，避免前端误传把整条链路带崩。
    """
    items = []
    for s in (selections or [])[:MAX_SELECTION_GROUPS * MAX_SELECTION_REGIONS]:
        if not isinstance(s, dict):
            continue
        p = _page_index(s.get("page_index"), n_pages)
        # 手动圈选不做「补宽到版心」，用户框多大就裁多大
        bbox = _parse_bbox(s.get("bbox"), widen=False)
        if not bbox:
            continue
        try:
            g = int(s.get("group") or 0)
        except (TypeError, ValueError):
            g = 0
        items.append((p, bbox, g))

    groups, by_group = [], {}
    for p, bbox, g in items:
        if g > 0 and g in by_group:
            grp = groups[by_group[g]]
            if len(grp) < MAX_SELECTION_REGIONS:
                grp.append((p, bbox))
            continue
        if len(groups) >= MAX_SELECTION_GROUPS:
            break
        if g > 0:
            by_group[g] = len(groups)
        groups.append([(p, bbox)])
    return [sorted(g, key=lambda r: (r[0], r[1][1], r[1][0]))[:MAX_SELECTION_REGIONS]
            for g in groups]


def _blank_data_uri():
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), "white").save(buf, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def crop_selection_images(refs, selections, upload_dir):
    """按用户圈选区域裁图，逐组生成一张喂给视觉模型的小图。

    返回 (data_uris, groups)，两者长度一致且顺序一一对应：
      data_uris[i] 是第 i 道题的模型输入图（组内多页区域竖向拼接）；
      groups[i] 是这道题用的 [(page_index, bbox), ...]，识别结果回填为
      regions，attach_images 再从整卷原图裁出同样的题图全程保留。
    裁图失败时兜底整页原图，绝不因单块异常导致「圈了 3 道只录 2 道」。
    """
    refs = [str(r or "") for r in (refs or [])]
    groups = selection_groups(selections, len(refs) or 1)
    if not groups:
        return [], []
    img_cache, uris = {}, []
    for regs in groups:
        parts = []
        for p, bbox in regs:
            ref = refs[p - 1] if 1 <= p <= len(refs) else ""
            if not ref.startswith(("/uploads/", "http://", "https://")):
                continue
            if ref not in img_cache:
                try:
                    img_cache[ref] = _load_image(ref, upload_dir)
                except Exception as e:
                    print("[IMG] 圈选读取第 %d 页原图失败：%s" % (p, e))
                    img_cache[ref] = None
            im = img_cache[ref]
            if im is None:
                continue
            try:
                crop = _crop_image(im, bbox, pad=False)
                if crop is not None:
                    parts.append(_cap_side(crop))
            except Exception as e:
                print("[IMG] 圈选裁剪失败：%s" % e)
        if not parts and refs:
            ref = refs[0]
            if ref not in img_cache:
                try:
                    img_cache[ref] = _load_image(ref, upload_dir)
                except Exception:
                    img_cache[ref] = None
            if img_cache.get(ref) is not None:
                parts.append(_cap_side(img_cache[ref]))
        if not parts:
            uris.append(_blank_data_uri())
            continue
        buf = io.BytesIO()
        try:
            if len(parts) > 1:
                _stitch(parts, buf)
            else:
                _save_jpeg(parts[0], buf)
            uris.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode())
        except Exception as e:
            print("[IMG] 圈选图编码失败，用空白占位：%s" % e)
            uris.append(_blank_data_uri())
    return uris, groups


def build_crop_only_images(refs, groups, upload_dir, url_prefix="/uploads"):
    """前端已经裁好小图：refs 就是题目小图本身，这里**不再二次裁切**。

    crop_only 模式下整页原图根本没上传，因此：
      - 视觉模型的输入直接是这些小图（同 group 的多张竖向拼成一张）；
      - 展示用的题目原图就是上传的 URL（单图）或拼接落盘图（多图）；
    返回 (uris, displays, group_refs)，三者按题序一一对应：
      uris[i]       第 i 道题的模型输入 data URI
      displays[i]   第 i 道题的 image_url（原图，未经二次压缩裁切）
      group_refs[i] 第 i 道题用到的全部裁剪图 URL
    """
    refs = [str(r or "") for r in (refs or [])]
    crops_dir = os.path.join(upload_dir, "crops")
    os.makedirs(crops_dir, exist_ok=True)
    img_cache, uris, displays, group_refs = {}, [], [], []
    for gi, regs in enumerate(groups or [], 1):
        idxs = []
        for p, _bbox in regs:
            if 1 <= p <= len(refs) and p not in idxs:
                idxs.append(p)
        if not idxs and refs:
            idxs = [1]
        gref = [refs[p - 1] for p in idxs]
        group_refs.append(gref)

        parts = []
        for p in idxs:
            ref = refs[p - 1]
            if ref not in img_cache:
                try:
                    img_cache[ref] = _load_image(ref, upload_dir)
                except Exception as e:
                    print("[IMG] 裁剪图读取失败：%s" % e)
                    img_cache[ref] = None
            im = img_cache.get(ref)
            if im is not None:
                parts.append(_cap_side(im))
        if not parts:
            uris.append(_blank_data_uri())
            displays.append(gref[0] if gref else "")
            continue

        # 模型输入：单图直接编码，多图按顺序拼接，保证「合并为一题」不丢内容
        buf = io.BytesIO()
        try:
            if len(parts) > 1:
                _stitch(parts, buf)
            else:
                _save_jpeg(parts[0], buf)
            uris.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode())
        except Exception as e:
            print("[IMG] 裁剪图编码失败，用空白占位：%s" % e)
            uris.append(_blank_data_uri())

        # 展示图：单张保留用户裁出的原始 URL，多张才落盘拼接图
        if len(parts) == 1:
            displays.append(gref[0])
        else:
            sig = hashlib.md5(("|".join(gref)).encode("utf-8")).hexdigest()[:12]
            name = "cropjoin_%s_%d.jpg" % (sig, gi)
            path = os.path.join(crops_dir, name)
            try:
                _stitch(parts, path)
                displays.append("%s/crops/%s" % (url_prefix.rstrip("/"), name))
            except Exception as e:
                print("[IMG] 裁剪图拼接失败，回退首张：%s" % e)
                displays.append(gref[0])
    return uris, displays, group_refs


def attach_crop_only(items, displays, group_refs):
    """crop_only：题图直接指向上传的裁剪图，不再从整卷原图裁。

    image_scope = crop_only / crop_only_multi，前端据此显示「仅上传裁剪图」；
    paper_image_urls 只含本题自己的小图，不会串到别的题。
    """
    out = []
    for i, it in enumerate(items or []):
        urls = [str(u or "") for u in (group_refs[i] if i < len(group_refs) else [])]
        disp = displays[i] if i < len(displays) else (urls[0] if urls else "")
        multi = len(urls) > 1
        regions = [{"page_index": k + 1, "bbox": [0, 0, 1000, 1000], "ref": u}
                   for k, u in enumerate(urls)]
        new = dict(it)
        new.update({
            "image_url": disp,
            "paper_image_url": urls[0] if urls else "",
            "paper_image_urls": json.dumps(urls, ensure_ascii=False),
            "image_regions": json.dumps(regions, ensure_ascii=False),
            "image_scope": "crop_only_multi" if multi else "crop_only",
            "cross_page": int(multi),
            "has_figure": 1,
            # ocr_questions.bbox 是 TEXT，必须序列化；否则 SQLite 绑定 list 会报 500
            "bbox": json.dumps(regions[0]["bbox"]) if regions else "",
        })
        out.append(new)
    return out
