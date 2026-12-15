"""真实 AI 通道联调脚本。

    cp .env.example .env      # 填 AI_BASE_URL / AI_API_KEY / 模型名
    python3 check_ai.py

依次验证：LLM 结构化打标、视觉模型切题、embedding（可选），
并打印每一环是走了真实模型还是回落 mock。任何一环失败都会给出排查提示。
"""
import os
import sys
import io
import json
import time
import base64

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import load_dotenv  # noqa: E402

load_dotenv()

from app import ai_client, ai_adapter  # noqa: E402


def test_image():
    """生成一张测试试卷图（英文题干，避免字体依赖），供视觉模型切题。"""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (900, 620), "white")
    d = ImageDraw.Draw(im)
    lines = [
        "12. Solve x^2 - 2x - 3 = 0 and find the vertex of y = x^2 - 2x - 3.",
        "    Student: (1, -3)    Correct: (1, -4)    [X]",
        "15. If x^2 - (a+1)x + a < 0 has solution (1,3), find a.",
        "    Student: (blank)    Correct: a = 3      [X]",
    ]
    y = 60
    for ln in lines:
        d.text((40, y), ln, fill="black")
        y += 80
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def main():
    s = ai_client.snapshot()
    print("=" * 62)
    print("AI 通道配置（密钥已脱敏）")
    print(json.dumps(s, ensure_ascii=False, indent=2))
    print("=" * 62)
    if not s["enabled"]:
        print("\n未启用真实通道：请在 .env 里配置 AI_BASE_URL / AI_API_KEY。")
        print("当前服务会走 mock，这是正常回落，不是错误。")
        return 2

    ok = 0
    total = 3 if s["embed_model"] else 2

    print("\n[1/3] LLM 结构化打标")
    t = time.time()
    try:
        r = ai_adapter.classifier.classify(
            "已知二次函数 y = x² − 2x − 3，求图像与 x 轴交点及顶点坐标。",
            my_answer="(−1,0),(3,0)；顶点 (1,−3)",
            right_answer="(−1,0),(3,0)；顶点 (1,−4)")
        src = r.get("tag_source", "mock")
        print("  tag_source =", src)
        print("  结果:", json.dumps(r, ensure_ascii=False)[:340])
        print("  耗时 %.2fs" % (time.time() - t))
        ok += (src == "llm")
    except Exception as e:
        print("  失败:", e)

    print("\n[2/3] 视觉模型试卷切题")
    t = time.time()
    try:
        img = test_image()
        items = ai_adapter.ocr.cut_questions(999, "联调测试", images=[img],
                                             image_refs=["/uploads/check_ai.png"])
        powered = any(x.get("ai_powered") for x in items)
        print("  切出 %d 题 | ai_powered = %s | 耗时 %.2fs"
              % (len(items), powered, time.time() - t))
        for x in items[:3]:
            print("   -", x["q_no"], x["stem"][:56], "conf=%.2f" % x["ocr_confidence"])
        ok += bool(powered)
    except Exception as e:
        print("  失败:", e)

    print("\n[3/3] 题干向量")
    if s["embed_model"]:
        t = time.time()
        try:
            v = ai_adapter.vector.encode("已知二次函数求顶点坐标")
            print("  维度 =", len(v), "| 耗时 %.2fs" % (time.time() - t))
            ok += (len(v) != 96)
        except Exception as e:
            print("  失败:", e)
    else:
        print("  未配置 AI_EMBED_MODEL，使用字符 bigram 哈希（96 维），跳过")

    print("\n" + "=" * 62)
    print("真实通道可用项: %d / %d" % (ok, total))
    print("若某项回落 mock，检查：端点是否以 /v1 结尾、模型名、密钥、网络可达性。")
    print("服务会自动回落，不会因 AI 故障返回 500。")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
