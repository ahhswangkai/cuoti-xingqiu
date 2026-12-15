"""统一启动入口。

支持 PORT / WEB_CONCURRENCY 环境变量：容器编排、云平台与一键发布都会注入 PORT，
固定写死 8000 会导致服务起在注入端口之外而被判定未就绪。

    python3 run.py                 # 默认 0.0.0.0:8000
    PORT=9000 python3 run.py       # 按注入端口启动
    WEB_CONCURRENCY=4 python3 run.py

注意：当前使用 SQLite，多进程写并发可能触发 database is locked；
生产迁移到 PostgreSQL 后再调大 WEB_CONCURRENCY。
"""
import os
import sys

import uvicorn


def load_dotenv():
    """读取项目根目录 .env（零依赖）。用 setdefault，不覆盖已注入的环境变量。

    发布平台的自启动命令直接跑 `python3 run.py <port>`，不会 source .env，
    因此必须在这里加载，否则配置的 AI / 微信密钥不生效。
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k.startswith("export "):
                    k = k[7:].strip()
                if k and not k.startswith("#"):
                    os.environ.setdefault(k, v)
    except OSError:
        pass


if __name__ == "__main__":
    load_dotenv()
    # 端口优先级：命令行位置参数 > PORT 环境变量 > 8000
    # 发布平台把 $PORT 字面替换后拼进启动命令（不注入环境变量），故支持位置参数最稳妥
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.getenv("PORT", "8000"))
    workers = int(os.getenv("WEB_CONCURRENCY", "1"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, workers=workers)
