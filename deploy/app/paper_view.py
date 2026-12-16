"""组卷打印页服务端直出（P0）。

起因：前端用 Blob + <a download> 导出 HTML，桌面 Chrome 可用，但微信内置浏览器
（尤其 iOS 微信）不触发下载，「选题 → 组卷 → 打印」这条核心链路在主要访问场景下断掉。
改为服务端生成可打印 HTML 页，前端只需打开一个 URL，浏览器/微信内都能直接打印。
"""
import time
import secrets
from html import escape

# token -> {"data": 组卷数据, "ts": 生成时间}；进程内缓存，单 worker 部署足够
_CACHE = {}
_TTL = 3600 * 6


def store(data, share=""):
    token = secrets.token_urlsafe(12)
    _CACHE[token] = {"data": data, "ts": time.time(), "share": share or ""}
    if len(_CACHE) > 200:
        now = time.time()
        for k in [k for k, v in _CACHE.items() if now - v["ts"] > _TTL]:
            _CACHE.pop(k, None)
    return token


def get(token):
    """返回整条缓存记录（含 share），供打印页拼图片凭据。"""
    rec = _CACHE.get(token)
    if not rec or time.time() - rec["ts"] > _TTL:
        _CACHE.pop(token, None)
        return None
    return rec


def _esc(s):
    return escape(str(s if s is not None else ""), quote=True)


def _stars(n):
    k = max(1, min(5, int(n or 3)))
    return "★" * k + "☆" * (5 - k)


def _img_url(p, share):
    if not p:
        return ""
    if p.startswith(("http://", "https://", "data:", "blob:")):
        return p
    u = p if p.startswith("/") else "/" + p
    if share:
        u += ("&" if "?" in u else "?") + "sharecode=" + _esc(share)
    return u


def render(data, share="", print_url=""):
    """把 /api/export/paper 的结构化试卷渲染为打印友好的 HTML 文档。"""
    items = (data or {}).get("items") or []
    with_answer = bool((data or {}).get("include_answer"))
    blocks = []
    for it in items:
        imgs = []
        main = it.get("image_url") or it.get("paper_image_url") or ""
        if main:
            imgs.append(main)
        for u in it.get("paper_image_urls") or []:
            if u and u not in imgs:
                imgs.append(u)
        image_html = "".join(
            '<img class="qimg" src="%s" alt="题目原图" />' % _esc(_img_url(u, share))
            for u in imgs)
        lines = '<div class="line"></div>' * max(1, int(it.get("answer_space") or 1))
        ans = ""
        if with_answer:
            ans = ('<div class="ans"><b>正确答案：</b>%s' % _esc(it.get("right_answer") or "—"))
            if it.get("my_answer"):
                ans += "　<b>我的答案：</b>%s" % _esc(it["my_answer"])
            ans += "</div>"
        kps = it.get("kp_names") or [str(k) for k in (it.get("kp_ids") or [])]
        blocks.append(
            '<section class="q"><div class="qh"><span class="no">%s</span>'
            '<span>%s</span><span>%s</span><span class="kp">%s</span></div>'
            '<div class="stem">%s</div>%s<div class="space">%s</div>%s</section>'
            % (_esc(it.get("no")), _esc(it.get("question_type") or "题目"),
               _stars(it.get("difficulty")), _esc(" / ".join(kps)),
               _esc(it.get("stem")), image_html, lines, ans))

    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>
*{box-sizing:border-box}
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#1b2434;
     max-width:820px;margin:0 auto;padding:32px 28px;line-height:1.75;background:#fff}
h1{font-size:26px;margin:0 0 6px}
.meta{color:#66748c;font-size:13px;margin-bottom:22px}
.bar{display:flex;gap:10px;margin-bottom:24px}
.bar button{font-size:15px;padding:10px 20px;border:0;border-radius:10px;background:#0b6cff;
            color:#fff;cursor:pointer}
.bar a{font-size:15px;padding:10px 20px;border-radius:10px;border:1px solid #cbd5e5;
       color:#33415c;text-decoration:none;line-height:1.4}
.q{page-break-inside:avoid;border:1px solid #dfe6f0;border-radius:12px;padding:18px 20px;margin-bottom:18px}
.qh{display:flex;align-items:center;gap:12px;font-size:13px;color:#66748c;margin-bottom:10px}
.qh .no{background:#0b6cff;color:#fff;width:26px;height:26px;border-radius:50%%;
        display:flex;align-items:center;justify-content:center;font-weight:700}
.qh .kp{margin-left:auto}
.stem{font-size:16px;white-space:pre-wrap}
.qimg{max-width:100%%;max-height:320px;display:block;margin:12px 0;border:1px solid #e3e9f2}
.space{margin-top:14px}.line{border-bottom:1px dashed #b8c4d6;height:30px}
.ans{margin-top:12px;background:#f2f6fd;border-radius:8px;padding:10px 12px;font-size:14px}
.empty{padding:40px;text-align:center;color:#66748c}
@media print{body{padding:0}.bar{display:none}.q{border:none;border-bottom:1px solid #ddd;
  border-radius:0;margin-bottom:12px}h1{font-size:22px}}
</style></head><body>
<h1>%s</h1><div class="meta">生成日期 %s · 共 %d 题 · %s · 错题星球</div>
<div class="bar"><button onclick="window.print()">打印 / 另存为 PDF</button></div>
%s
</body></html>""" % (
        _esc((data or {}).get("title") or "错题重做卷"),
        _esc((data or {}).get("title") or "错题重做卷"),
        _esc((data or {}).get("generated_at") or ""), len(items),
        "含答案" if with_answer else "隐藏答案",
        "".join(blocks) or '<p class="empty">暂无符合条件的错题</p>',
    )
