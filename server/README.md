# 错题星球 · 服务端 MVP

补齐了「设计文档 + 前端原型」之后缺失的可运行后端。它把设计方案里的核心链路真正实现了一遍：
**上传试卷 → OCR 切题 → AI 归类打标 → 同题去重入库 → 生成艾宾浩斯复习计划 → 举一反三推题 → 判题回写掌握度 → 学情报告 → 组卷导出**。

> 定位说明：这是**可运行的服务端 MVP**，不是生产级服务。AI 能力已做成**双通道**——配置云模型 key 后走真实 OCR / LLM / embedding；只有「未配置 key 或没传图片」的离线演示场景才使用本地 mock。真实通道调用失败、或图片里没有错题时会返回空结果并给出提示，**不会悄悄塞回演示题**（见「接入真实 OCR / LLM」）；数据库用 SQLite 零依赖启动，便于直接验证逻辑。

---

## 快速启动

```bash
cd /workspace/server
python3 -c "from app.db import init_db; init_db()"   # 幂等：空库才建表 + 灌演示数据
python3 run.py                                       # 0.0.0.0:8000，支持 PORT 环境变量
```

| 地址 | 内容 |
|---|---|
| `http://localhost:8000/` | 前端交互原型（与服务端同域，便于后续接真实接口） |
| `http://localhost:8000/docs` | Swagger 接口文档，可直接在线调试 |
| `http://localhost:8000/api/health` | 健康检查 + 各表数据量 |

另开一个终端跑端到端演示：

```bash
python3 demo_flow.py
```

依赖：`fastapi`、`uvicorn`、`pydantic`（环境已预装），`requests` 仅演示脚本用。SQLite 为标准库，无需安装数据库。

---

## 目录结构

```
server/
├── app/
│   ├── main.py          FastAPI 应用 + 全部路由 + 静态原型托管
│   ├── db.py            SQLite 建表、知识点树/题库/历史错题种子数据
│   ├── schemas.py       请求体模型
│   ├── ai_adapter.py    ★ AI 能力适配层：OCR / 向量 / 打标（替换点集中在此）
│   ├── image_crop.py    题目原图保留：按 regions 从各页裁图，跨页题竖向拼接成一张长图
│   ├── classify.py      ★ 归类引擎：学科→知识点→错因→题型→难度→置信度 + 同题去重
│   ├── retrieve.py      ★ 题库检索：举一反三召回、组卷、判题
│   ├── review.py        ★ 复习引擎：艾宾浩斯计划、掌握度三态流转
│   └── stats.py         学情报告聚合
├── run.py               统一启动入口（读取 PORT / WEB_CONCURRENCY）
├── static/index.html    前端原型
├── data/mistakes.db     运行时生成
├── demo_flow.py         端到端链路演示
└── README.md
```

---

## 接口清单

