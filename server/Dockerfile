# 国内服务器若拉不动 Docker Hub，可 --build-arg PYTHON_IMAGE=<国内镜像地址> 替换
ARG PYTHON_IMAGE=python:3.11-slim
FROM ${PYTHON_IMAGE}

WORKDIR /app
ENV PYTHONUNBUFFERED=1 TZ=Asia/Shanghai

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY static ./static
COPY demo_flow.py ./demo_flow.py
COPY run.py ./run.py

RUN mkdir -p data/uploads && python3 -c "from app.db import init_db; init_db()"

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python3 -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/api/health')"

# 用 run.py 而非写死端口，兼容平台注入的 PORT 环境变量
CMD ["python3", "run.py"]
