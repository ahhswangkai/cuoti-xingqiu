"""OpenAI 兼容协议轻量客户端（纯标准库，零新增依赖）。

把 mock 换成真实 AI 只需配置环境变量：

  AI_BASE_URL      OpenAI 兼容端点，如 https://api.hunyuan.cloud.tencent.com/v1
  AI_API_KEY       密钥
  AI_VISION_MODEL  视觉模型，用于试卷切题 + OCR，如 hunyuan-vision / qwen-vl-max
  AI_TEXT_MODEL    文本模型，用于结构化打标；缺省同 AI_VISION_MODEL
  AI_EMBED_MODEL   embedding 模型（可选），配置后题干向量改走真实 embedding
  AI_TIMEOUT       单次请求超时秒数，默认 40
  AI_MAX_RETRIES   失败重试次数，默认 1

未配置 AI_BASE_URL / AI_API_KEY 时 enabled() 返回 False，业务层自动回落本地 mock。
支持任意 OpenAI 兼容服务：混元、通义千问、智谱、DeepSeek、OpenAI、本地 vLLM 等。
"""
import os
import re
import json
import time
import urllib.request
import urllib.error


class AIError(Exception):
    """AI 服务调用失败（配置、网络、协议或输出解析）。"""


def enabled() -> bool:
    return bool(os.getenv("AI_BASE_URL", "").strip() and os.getenv("AI_API_KEY", "").strip())


def embed_enabled() -> bool:
    return enabled() and bool(os.getenv("AI_EMBED_MODEL", "").strip())


def snapshot() -> dict:
    """脱敏配置快照，供联调脚本与诊断使用。"""
    key = os.getenv("AI_API_KEY", "")
    return {
        "enabled": enabled(),
        "base_url": os.getenv("AI_BASE_URL", "").rstrip("/"),
        "api_key": (key[:4] + "***" + key[-4:]) if len(key) > 8 else ("***" if key else ""),
        "vision_model": os.getenv("AI_VISION_MODEL", ""),
        "text_model": os.getenv("AI_TEXT_MODEL", "") or os.getenv("AI_VISION_MODEL", ""),
        "embed_model": os.getenv("AI_EMBED_MODEL", ""),
        "timeout": min(60, max(10, int(os.getenv("AI_TIMEOUT", "40")))),
        "vision_timeout": min(90, max(10, int(os.getenv("AI_VISION_TIMEOUT", "85")))),
        "retries": int(os.getenv("AI_MAX_RETRIES", "1")),
    }


def _post(path: str, payload: dict, timeout: int = None, retries: int = None) -> dict:
    base = os.getenv("AI_BASE_URL", "").rstrip("/")
    key = os.getenv("AI_API_KEY", "")
    # 文本/embedding 保持 60s 硬上限（retries=1 最坏 120s < 前端 150s）。
    # 视觉模型单独放宽到 AI_VISION_TIMEOUT（默认 85s）且不重试：
    # 实测方舟 Plan 的视觉切题常需 45~110s，60s 上限会把正确结果误判成超时。
    # 85s + 打标约 15s ≈ 100s，仍在前端 REQUEST_TIMEOUT(150s) 内。
    if timeout is None:
        timeout = min(60, max(10, int(os.getenv("AI_TIMEOUT", "40"))))
    else:
        timeout = min(90, max(10, int(timeout)))
    if retries is None:
        retries = max(0, int(os.getenv("AI_MAX_RETRIES", "1")))
    retries = max(0, int(retries))
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = AIError("未知错误")
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                base + path, data=body, method="POST",
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer " + key},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "ignore")[:300]
            except Exception:
                pass
            last = AIError("HTTP %s %s" % (e.code, detail))
        except Exception as e:
            last = AIError("%s: %s" % (type(e).__name__, e))
        if attempt < retries:
            time.sleep(0.5 * (attempt + 1))
    raise last


def extract_json(text):
    """从模型输出里提取 JSON，容忍 markdown 代码块和前后解释文字。"""
    if isinstance(text, (dict, list)):
        return text
    t = str(text or "").strip()
    t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    dec = json.JSONDecoder()
    for i, ch in enumerate(t):
        if ch in "{[":
            try:
                obj, _ = dec.raw_decode(t[i:])
                return obj
            except ValueError:
                continue
    raise AIError("模型输出中找不到合法 JSON：" + t[:200])


def chat(messages, model=None, temperature=0.1, _timeout=None, _retries=None):
    """chat/completions，返回 message.content 文本。"""
    m = model or os.getenv("AI_TEXT_MODEL") or os.getenv("AI_VISION_MODEL") or "gpt-4o-mini"
    body = _post("/chat/completions", {
        "model": m, "messages": messages, "temperature": temperature,
    }, timeout=_timeout, retries=_retries)
    try:
        return body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AIError("响应缺少 choices[0].message.content：" +
                      json.dumps(body, ensure_ascii=False)[:200])


def chat_json(system, user, model=None, temperature=0.1):
    return extract_json(chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        model=model, temperature=temperature,
    ))


def vision_json(system, prompt, images, model=None):
    """视觉模型：prompt + 图片列表（data URI 或 http URL）→ JSON。"""
    content = [{"type": "text", "text": prompt}]
    for img in (images or [])[:5]:   # 最多 5 页，覆盖常见跨页 / 多页试卷
        content.append({"type": "image_url", "image_url": {"url": img}})
    m = model or os.getenv("AI_VISION_MODEL") or os.getenv("AI_TEXT_MODEL") or "gpt-4o-mini"
    return extract_json(chat(
        [{"role": "system", "content": system}, {"role": "user", "content": content}],
        model=m, temperature=0.1,
        _timeout=int(os.getenv("AI_VISION_TIMEOUT", "85")), _retries=0,
    ))


def embed_batch(texts):
    """批量题干 → 向量列表（一次请求多条，避免逐题 HTTP 拖垮接口）。

    未配置 AI_EMBED_MODEL 时返回 None。方舟 Agent Plan 的 embeddings 单次 input
    上限为 10 条，这里按 8 条分批（留余量），保证大题库也能一次预热完。
    """
    if not embed_enabled():
        return None
    model = os.getenv("AI_EMBED_MODEL")
    out = []
    CHUNK = 8
    for i in range(0, len(texts), CHUNK):
        chunk = [str(t or "") for t in texts[i:i + CHUNK]]
        body = _post("/embeddings", {"model": model, "input": chunk})
        try:
            rows = sorted(body["data"], key=lambda x: x.get("index", 0))
            vecs = [[float(x) for x in r["embedding"]] for r in rows]
        except (KeyError, IndexError, TypeError):
            raise AIError("批量 embedding 响应格式异常")
        if len(vecs) != len(chunk):
            raise AIError("批量 embedding 返回条数与输入不匹配")
        out.extend(vecs)
    return out


def embed(text):
    """题干 → 向量；未配置 AI_EMBED_MODEL 时返回 None。"""
    r = embed_batch([str(text or "")])
    return r[0] if r else None