| 模块 | 方法 | 路径 | 说明 |
|---|---|---|---|
| 基础 | GET | `/api/health` | 健康检查、数据量 |
| 基础 | GET | `/api/subjects` | 9 大学科 |
| 基础 | GET | `/api/knowledge-points` | 知识点树（按学科/父节点） |
| 基础 | GET | `/api/me` | 用户配置、额度、统计 |
| 首页 | GET | `/api/home` | 今日任务 + 薄弱知识点 + 最近录入 + 本周学情 |
| **录入** | POST | `/api/papers/upload` | 上传试卷（额度 +1） |
| **录入** | POST | `/api/papers/{id}/recognize` | OCR 切题 + 自动打标，返回带置信度的待确认卡片 |
| **录入** | PATCH | `/api/ocr-questions/{id}` | 人工修正题干/答案/补拍图形，并重新归类 |
| **录入** | POST | `/api/mistakes/confirm` | 批量入库（去重合并 + 生成复习计划） |
| 错题本 | GET | `/api/mistakes` | 六维筛选：学科/掌握度/知识点/错因/来源/时间/关键词 |
| 错题本 | GET | `/api/mistakes/{id}` | 详情：知识点路径、AI 分步解析、复习时间轴、同类题数 |
| 错题本 | PATCH | `/api/mistakes/{id}/tags` | 修改标签（写时间轴，影响后续推题） |
| 复习 | GET | `/api/review/today` | 今日/逾期任务，按优先级排序 |
| 复习 | POST | `/api/review/submit` | 答对晋级、答错回退，回写掌握度 |
| **题库** | POST | `/api/practice/generate` | 生成举一反三练习（答案隐藏） |
| 题库 | GET | `/api/practice/{id}` | 取练习题目 |
| 题库 | POST | `/api/practice/submit` | 判题 + 流水 + 可选回写复习计划 |
| 题库 | GET | `/api/questions` | 题库浏览 |
| 报告 | GET | `/api/report` | 学科雷达 / 错因分布 / 6 周趋势 / 薄弱排行 / 建议 |
| 导出 | POST | `/api/export/paper` | 组卷数据（可隐藏答案，供渲染 PDF） |
| 微信 | POST | `/api/wx/login` | 小程序 `wx.login` code2session（未配置密钥时为演示登录） |
| 微信 | POST | `/api/wx/h5-login` | H5 端登录：游客会话 / 微信网页授权 `snsapi_base`（uni-app 一码双端新增） |
| 图片 | POST | `/api/upload/image` | base64 试卷图上传，返回 `/uploads/xxx` 访问路径 |
| AI | GET | `/api/ai/status` | 查看当前真实/mock 通道与脱敏配置 |

统一响应：`{"code": 0, "msg": "ok", "data": {...}}`；错误走 HTTP 状态码 + `detail`。

---

## 题目原图保留（含几何图 / 函数图像 / 表格的题）

纯文本 OCR 会把题目里的图形丢掉，学生复习时题目不完整、根本无法作答。因此识别阶段除了文本题干，还会把**题目所在的原图区域**一起裁出来，并让这张图随错题走完全程：

1. 前端相机页先把拍 / 选的多张放进「待识别队列」（可预览、删除、加拍，最多 5 页），确认后点「开始识别」才**并发上传全部页**，`papers.image_urls` 的数组顺序即页序；服务端把 5 张按顺序一起喂给视觉模型（`_paper_images` / `ai_client.vision_json`）。拍完即上传会让用户没法补拍第 2 页，跨页题将永远缺图。
2. 视觉切题 prompt 要求模型为每题输出 `has_figure`（是否含图）、`regions`（`[{page_index, bbox}]`，bbox 为 `[x1,y1,x2,y2]`，图片宽高各归一化到 0~1000）、`cross_page`（是否跨页）；兼容旧的 `bbox` / `page_index` 单页写法。
3. `app/image_crop.py` 把 bbox 换算回像素、四周留白后从对应页原图裁出「整题图」，等比压缩成 JPEG 存到 `data/uploads/crops/`；纯本地操作，**不额外调用 AI**，不增加识别耗时。模型常只框住左侧半行文字，因此对从左侧起始且宽度 < 680（归一化）的框自动补齐到版心宽度。
4. 每题同时保存 `image_url`（题图，前端优先展示）、`paper_image_url`（兼容字段，第 1 页整卷原图）、`paper_image_urls`（**所有页**整卷原图）与 `image_regions`（用到了哪些页的哪个区域）。区域缺失 / 非法 / 裁剪失败时 `image_url` 自动回退整卷原图并把 `image_scope` 标为 `paper`，**原图一定不会丢**。
5. 图片字段沿 `ocr_questions → mistakes` 一路透传，错题列表 / 详情 / 今日复习 / 组卷导出接口都返回；老库启动时由 `db.py::_ensure_columns` 幂等补列，不重建表、不丢真实数据。
6. 前端 `question-image` 组件展示题图、点击可放大，「查看整卷（N 页）」可逐页预览全部原图；识别卡片提供「补拍/换图」，AI 裁剪不准时可手动拍一张单题图替换（`/api/upload/image` + `PATCH /api/ocr-questions/{id}`）。

