"""生成小程序图标 WXSS（PNG base64，真机兼容）。

小程序 WXSS 的 background-image 不支持本地相对路径， SVG data URI 在部分真机上不渲染，
因此这里统一生成 48x48 透明 PNG 的 base64。运行： python3 scripts/gen_icons.py
"""
from PIL import Image, ImageDraw
import base64
import io
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "styles", "icons.wxss")
S = 96
W = 6
COLORS = {"": (138, 147, 166, 255), "on": (75, 99, 240, 255), "white": (255, 255, 255, 255)}


def draw(name, c):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    L = lambda pts, **kw: d.line(pts, fill=c, width=W, joint="curve", **kw)
    def R(box, radius=0):
        if radius:
            d.rounded_rectangle(box, radius=radius, outline=c, width=W)
        else:
            d.rectangle(box, outline=c, width=W)
    E = lambda box, **kw: d.ellipse(box, outline=c, width=W, **kw)
    P = lambda pts, **kw: d.polygon(pts, outline=c, width=W, **kw)
    F = lambda pts: d.polygon(pts, fill=c)

    if name == "home":
        L([(10, 46), (48, 14), (86, 46)]); L([(22, 40), (22, 84), (74, 84), (74, 40)])
        R([40, 58, 56, 84])
    elif name == "book":
        L([(48, 20), (48, 80)]); L([(48, 20), (14, 20), (14, 76), (48, 80)])
        L([(48, 20), (82, 20), (82, 76), (48, 80)])
    elif name == "camera":
        R([8, 28, 88, 78], radius=10); L([(28, 28), (36, 18), (60, 18), (68, 28)])
        E([36, 40, 62, 66]); d.ellipse([43, 47, 55, 59], fill=c)
    elif name == "dumbbell":
        L([(18, 24), (18, 72)]); L([(8, 34), (8, 62)]); L([(78, 24), (78, 72)])
        L([(88, 34), (88, 62)]); L([(18, 48), (78, 48)])
    elif name == "user":
        E([32, 14, 64, 46]); d.arc([14, 48, 82, 108], start=180, end=360, fill=c, width=W)
    elif name == "search":
        E([14, 14, 62, 62]); L([(58, 58), (84, 84)])
    elif name == "back":
        L([(58, 20), (30, 48), (58, 76)])
    elif name == "right":
        L([(38, 20), (66, 48), (38, 76)])
    elif name == "check":
        L([(16, 50), (40, 72), (80, 26)])
    elif name == "sparkle":
        F([(48, 10), (56, 38), (84, 48), (56, 58), (48, 86), (40, 58), (12, 48), (40, 38)])
        F([(76, 66), (80, 76), (90, 80), (80, 84), (76, 94), (72, 84), (62, 80), (72, 76)])
    elif name == "target":
        E([12, 12, 84, 84]); E([30, 30, 66, 66]); d.ellipse([43, 43, 53, 53], fill=c)
    elif name == "refresh":
        d.arc([14, 14, 82, 82], start=40, end=320, fill=c, width=W)
        F([(72, 8), (90, 26), (66, 30)])
    elif name == "print":
        R([24, 12, 72, 42], radius=5); L([(24, 42), (12, 42), (12, 78), (84, 78), (84, 42), (72, 42)])
        R([24, 62, 72, 88], radius=4); d.ellipse([68, 22, 76, 30], fill=c)
    elif name == "bell":
        d.arc([24, 18, 72, 66], start=180, end=360, fill=c, width=W)
        L([(24, 46), (18, 70), (78, 70), (72, 46)]); d.ellipse([42, 74, 54, 86], fill=c)
    elif name == "chart":
        L([(12, 84), (84, 84)]); L([(24, 84), (24, 52)]); L([(44, 84), (44, 24)])
        L([(64, 84), (64, 44)]); L([(82, 84), (82, 34)])
    elif name == "plus":
        L([(48, 16), (48, 80)]); L([(16, 48), (80, 48)])
    elif name == "filter":
        P([(10, 18), (86, 18), (56, 54), (56, 78), (42, 88), (42, 54), (10, 18)])
    elif name == "edit":
        L([(16, 80), (24, 62), (62, 24), (76, 38), (38, 76), (16, 80)])
        L([(56, 18), (78, 40)])
    elif name == "bulb":
        d.arc([24, 10, 72, 58], start=180, end=360, fill=c, width=W)
        L([(24, 42), (32, 62), (64, 62), (72, 42)]); L([(36, 74), (60, 74)]); L([(40, 86), (56, 86)])
    elif name == "star":
        P([(48, 10), (60, 38), (90, 40), (66, 60), (74, 88), (48, 72), (22, 88), (30, 60), (6, 40), (36, 38)])
    elif name == "close":
        L([(24, 24), (72, 72)]); L([(72, 24), (24, 72)])
    elif name == "clock":
        E([12, 12, 84, 84]); L([(48, 26), (48, 50), (66, 60)])
    elif name == "calendar":
        R([12, 22, 84, 84], radius=6); L([(12, 42), (84, 42)]); L([(30, 12), (30, 30)]); L([(66, 12), (66, 30)])
    elif name == "image":
        R([10, 18, 86, 78], radius=6); d.ellipse([28, 32, 42, 46], fill=c)
        L([(14, 70), (38, 48), (56, 62), (72, 48), (84, 60)])
    elif name == "flash":
        F([(54, 8), (24, 52), (46, 52), (40, 88), (74, 42), (52, 42), (54, 8)])
    elif name == "download":
        L([(48, 12), (48, 66)]); L([(28, 50), (48, 70), (68, 50)]); L([(16, 84), (80, 84)])
    elif name == "shield":
        P([(48, 10), (82, 22), (82, 52), (48, 88), (14, 52), (14, 22), (48, 10)])
        L([(34, 48), (44, 58), (64, 36)])
    elif name == "layers":
        P([(48, 10), (88, 30), (48, 50), (8, 30), (48, 10)])
        L([(8, 52), (48, 72), (88, 52)]); L([(8, 72), (48, 92), (88, 72)])
    elif name == "bookmark":
        P([(24, 10), (72, 10), (72, 88), (48, 70), (24, 88), (24, 10)])
    elif name == "tag":
        P([(10, 46), (46, 10), (86, 10), (86, 50), (50, 86), (10, 46)])
        d.ellipse([26, 26, 36, 36], fill=c)
    elif name == "fire":
        P([(48, 8), (70, 34), (70, 58), (48, 88), (26, 58), (26, 34), (48, 8)])
        d.ellipse([40, 52, 56, 74], fill=c)
    else:
        E([12, 12, 84, 84])
    im = im.resize((48, 48), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


NAMES = ["home", "book", "camera", "dumbbell", "user", "search", "back", "right",
         "check", "sparkle", "target", "refresh", "print", "bell", "chart", "plus",
         "filter", "edit", "bulb", "star", "close", "clock", "calendar", "image",
         "flash", "download", "shield", "layers", "bookmark", "tag", "fire"]

lines = ["/* 由 scripts/gen_icons.py 生成，请勿手改 */",
         ".ic{display:inline-block;width:20px;height:20px;background-size:contain;",
         "  background-repeat:no-repeat;background-position:center;flex:0 0 20px}",
         ".ic-sm{width:15px;height:15px;flex-basis:15px}",
         ".ic-lg{width:26px;height:26px;flex-basis:26px}", ""]
for n in NAMES:
    for suffix, color in COLORS.items():
        if suffix == "white" and n != "camera":
            continue
        cls = f".ic-{n}" + (f"-{suffix}" if suffix else "")
        lines.append(f'{cls}{{background-image:url("data:image/png;base64,{draw(n, color)}")}}')
lines.append("")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print(f"生成 {OUT}，共 {len(NAMES)} 个图标，{os.path.getsize(OUT)//1024} KB")