### 跨页题（文字在第 1 页、图形或续问在第 2 页）

模型被要求把跨页的**同一道题合并成一条**：`stem` 拼接各页文字并标注「（图形见原图）」，`regions` 按页序给出多个区域，`cross_page: true`；`ai_adapter.py::_normalize` 另有同题号兜底合并，防止模型拆成两条。服务端对每个区域分别从对应页裁图，再**竖向拼接成一张长图**（统一宽度、页间留白 + 浅色分隔线），`image_scope` 标为 `cross_page`，随错题全程保留。前端标注「跨页题 · 已拼接 N 页原图」，仍可点开查看各页原始整卷图。

| 字段 | 含义 |
|---|---|
| `image_url` | 裁剪后的整题图（跨页题为多页拼接长图），或回退的整卷原图 |
| `paper_image_url` | 整卷原图（兼容字段，第 1 页） |
| `paper_image_urls` | 所有页整卷原图数组，可逐页核对上下文 |
| `image_regions` | 本题用到的页面区域数组（`page_index` / `bbox` / `ref`），便于追溯与重裁 |
| `has_figure` | 该题是否含图形 / 表格 |
| `cross_page` | 是否跨页题 |
| `image_scope` | `crop` 单页裁剪 / `cross_page` 多页拼接 / `paper` 整卷兜底 / `manual` 手动补拍 / `none` 无图 |

> 多页上传文件名带随机后缀，避免并发时毫秒时间戳撞车导致第 2 页覆盖第 1 页；单张图超过 8MB 会被上传接口拒绝，避免整卷图片把视觉请求撑爆。

---

## 核心实现要点

**归类（classify.py）**：学科术语词典打分 → 知识点「关键词命中 + 字符向量相似度」融合排序取 Top2 → 由「我的答案 vs 正确答案」差异特征推断错因（空题=思路卡壳、数值接近=计算失误、漏设问=审题偏差、选项错=概念不清…）→ 知识点基准难度 + 题干特征估计难度 → 综合置信度分三档，`< 0.70` 或缺正确答案时 `needs_review=true` 且默认不勾选。

**去重**：题干归一化指纹 + 字符 bigram 向量余弦相似度，`≥ 0.86` 判为同题，合并为一条并把 `error_count + 1`、复习间隔重置（字符向量对中文细微改写敏感，生产换 embedding 后阈值建议提到 0.92）。

**举一反三（retrieve.py）**：知识点硬过滤 → 难度 ±1.6 → 排除近 30 天做过 → 排除与原题相似度 > 0.82（避免原题重现）→ 按「知识点覆盖 45% + 难度梯度 20% + 区分度 20% + 文本差异 15%」打分 → 由易到难排序，末题替换为关联知识点的迁移变式题。候选被排除规则清空时**分级放宽**（30 天 → 7 天 → 不排除，难度带 1.6 → 2.0 → 2.6），避免题库冷启动阶段无题可推。

**复习（review.py）**：间隔 `[1,3,7,15,30]` 天；答对 `stage+1` 且连续 2 次答对升掌握度，走完全部间隔归档为「已掌握」；答错 `stage-1`、掌握度降级、错误次数 +1；每次结果写入 `mistake_timeline`。

**判题**：选择/填空题自动比对（答案归一化去空格与标点）；解答/证明题用自评（完全会/部分会/仍不会）或关键词匹配。

---

## 部署到公网

### 前置条件（真正卡上线时间的是这些，不是代码）

| 项 | 说明 |
|---|---|
| 服务器 | 2 核 4G 起，Linux，安全组放行 80 / 443 |
| 域名 + **ICP 备案** | 备案约 2～3 周，**最先启动**；小程序端还要把它加入 request 合法域名 |
| SSL 证书 | 放到 `certs/fullchain.pem` 与 `certs/privkey.pem`（免费证书即可） |
| 微信密钥（可选） | `WX_APPID` / `WX_SECRET`；不填则 `/api/wx/login` 自动走演示登录 |

### 方式 A：裸机 / 本机验证（最快，无需 Docker）

```bash
cd server
pip install -r requirements.txt
python3 -c "from app.db import init_db; init_db()"   # 幂等：空库才建表并灌种子数据
python3 run.py                                       # 默认 0.0.0.0:8000
curl http://127.0.0.1:8000/api/health
python3 demo_flow.py                                 # 13 步全链路自检
```

`run.py` 读取两个环境变量：`PORT`（注入端口，容器与发布平台会传）与 `WEB_CONCURRENCY`（worker 数，默认 1）。
例如 `PORT=9000 WEB_CONCURRENCY=2 python3 run.py`。生产常驻请用 systemd / supervisor 托管，不要前台裸跑。
当前用 SQLite，**多 worker 并发写可能 `database is locked`**，迁到 PostgreSQL 后再调大 worker 数。

### 方式 B：Docker Compose（推荐生产）

```bash
cd server
cp .env.example .env          # 可选，不建也能起：未配密钥时自动走演示登录
mkdir -p certs                # 放入 fullchain.pem、privkey.pem
# 编辑 nginx.conf，把 api.example.com 换成已备案域名
docker compose up -d --build
docker compose logs -f api
curl https://你的域名/api/health
```

编排含 `api`（FastAPI）与 `nginx`（HTTPS 终止、TLS 1.2+、12MB 上传、`/uploads` 静态直出）两个容器。
`./data` 挂载到容器内 `/app/data`——**SQLite 库和上传图片都落在这里，重启和升级不会丢**，备份只需打包 `data/`。

> 国内服务器常拉不动 `python:3.11-slim`（Docker Hub 鉴权不可达）。二选一：
> 1. 在 `/etc/docker/daemon.json` 配 `registry-mirrors` 后重启 docker；
> 2. 用构建参数换源：`docker build --build-arg PYTHON_IMAGE=<国内镜像地址> -t mistake-api .`
>
> Dockerfile 首行已用 `ARG PYTHON_IMAGE` 预留替换口。

### 方式 C：H5 与 API 同域（前端零改动，最省心）

把 uni-app 的 H5 产物交给 nginx 直接托管，`/api` 反代到 FastAPI：

```nginx
root /var/www/h5;                 # 拷贝 uniapp/dist/build/h5/* 到此
index index.html;
location /api/     { proxy_pass http://api:8000;  # 沿用 nginx.conf 的 proxy_set_header
                     proxy_set_header Host $host; }
location /uploads/ { alias /var/www/uploads/; }
```

H5 用 hash 路由（`#/pages/...`），刷新不会 404，**不需要 `try_files` 回退**。

### 前端怎么连上服务端

| 端 | 需要改的开关（`uniapp/src/config/index.js`） |
|---|---|
| 共用 | `USE_MOCK: false` |
| H5 同源部署 | `H5_API_BASE: ''`（dev 由 vite proxy 转发，生产由 nginx 反代） |
| H5 分离部署 | `H5_API_BASE: 'https://api.example.com'`（服务端 CORS 已开） |
| 小程序 | `API_BASE_URL: 'https://api.example.com'` + 公众平台配置 request 合法域名 |

改完执行 `npm run build:h5` / `npm run build:mp-weixin` 重新出包。

⚠️ 两个上线前必须处理的点：CORS 目前是 `allow_origins=["*"]`（为联调方便），**生产要收紧成白名单**；鉴权目前靠请求里的 `user_id` 参数，**必须换成 JWT / 会话中间件**（见下方迁移清单）。

### 方式 D：发布成在线预览（免服务器，适合演示/评审）

已实测跑通一次。平台用 `$PORT` 字面替换（不注入环境变量），所以启动命令用位置参数传端口：

```bash
# 1. 临时把 uniapp/src/config/index.js 的 USE_MOCK 设为 false，构建 H5 后还原
# 2. 组装单端口目录 deploy/：app/ + run.py + requirements.txt + static/(H5 产物) + data/
# 3. 发布（重复发布保持同一链接，内容会被覆盖）
node <sites>/scripts/publish.js --dir /workspace/deploy --language python \
  --start-cmd 'python3 run.py $PORT' --install-cmd ""
```

`deploy/app/main.py` 额外挂载了 `/assets`（uni-app 的 JS/CSS）并提供 `/prototype`，因此一个端口同时提供 H5、25 个接口与 `/docs`。

**实测踩过的三个坑（已修在源码里，别回退）**：

1. 平台用 `?sharecode=` 作访问凭据并种 `__wb_rsc` cookie，`uni.request` 的 XHR 未必携带 → `/api` 返回 403。`request.js` 的 `attachShareCode()` 把凭据显式透传到 API query，常规域名无此参数时零副作用。
2. H5 端**绝不能**读 `globalData.apiBase`——那是小程序专用的绝对地址（`http://127.0.0.1:8000`），会导致公网部署的请求全部打到本地并弹「网络异常」。已用 `#ifndef MP-WEIXIN` 隔离，H5 一律走 `apiBase()`。本地开发时 8000 端口恰好有服务，所以这个问题只在公网暴露。
3. 发布平台对 Python 项目默认找 `app.py` / `main.py`，必须用 `--start-cmd` 显式指定 `run.py`。

### 验收清单

- `GET /api/health` 返回 `{"code":0,"data":{"status":"running","db":"sqlite",...}}`
- `GET /docs` 可打开，25 个接口路径可见
- `python3 demo_flow.py` 13 步全通
- 前端切 `USE_MOCK=false` 后，首页 / 错题本 / 答题 / 学情报告能拉到真实数据
- 上传一张试卷图，返回的 `/uploads/xxx` 可访问

小程序端的完整上线步骤（AppID、类目、隐私指引、提审）另见 `../miniprogram/DEPLOY.md`。

---

## 接入真实 OCR / LLM（去掉 mock）

适配层已改成**双通道**：配置了 key 走真实云模型；只有未配置 key / 没传图片时才使用本地演示数据，服务不会因 AI 故障返回 500。

> 特别注意：视觉模型返回空数组 `[]` 是**合法结果**（图片里没有错题，或压根不是试卷）。
> 早期版本把它当成解析失败并回落三道演示题，导致传一张无关照片也会看到假题。
> 现在真实通道下 0 道题会原样返回，识别接口带上 `hint` 提示用户重拍，前端展示空状态。

### 1. 配置

```bash
cd server
cp .env.example .env
```

| 变量 | 说明 | 示例 |
|---|---|---|
| `AI_BASE_URL` | OpenAI 兼容端点（自动拼 `/chat/completions`、`/embeddings`） | `https://ark.cn-beijing.volces.com/api/v3` |
| `AI_API_KEY` | 密钥 | `sk-...` / `ark-...` |
| `AI_VISION_MODEL` | 视觉模型，负责试卷切题 + OCR | `doubao-seed-2.1-pro`、`qwen-vl-max` |
| `AI_TEXT_MODEL` | 文本模型，负责结构化打标 | `doubao-seed-2.0-mini`、`deepseek-chat` |
| `AI_EMBED_MODEL` | 可选，题干向量 | `doubao-embedding-vision` |
| `AI_TIMEOUT` / `AI_MAX_RETRIES` | 超时秒数 / 重试次数 | `90` / `1` |

支持任意 OpenAI 兼容服务（方舟、混元、通义千问、智谱、DeepSeek、OpenAI、本地 vLLM），**不绑定厂商**，换模型只改环境变量。

**线上已跑通的一套配置（火山方舟 Agent Plan）**：

```ini
AI_BASE_URL=https://ark.cn-beijing.volces.com/api/plan/v3
AI_VISION_MODEL=doubao-seed-2.1-pro      # 视觉切题 + OCR，实测 11~25s
AI_TEXT_MODEL=doubao-seed-2.0-mini       # 整卷批量打标，约 9s
AI_EMBED_MODEL=doubao-embedding-vision   # 2048 维，单次 input 上限 10 条
AI_TIMEOUT=90
```

> ⚠️ **合规提醒**：方舟官方文档明确说明，Agent Plan 个人订阅套餐的「文本生成模型及向量化模型不可用于 API 调用」，在自研服务中直接使用该 Base URL 与专属 Key 可能被判定为滥用，导致订阅停用或账号封禁。正式上线请改用**后付费普通 API Key**：`AI_BASE_URL=https://ark.cn-beijing.volces.com/api/v3`，模型名换成控制台的 Model ID / Endpoint ID，业务代码无需改动。当前配置仅用于联调验证。

### 2. 生效方式

`run.py` 启动时自动读取同目录 `.env`（`os.environ.setdefault`，不覆盖已注入的环境变量）：

- 裸机 / Docker：`cp .env.example .env` 填好 → 重启服务
- 在线预览发布目录：`cp .env /workspace/deploy/.env` → 重新发布（会重启进程）

⚠️ `.env` 放**项目根目录**，不要放进 `static/`（会被静态服务公开）。

### 3. 验证

```bash
python3 check_ai.py                    # 真实调用：LLM 打标 + 视觉切题 + embedding
curl https://你的域名/api/ai/status    # 查看当前 real / mock，密钥脱敏
```

`check_ai.py` 会生成一张测试试卷图并真实请求视觉模型，逐项打印是真实通道还是回落。识别接口返回里也带 `ai_mode: "real" | "mock"`。

### 4. 真实通道做了什么

| 环节 | 真实实现 | 失败回落 |
|---|---|---|
| 试卷切题 | 视觉模型读上传的试卷图，按题号切分、过滤手写、只提错题，输出结构化 JSON（含 `has_figure` / `bbox` / `page_index`） | 真实通道：返回空结果 + `hint` 提示重拍；仅「未配 key / 无图」的离线演示返回 3 道演示题 |
| 题目原图 | `image_crop.py` 按 `regions` 从对应页裁出含图形的整题图，跨页题拼接多页；同时保留全部整卷原图 | 区域缺失/非法时回退整卷原图，原图不丢 |
| 知识点打标 | LLM 从**数据库知识点清单**中选 1-2 个 ID，输出学科/错因/题型/难度/置信度；代码校验枚举与 ID 合法性 | 本地规则打标 |
| 题干向量 | `/embeddings`（配置 `AI_EMBED_MODEL` 后） | 字符 bigram 哈希 |

所有外部调用集中在 `app/ai_client.py` + `app/ai_adapter.py`，业务层零改动。图片由 `main.py::_paper_images` 从 `data/uploads/` 读成 data URI 传给视觉模型，最多 3 张、单张 ≤ 8MB。

为控制延迟与并发，做了四处工程处理：

- **整卷批量打标**：`classify_batch()` 一次 LLM 调用为所有切出的题打标，避免 N 道题串行等待 N × 10 秒；返回条数不符时整批回落规则。
- **向量缓存 + 启动预热**：`TextVector.warmup()` 在启动时批量把题库 / 错题 / 知识点文本算成向量（方舟 embeddings 单次 input 上限 10 条，按 8 条分批），之后相似度计算全部命中进程内缓存，举一反三 / 错题详情不再逐条发 HTTP。
- **AI 调用不持数据库写锁**：`recognize` 把视觉与打标放在数据库事务之外，避免 20 多秒的 AI 调用阻塞并发写入。
- **阈值按向量口径切换**：真实 embedding 与字符 bigram 分布不同（同题改写 0.93、同知识点 0.50~0.65、跨学科 0.29），去重 / 解析匹配阈值由 `vector.thresholds()` 动态取值。
- **归类结果不丢失**：识别阶段的 LLM 打标按 `ocr_id` 缓存，确认入库时若客户端未回传标签则复用，避免退化成规则打标。

### 5. 成本与注意

- 按量计费，主要成本是视觉模型（整卷图片 token）与打标（整卷一次）；建议上传前压缩图片、整卷一次切题。已实测整卷识别约 27~40 秒，前端 `REQUEST_TIMEOUT` 需 ≥ 90 秒。
- 订阅套餐（如方舟 Agent Plan）通常限制「仅用于指定 AI 工具」；正式上线请用后付费 API Key，避免订阅被停用。
- 公式 / 图形识别质量取决于所选视觉模型；置信度 `< 0.70` 的题仍标 `needs_review` 且默认不入库，保留人工确认环节。
- 生产环境应给 AI 调用加限流、重试预算与降级告警（当前仅超时 + 重试）。
- 未成年人试卷原图属敏感数据，接入第三方模型前需完成隐私合规评估，并在用户隐私保护指引中声明。

---

## 生产迁移清单（当前 MVP 与生产环境的差距）

| 项 | 当前 | 生产 |
|---|---|---|
| 数据库 | SQLite | PostgreSQL + **pgvector**（HNSW 索引），表结构可原样搬 |
| OCR | 已支持视觉模型真实切题（`AI_VISION_MODEL`）；仅未配置 key 时用演示题，真实通道识别不到错题返回空结果 | 专用印刷体 OCR + 公式识别 + 版面切分；图像透视矫正/去手写用 OpenCV 前置处理 |
| 归类 | 已支持 LLM 结构化打标（`AI_TEXT_MODEL`）；未配置/失败回落本地规则 | 知识点「向量召回 + 规则 + LLM 重排」三路融合 + 人工复核闭环 |
| 向量 | 已支持 `/v1/embeddings`（`AI_EMBED_MODEL`）；否则字符 bigram 96 维 | pgvector + HNSW 索引，题干向量入库 |
| 图片 | 只存 URL 字符串 | COS 加密存储 + CDN + 生命周期管理 |
| 鉴权 | `user_id` 参数 | 微信 `code2session` → JWT / 会话，接口全部带鉴权中间件 |
| 额度 | 简单计数 | Redis 原子计数 + 每日 0 点重置 |
| 复习提醒 | 接口查询 | 定时任务 + 微信订阅消息（需提前申请模板） |
| 组卷 | 返回 JSON | 接 WeasyPrint / 小程序端渲染 PDF |
| 并发 | 每请求新建连接 | 连接池、读写分离、预聚合日报 |
| 合规 | 无 | 未成年人数据最小化、原图仅本人可见、题库版权标注、AI 生成题验算审核 |

**替换入口全部集中在 `app/ai_adapter.py`**：`OCRAdapter.cut_questions` / `TextVector.encode` / `LLMClassifier.classify`，业务层不依赖具体实现。

---

## 已知限制

- 题库为 30 道演示题、知识点树 30 个节点，仅覆盖数学/物理/化学/英语等部分章节；真实产品需按教材版本逐章补齐。
- 未配置 AI key 时打标是规则实现，对未见过的题干会退化为默认学科与知识点，置信度自动降低并转人工确认；配置后走 LLM（见「接入真实 OCR / LLM」）。
- 微信登录已实现（配置 `WX_APPID` / `WX_SECRET` 后自动走真实 code2session）；订阅消息推送定时任务、PDF 文件生成、多租户与老师/家长角色待补。
- 图片上传当前落本地磁盘 `data/uploads/`，生产应换 COS 直传 + CDN。
- 客观题判题仅比对选项字母，未做答案等价（如分数化简）判断。
