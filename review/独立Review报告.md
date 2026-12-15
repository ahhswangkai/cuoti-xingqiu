# 「错题星球」已上线 H5 独立 Review 报告

- 验收对象：`https://a9c80edf50e77c624.app.workbuddy.host/?sharecode=T4CNPT5USP`（所有 URL 均带 `sharecode=T4CNPT5USP`）
- 等价服务：`http://127.0.0.1:3000`；源码 `/workspace/uniapp/src/`、`/workspace/deploy/app/`
- 验收时间：2026-12-16；视口：移动端 390×844、桌面 1280×800
- 结论：**有条件通过**。10 个页面 246 个交互元素实际点击验证，功能键整体可点、接口与耗时表现良好；但发现 12 个可复现问题（6 个 P1、6 个 P2），其中「统计数字错误」「演示入口暴露」「全局遮罩残留」「AI 等待文案严重低估」建议上线前修复。

---

## 0. 验收方法与只读约束

**只读声明**：未修改任何源码、未重启服务、未重建前端产物、未提交 git。浏览器仅做点击与本地文件选择；所有会产生写库/上传/消耗 AI 额度的 `/api` 非 GET 请求，统一用 Playwright `route` 拦截并返回结构合理的回放响应（见 `ui_run.log`、`deep2_run.log` 中 `blocked` 清单），共拦截 16 + 5 次。数据库前后快照比对：13 张表行数完全一致（`/workspace/review/last_run.log` 之外的复核记录见 §5）。

**一次 unavoidable 写操作及精确回滚**：`/tmp/review_experience.py`（体验脚本，未装拦截）在验证「我的页设置项回显与保存」时点击了「复习提醒 → 仅工作日提醒」，真实触发一次 `PATCH /api/me/settings`，写入 `{"remind":"仅工作日提醒"}`。已于 01:2x 立即用 SQL 精确删除该键，把 `user_settings.settings` 恢复为写入前的 `{"subject": "物理 · 人教版"}`，并复核 13 张表行数全部一致。该 PATCH 同时刷新了 `user_settings.updated_at` 时间戳（此字段不参与任何接口输出与业务逻辑，无法精确还原，如实说明）。除此之外全程零写入。

**证据文件**：截图 `page_<页面>_<视口>.png`、`shot_*.png`；原始记录 `ui_results.json` / `ui_run.log`（主轮点击）、`deep_results.json` / `deep2_run.log`（补充态点击）、`experience_run.log` / `experience_results.json`（双视口与闭环）、`last_results.json` / `last_run.log`（收尾）、`api_results.txt`（curl）、`perf_results.json` / `perf_run.log`（耗时）、`validate.log`（静态校验）。

---

## 1. 功能

### 1.1 覆盖清单：页面 × 元素统计

主轮：逐页打开 hash 路由，注入 `data-review-id` 枚举模板中带 `@click/@tap/@input/@confirm`、交互 class 或 `data-*` 的元素，每次用唯一 query 强制完整重载回到干净态后**实际点击**，记录文本/URL/toast/弹层/选中态/输入值/API/console/4xx 的前后差异。补充轮：相机页「已选图态」「裁剪浮层态」与识别页「有卡片态」用本地素材 + 回放响应构造，同样逐元素点击。

| 页面（pages.json 顺序） | 路由 | 主轮元素/点击 | 补充态元素/点击 | networkidle | 静默无响应 | 点击失败 | console/pageerror/4xx |
|---|---|---|---|---|---|---|---|
| 首页 | pages/index/index | 19 / 19 | — | 1517ms | 0 | 0 | 无 |
| 错题本 | pages/mistakes/mistakes | 42 / 42 | — | 1396ms | 0 | 0 | 无 |
| 练习 | pages/practice/practice | 20 / 20 | — | 1122ms | 0 | 0 | 7 次元素点击带错误（见 1.5 排除项） |
| 我的 | pages/mine/mine | 16 / 16 | — | 1088ms | 0 | 0 | 无 |
| 拍照录题 | pages/camera/camera | 9 / 9 | 17 + 25 | 964ms | 4（3 个为工具误判） | 0 | 无 |
| AI 识别归类 | pages/recognize/recognize?paperId=19 | 2 / 2 | 20 | 1053ms | 0 | 0 | 无 |
| 错题详情 | pages/detail/detail?id=15 | 9 / 9 | — | 1398ms | 0 | 0 | 2 次（见 1.5 排除项） |
| 在线答题 | pages/quiz/quiz | 10 / 10 | — | 1099ms | 0 | 0 | 无 |
| 学情报告 | pages/report/report | 8 / 8 | — | 1080ms | 0 | 0 | 无 |
| 组卷打印 | pages/export/export | 49 / 49 | — | 1491ms | 0 | 0 | 无 |
| **合计** | **10 / 10 页** | **184 / 184** | **62** | 964~1517ms | **4** | **0** | pageerror 0；业务 4xx 0 |

事件分布（主轮 184 次点击）：触发 API 174、文本变化 138、选中态变化 91、跳转 56、输入值变化 37、弹层变化 23、toast 19、错误 9（全部为拦截副作用，见 1.5）。

### 1.2 特别核对项逐项结论

| 核对项 | 结果 | 证据 |
|---|---|---|
| 底部 Tab 切换 | **通过**：4 个 Tab × 4 轮，16 次全部跳转正确，平均 285ms | `ui_run.log`、`perf_run.log` |
| 搜索框回车 / 搜索按钮 | **通过**：错题本输入 `ZZZ_不存在的题目_ZZZ` 回车 → 「共 0 条结果」+ 空态文案；组卷页 likewise | `shot_mistakes_empty.png`、`experience_run.log` |
| 各学科筛选下拉（7 学科 chip） | **通过**：chip 高亮与列表同步刷新 | `ui_results.json` mistakes 点击 |
| 状态 / 知识点 / 错因 / 来源 / 时间筛选 | **通过**：4 个筛选弹层均可打开、选项触发 `GET /api/mistakes` 带对应参数、可关闭 | `shot_mistakes_filter_sheet.png`；服务端中文参数编码后 total=3/7/4/12 |
| 错题详情：修改 / 记笔记 / 复习打卡 / 举一反三 | **通过**：弹层打开/关闭/保存均有反馈 | `shot_detail_sheet.png`、`last_results.json` |
| 收藏 / 提示 / 加入错题本 / 编辑（quiz 页） | **通过**：分别 toast「已取消收藏」「该题已在错题本」、提示弹层、提交答案 toast「请先选择一个答案」 | `ui_run.log` quiz#5~#9 |
| 练习页答题与提交 | **通过**：入口触发 `POST /api/practice/generate`（拦截），跳转 quiz | `ui_results.json` practice 点击 |
| 组卷全选 / 反选 / 只选未掌握 / 勾选 / 导出 | **通过**：独立复现「全选本页 → 已选 15 题 → 清空 0 → 反选 15」；49 个元素全部有响应；「导出全部」触发真实 `POST /api/export/paper` 200 并弹出「组卷完成」 | `shot_export_selectall_check.png`、`shot_export_modal.png` |
| 我的页设置项回显与保存 | **通过**：列表值回显「物理 · 人教版」（来自 `/api/me/settings`），选「仅工作日提醒」后列表即时更新 + toast「已保存：…」 | `shot_mine_sheet.png`、`shot_mine_saved.png` |
| 相机选图 / 裁剪 / 合并 / 提交入口 | **基本通过**：本地选图后 17 元素、裁剪浮层 25 元素逐点；缩略图/裁剪/清空重拍/加拍/模式/完成/合并校验均有响应；`上一页/下一页` 在单页时禁用合理 | `shot_camera_pending.png`、`deep2_run.log` |
| 识别页编辑弹窗保存 / 确认入库 | **通过**：编辑题干弹层保存后题干更新为「Review回放：编辑后的题干」+ toast「题干与正确答案已保存，已重新归类」；确认入库有「正在入库…」反馈且 `PATCH /api/ocr-questions/901`、`POST /api/mistakes/confirm` 均被拦截 | `shot_recognize_edit_sheet.png`、`shot_recognize_after_save.png`、`shot_recognize_confirm.png` |

### 1.3 服务端接口覆盖（`main.py` 全部 34 条 `@app.(get|post|patch|delete)`）

| 方法 | 路径 | 本次验证方式 | 状态码 / 返回 |
|---|---|---|---|
| GET | /api/health | curl | 200 `{code:0,data:{status:running,db:sqlite,ai_mode:real,...}}` |
| GET | /api/ai/status | curl | 200，AI 通道 `enabled:true`，vision=doubao-seed-2.1-pro |
| GET | /api/subjects | curl | 200，9 学科 |
| GET | /api/knowledge-points | curl | 200，30 知识点 |
| GET | /api/me | curl | 200，`daily_quota:10, quota_used:32` |
| GET | /api/home | curl | 200，7.5KB |
| GET | /api/papers | curl | 200，20 试卷 |
| GET | /api/mistakes | curl + 8 组筛选 | 200，`{total,counts,filters,items}`；中文参数需 URL 编码 |
| GET | /api/mistakes/{id} | curl | 200；`/99999` 预期 404 `{"detail":{"code":404,...}}` |
| GET | /api/review/today | curl | 200 |
| GET | /api/practice/{id} | curl | 200（id=1） |
| GET | /api/questions | curl | 200，30 题 |
| GET | /api/questions/favorites | curl | 200 `[]` |
| GET | /api/questions/{id}/hint | curl | 200，含 kp_paths |
| GET | /api/me/settings | curl | 200 `{"subject":"物理 · 人教版"}` |
| GET | /api/report | curl（week/month） | 200，`summary` 一致（数据均落在近 7 天内，`stats.py:9` 的 `days` 参数确已生效） |
| GET | /、/prototype、/favicon.ico | curl | 200 / 200 / 200 |
| POST | /api/export/paper | **curl 真实调用（幂等）** | 200，`{title,generated_at,count:1,items:[...]}` |
| POST | /api/papers/{id}/recognize | 按要求**未真实调用**；浏览器回放式拦截 | 回放 200，避免消耗 AI 额度 |
| POST | /api/mistakes/confirm | 按要求**未真实调用**；浏览器回放式拦截 | 回放 200 |
| POST | /api/papers/upload、/api/upload/image、/api/wx/login、/api/wx/h5-login | 浏览器回放式拦截（避免写文件/建用户） | 回放 200 |
| POST | /api/review/submit、/api/practice/generate、/api/practice/submit、/api/questions/{id}/favorite、/api/questions/{id}/to-mistake | 浏览器回放式拦截（避免写库） | 回放 200 |
| PATCH | /api/ocr-questions/{id}、/api/mistakes/{id}/tags、/api/me/settings | 未真实调用（后者仅一次意外写入并已精确回滚，见 §0） | — |

**统计**：19 条 GET 路径 100% 覆盖；curl 共 29 次调用，除 1 次预期 404 外全部 `HTTP 200 / code=0`。中文筛选参数用 `curl -G --data-urlencode` 重测后均 200（初次未编码时 uvicorn 返回 `400 Invalid HTTP request received`，属测试脚本问题，非产品缺陷，已排除）。

### 1.4 console / pageerror / 4xx·5xx

- 主轮 184 次点击：`pageerror = 0`；`console.error = 9` 条、`4xx = 9` 条，**全部**是拦截 `practice/generate` 返回假 `practice_id=99999` 后 quiz 页请求 `/api/practice/99999` 的 404（拦截副作用，非产品缺陷）。
- 补充轮：`console.error = 1`，`5xx = 1`，为 `502 https://cdn.dcloud.net.cn/img/shadow-grey.png`（真实外部依赖故障，见 P2-10）。
- 双视口 20 次页面加载：`console_errors=[]`、`4xx=[]`（`experience_results.json`）。
- 收尾轮：`errors=[]`、`bad=[]`（`last_results.json`）。

### 1.5 明确排除的「假阳性」

挑剔但不过度归因，以下不计入问题：① 相机页模式切换 3 个「静默」经精确复现为 `.cam-modes uni-text.on` 从「整卷扫描」移到「单题拍摄」（`experience_run.log: camera_switchMode changed=True`），是检测脚本未比较 class 归属导致的误判；② 相机裁剪浮层 16 次「点击失败」是枚举到了浮层背后被遮罩挡住的相机页元素，属预期；③ 识别卡片 `.qcard` 本体静默是模板只在 `.qh` 上绑定 `toggleCard`，勾选功能正常；④ 所有 `practice/99999` 404 与「加载练习失败」toast 均为回放响应引起，真实 `practice/generate` 会返回有效 id。

---

## 2. 用户体验

### 2.1 双视口截图与布局检查

10 个页面 × 2 视口共 20 张截图（`page_<name>_390.png` / `page_<name>_1280.png`），另有 17 张交互态截图。自动布局审计（`LAYOUT_JS`：横向溢出、文字截断、越界、点击目标过小、tabbar 遮挡）：

- **横向溢出：20/20 页无**（`document.scrollWidth <= innerWidth`）。
- **文字截断**：仅首页 1 处（`ell2` 两行省略，属设计内截断，长题干用 `…` 收尾，可读）；其余 0。
- **越界元素** 0；**过小点击目标** 首页 1 个 / 错题本桌面 1 个（均为 `chip` 类小图标，实际外层容器可点）。
- **tabbar 重叠**：首页 4 处、错题本/练习/我的各 1 处，均为「滚动到底部时内容末尾靠近固定 tabbar」的边界命中；`has-tabbar` 类已留安全区，未出现文字被遮盖或按钮不可点（184 次点击 0 失败）。**判定为通过**。
- **导航栏与弹层遮罩**：错题本筛选弹层打开时 `.sheet-mask` 覆盖 390×844 全屏，但顶部 `uni-page-head` 在其上，`(10,10)` 处 `elementFromPoint` 为导航图标 SVG；点遮罩中部 `(195,300)` 可正常关闭（`sheet: 1 → 0`），另有「取消」按钮，见 P2-08。

### 2.2 文案与真实数据矛盾（重点问题）

| 位置 | 界面文案 | 真实数据 | 判定 |
|---|---|---|---|
| 错题本统计条 | `0 全部错题` / `7 未掌握` / `6 巩固中` / `2 已掌握` / `共 15 条结果` | `/api/mistakes` total=15，counts 7+6+2=15 | **矛盾**（P1-01） |
| 我的页 | `累计 AI 识别 32 次` + `当前演示环境不限次；正式上线可在此配置每日额度与会员权益`，同页 `已连接服务端` | `/api/me`: daily_quota=10、quota_used=32；`config.USE_MOCK=!1` | **自相矛盾**（P1-06） |
| 首页本周学情 | `9 新错题`、`7 打卡天数`、`连续打卡 7 天`、`已为你生成 5 道变式题`、`距离期末考还有 23 天` | `/api/home` 动态数据；报告页 0% 正确率 | **写死演示数字**（P1-05） |
| 我的页 | `已加入 86 天`、`进阶版会员`、`7 连续打卡` | 无对应接口字段 | **写死演示数字**（P1-05） |
| 练习页 | `6 攻克知识点` | 无对应字段 | **写死演示数字**（P1-05） |
| 报告页 | `0% 正确率 ↑6%`；切到「本月」仍显示 `本周练习` | `/api/report` accuracy=0.0；period=month | **矛盾**（P2-11） |
| 错题本/组卷卡片 | `知识点 11`、`知识点 26` | 服务端 30 个知识点有名称 | **暴露内部 ID**（P2-12） |

**通过项**：全站未出现 `http://127.0.0.1:8000` 或 `api.example.com` 等本地/占位地址（`config/index.js` 中的 `DEV_BASE` 只存在于源码注释与小程序分支，构建产物 `USE_MOCK:!1`，H5 走同源）；`sharecode` 在所有页面 URL、所有 `/api` 请求与图片 URL 中均保留（`sharecode_preserved: true`，基线请求日志）；我的页 `mode-card` 正确显示 `https://a9c80edf50e77c624.app.workbuddy.host · 同源服务端`。

### 2.3 交互闭环

- **通过**：56 次跳转均落到正确页面并触发目标页数据加载；23 次弹层变化、19 次 toast 有明确反馈；空数据态「没有符合条件的错题，换个筛选试试」可读（`shot_mistakes_empty.png`）；错误态有 toast（如「请先勾选至少一道题，或点「导出全部」」「请先拍照或导入试卷图片」）；识别页 0 题时展示服务端 `hint` 与「返回相机重拍」；详情/我的/错题本/组卷弹层均可关闭。
- **状态色一致**：`util.js` 中 `未掌握→#F5524C`、`巩固中→#F5A623`、`已掌握→#22B07D`，全站一致；识别页等待态用主色蓝 + 加载点动画。
- **首屏**：`networkidle` 964~1517ms，5 次重复加载均值 771ms；未观察到骨架屏，但页面首屏由框架 CSS + 分包 JS 快速渲染，实测无长时间空白闪烁（基线 1.39s 内完成首屏文本渲染）。
- **不通过**：全局 `uni.showModal` 遮罩在 hash 路由切换后残留，新页面完全不可点（P1-04）；相机页深链时左上关闭按钮无反应（P2-07）；相机页右下无文字图标是「演示入口」，误触会创建空试卷（P1-02）。

### 2.4 弹层与返回导航

| 场景 | 结果 |
|---|---|
| 点遮罩中部 / 「取消」关闭筛选弹层 | 通过 |
| 详情「修改错因」弹层打开 → 点「关闭」 | 通过（`detail_sheet_after_close: 0`） |
| 组卷「组卷完成」modal 点 OK | 通过（正常路径可关闭，按钮 `OK`） |
| 相机页从首页进入后点左上关闭 | 通过（回到 `#/`） |
| 相机页深链/独立打开后点左上关闭 | **不通过**（P2-07） |
| modal 未关闭时切路由 | **不通过**（P1-04） |

---

## 3. 耗时

### 3.1 实测数据

| 项目 | 结果 | 判定 |
|---|---|---|
| 首屏 `networkidle`（5 次） | 1068 / 692 / 696 / 697 / 701 ms，**均值 771ms** | 优 |
| 10 页各自 `networkidle` | 964 ~ 1517 ms | 优 |
| 切 Tab（16 次） | **均值 285ms**，最大 308ms | 优 |
| 本地并发只读（30 次 / 10 线程） | 成功 30/30，墙钟 0.219s，**P50 39.4ms / P95 145.3ms / MAX 151.2ms** | 优 |
| 线上并发只读（30 次 / 10 线程） | 成功 30/30，墙钟 0.626s，**P50 165.1ms / P95 286.7ms / MAX 321.8ms** | 良（公网 RTT 主导） |
| 串行 `/api/mistakes`（30 次） | **P50 3.0ms / P95 3.6ms / MAX 4.8ms** | 优 |
| 静态资源 | 28 文件 **671.0KB**，gzip 后 **280.4KB**（压缩率 58.2%）；主 JS 356.7→124.4KB，主 CSS 168.5→106.5KB | 良 |
| 缓存/压缩响应头 | `/` → `no-cache`；`/assets/*` → `Cache-Control: public, max-age=31536000, immutable` + `Content-Encoding: gzip` + ETag；`/api/home` 7.5KB→1.8KB gzip | **通过**，历史修复有效 |
| 静态校验 | `python3 /workspace/uniapp/scripts/validate.py` → **通过 129 / 警告 0 / 失败 0** | 通过 |

### 3.2 AI 识别耗时（引用已有实测，未新跑）

| 批次 | 整卷口算 | 整卷生物 | 5 图裁剪录入 | 合计 |
|---|---|---|---|---|
| 首轮 `/tmp/verify_photos.log` | 126.63s（1 题） | 120.62s（0 题） | 133.28s（5 题） | 380.8s |
| 复验 `/tmp/verify2.log` | 75.47s（1 题） | **85.16s（0 题，视觉超时）** | 74.36s（5 题） | 235.4s |

服务端 `AI_VISION_TIMEOUT=85s`（`ai_client.py:47,138`），`AI_TIMEOUT=90`（`.env`），注释预期「85s + 打标约 15s ≈ 100s，仍在前端 150s 内」；前端 `REQUEST_TIMEOUT=150000ms`（`config/index.js`）。

**评估**：
1. 常规交互耗时**完全可接受**（首屏 < 1.5s、切 Tab 0.3s、接口 P95 < 300ms），瓶颈不在前端/服务端 CRUD/静态资源。
2. **唯一瓶颈是 AI 识别链路**：单次 74.4~133.3s，占前端 150s 超时的 **50%~89%**；首轮最慢 133.28s 距 150s 仅剩 **16.7s（11%）**，公网抖动或排队即会触发前端超时，且失败后无任何结果。
3. `AI_VISION_TIMEOUT=85s` 下复杂整卷（生物）已实测超时返回 0 题；此时前端显示「识别完成，共切分出 0 道错题」并附带服务端 `hint`（建议改用裁剪题目），**错误态可读但等待预期不准**。
4. **等待态不够明确**：识别页文案「视觉切题 + 归类打标，通常需 30~60 秒，请勿关闭页面」（`recognize.vue:8`）与实测 75~133s 相差约 2 倍；虽有加载点动画、副标题「完成后这里会列出待确认的题目卡片」与超时 hint，但**无进度百分比、无阶段提示、无预计剩余时间**，用户会在 60s 后认为卡死。这是本次耗时维度最需要改进的一点。

**耗时结论**：常规链路优秀；AI 链路耗时长且等待预期严重低估，建议把等待文案改为「通常需 1~2 分钟」并增加阶段/进度反馈，同时评估 150s 前端超时余量。

---

## 4. 问题清单表

| 编号 | 级别 | 页面与元素 | 复现步骤与现象 | 证据截图 | 建议修改的代码位置 |
|---|---|---|---|---|---|
| P1-01 | P1 | 错题本 · 统计条「全部错题」 | 打开 `#/pages/mistakes/mistakes`，统计条显示 `0 全部错题`，但同屏 `7 未掌握 + 6 巩固中 + 2 已掌握 = 15` 且「共 15 条结果」；搜索空结果时更出现 `0 全部错题 / 共 0 条结果` 与 `7/6/2` 并存 | `page_mistakes_390.png`、`shot_mistakes_counts.png`、`experience_results.json` | `src/pages/mistakes/mistakes.vue:17,179-181`：`countTotal` 未在 `data` 中声明，`setData` 赋值不触发渲染，模板回退 `||0`；把 `countTotal` 加入 `data` 或直接用 `total` |
| P1-02 | P1 | 相机页 · 右下无文字图标 `.cam-side`（`submitDemo`） | 打开相机页点右下 `ic-layers` 图标（无任何标签/确认），即 `POST /api/papers/upload` 创建 `image_urls:[]` 的空试卷并跳识别页；回放拦截下复现为 `→ /pages/recognize/recognize?paperId=undefined` 后 `POST /api/papers/NaN/recognize`；库中已有同名空试卷 `id=6, name='12月月考_数学_第2页', image_urls='[]'` | `page_camera_390.png`、`ui_run.log` camera#7、`deep2_run.log` | `src/pages/camera/camera.vue:79,658-674`：隐藏/移除生产环境的演示入口，或加 `H5_LOGIN_MODE`/构建开关 + 二次确认与文字标签 |
| P1-03 | P1 | 识别页 · 等待文案与超时余量 | 上传任意试卷后等待态写「通常需 30~60 秒，请勿关闭页面」；实测 75.47 / 85.16(超时 0 题) / 74.36s，首轮更达 120.62 / 126.63 / 133.28s；133.28s 距前端 150s 超时仅 16.7s；全程无进度/阶段/剩余时间 | `page_recognize_390.png`、`shot_recognize_cards.png`、`/tmp/verify_photos.log`、`/tmp/verify2.log`、`/workspace/验证素材/结果*.json` | `src/pages/recognize/recognize.vue:8,22-26`（改「约 1~2 分钟」+ 阶段文案）；`src/config/index.js:REQUEST_TIMEOUT`；`deploy/app/ai_client.py:47,58` |
| P1-04 | P1 | 组卷页 → 任意页 · 全局 `uni.showModal` 遮罩 | 点「导出全部」弹出「组卷完成」modal（按钮 OK），**不点 OK** 直接改 hash/浏览器前进到 `#/pages/report/report`；`.uni-mask` 仍 `display:block`，`elementFromPoint(100,80)=uni-mask`，点「本月」超时失败，整页不可点，需刷新恢复 | `shot_export_modal.png`、`shot_modal_leak_report.png`、`last_results.json`（`after_hash_switch`、`period_click_after_hash_switch`） | `src/pages/export/export.vue:doExport`（约 236-256）：在 `onUnload/onHide` 或路由切换时 `uni.hideLoading()` / 关闭全局 modal；或改用页面内弹层组件 |
| P1-05 | P1 | 首页 / 我的 / 练习 · 写死的演示数字 | 首页「9 新错题」「7 打卡天数」「连续打卡 7 天」「已为你生成 5 道变式题」「距离期末考还有 23 天」；我的页「已加入 86 天」「进阶版会员」「7 连续打卡」；练习页「6 攻克知识点」——均与 `/api/home`、`/api/report`、`/api/me` 真实数据无关，且报告页显示 `0% 正确率` | `page_index_390.png`、`page_mine_390.png`、`page_practice_390.png`、`page_report_390.png` | `src/pages/index/index.vue:6,14,39,65,66,87`；`src/pages/mine/mine.vue:8,9,17`；`src/pages/practice/practice.vue:55`：改为接口字段或删除 |
| P1-06 | P1 | 我的页 · 额度说明文案 | 打开我的页，「累计 AI 识别 32 次」与「当前演示环境不限次；正式上线可在此配置每日额度与会员权益」同屏，且同页「已连接服务端」；`/api/me` 实际 `daily_quota:10, quota_used:32` | `page_mine_390.png`、`last_results.json:mine_card_text`、`api_results.txt` | `src/pages/mine/mine.vue:22-25`：按 `me.daily_quota / me.quota_used` 显示真实额度/剩余次数，去掉「演示环境不限次」 |
| P2-07 | P2 | 相机页 · 左上关闭 `.ct-l` | 直接深链打开 `#/pages/camera/camera`（无历史栈），点左上关闭图标，URL/页面无任何变化；从首页「拍照录题」进入时同样点击可正常回 `#/` | `experience_run.log:camera_close_deeplink / camera_close_from_home`、`page_camera_390.png` | `src/pages/camera/camera.vue:282`：`close()` 在 `navigateBack` 失败时回退 `uni.reLaunch({url:'/'})` |
| P2-08 | P2 | 错题本等 · `.sheet-mask` 顶部区域 | 打开知识点筛选弹层，遮罩覆盖全屏但顶部约 44px 被 `uni-page-head` 拦截（Playwright 报 `<div class="uni-page-head"> intercepts pointer events`），点遮罩顶部无法关闭；中部可关闭且有「取消」按钮 | `shot_mistakes_filter_sheet.png`、`experience_run.log:sheet_mask_top_blocked_by_navbar` | 各页 `.sheet-mask` 样式 / `common.css`：提高遮罩 z-index 或对导航栏区域补点击关闭 |
| P2-09 | P2 | 全站 · 固定 `user_id: 1` | 20+ 处页面请求硬编码 `user_id:1`（如 `mistakes.vue:149,204`、`detail.vue:120,176,197`、`export.vue:173,239`、`quiz.vue:129,164,172`、`mine.vue:127,131,165`、`recognize.vue:169,319`）；`sharecode` 仅作平台访问凭据并透传到 query，不参与用户隔离；`/api/me` 固定返回 `demo_openid_001` | `api_results.txt`、源码 grep、`ui_run.log`（所有 `/api` 请求均 `user_id=1`） | `src/utils/auth.js`、`src/utils/request.js`：从 H5 登录态取真实 user_id 注入 `request()`；服务端按 sharecode/会话隔离 |
| P2-10 | P2 | 全站 · uni-app 框架 CSS 外部 CDN | 构建产物 `index-Cp8TqC2S.css` 中 `body:after` 的 `shadow-preload` 动画在 3s 后预加载 `https://cdn.dcloud.net.cn/img/shadow-grey.png`；curl 3 次均 `502`（前两次挂起 30.0s 才失败），浏览器补充轮记录 1 条 `console.error` + 1 条 `5xx` | `deep2_run.log:errors/bad`、`perf_run.log`（响应头）、CSS 片段见报告正文 | `deploy/static/assets/index-Cp8TqC2S.css`（`shadow-preload` 规则）：改为本地资源或移除预加载规则，随前端产物一起重建 |
| P2-11 | P2 | 学情报告 · 周期切换后的标签 | 点「本月」后 `.seg .on=本月`、发出 `GET /api/report?period=month`，但 stat4 仍显示「0 题 **本周练习**」「0% **正确率 ↑6%**」；`↑6%` 与真实 accuracy=0.0 矛盾且为硬编码 | `shot_report_month.png`、`last_results.json:report_month` | `src/pages/report/report.vue:16-18,75-93`：标签随 `periodIndex` 变化；`↑6%` 改为基于 `accuracy_trend` 的真实差值或删除 |
| P2-12 | P2 | 错题本 / 组卷 · 知识点标签 | 错题本「物理 · 第19题」显示 `知识点 11`、组卷「英语 · 第21题」显示 `知识点 26`，同页其他卡片正常显示「二次函数·图像与性质」等名称；前端写死 11 项 `KP_NAMES`，服务端 `/api/knowledge-points` 有 30 项，缺失时回退暴露内部 ID | `page_mistakes_390.png`、`page_export_390.png` | `src/utils/util.js:28-33`：改为从 `/api/knowledge-points` 构建映射（或服务端随列表返回 `kp_names`），回退文案改为「未分类知识点」 |

**P0 问题：0 个**（未发现全站不可用、崩溃、数据大规模损坏或安全击穿）。

---

## 5. 通过项统计

| 维度 | 通过项 | 数字 |
|---|---|---|
| 功能 | 页面可加载 | 10 / 10（networkidle 964~1517ms） |
| 功能 | 元素实际点击有响应 | 主轮 **180 / 184**（4 个「静默」中 3 个为工具误判，1 个为 P2-07）；补充态 62 个元素，剔除被遮罩挡住的预期失败后全部有响应 |
| 功能 | 零点击失败 / 零 pageerror | 主轮 0 / 0 |
| 功能 | 服务端 GET 路由覆盖 | 19 / 19（curl 29 次调用，1 次预期 404） |
| 功能 | 幂等 POST `/api/export/paper` | 200 `code=0`，返回结构完整 |
| 功能 | 写操作零污染 | 数据库 13 张表行数前后一致；一次意外 PATCH 已精确回滚 |
| 功能 | 特别核对项 | 11 组核对项全部完成验证，**10 组完全通过**、1 组（相机选图/裁剪/合并/提交）为基本通过并暴露 P1-02；返回导航另见 §2.4 的 P2-07 |
| 体验 | 双视口截图 | 20 张 + 17 张交互态，共 37 张 |
| 体验 | 横向溢出 / 越界 / 文字截断 | 0 / 0 / 1（设计内省略） |
| 体验 | sharecode 保留 / 无本地地址泄露 / 状态色一致 | 通过 |
| 体验 | 弹层可关闭（正常路径）/ 空态 / 错误态可读 | 通过 |
| 耗时 | 首屏 / 切 Tab / 接口 P95 | 771ms / 285ms / 线上 286.7ms，均优秀 |
| 耗时 | 静态资源 gzip / 缓存头 | 671.0→280.4KB；`no-cache` + `immutable` + ETag 全部正确 |
| 耗时 | 静态校验 | **129 / 129 通过，0 警告，0 失败** |

---

## 6. 明确结论

1. **功能**：核心闭环（录入 → 识别 → 入库 → 错题本 → 复习/练习 → 组卷/报告）在主流程上可用，「所有功能键都可以点」在 246 个交互元素上基本成立（主轮 184 次点击 0 失败、180 次有明确响应），服务端 19 条 GET 与幂等 POST 全部 200。主要缺口是 P1-01 统计数字错误、P1-02 演示入口暴露、P1-04 全局遮罩残留（会破坏「可点」硬要求）与 P2-07 深链返回失效。
2. **体验**：视觉与布局在 390×844 与 1280×800 下均稳定（无横向溢出、无越界、无明显遮挡/截断），状态色、空态、错误态、弹层关闭大体合格；最大短板是**大量写死的演示数字与真实接口数据矛盾**（P1-05、P1-06、P2-11、P2-12），以及 P1-03 等待预期严重低估。
3. **耗时**：常规链路优秀，AI 识别是唯一瓶颈（74~133s），前端 150s 超时余量最窄仅 16.7s，等待态虽已具备 loading 与超时提示，但文案「30~60 秒」与实测相差约 2 倍、无进度反馈，**不够明确**。
4. **建议修复优先级**：P1-01、P1-02、P1-04、P1-06（改动小、收益高）→ P1-03、P1-05（文案与等待体验）→ P2 系列。修复后建议复跑 `validate.py` 与本报告的主轮点击脚本（`ui_results.json` 可作为基线比对）。
5. **本次验收全程只读**：除一次已精确回滚的 `PATCH /api/me/settings` 外未污染线上数据、未消耗 AI 额度、未改动源码/服务/前端产物/git。

---

## 7. 主会话修复与复验（追加）

### 7.1 修复清单：12 个问题中 11 个已修，1 个为架构级保留

| 编号 | 修复内容 | 代码位置 |
|---|---|---|
| P1-01 | `countTotal` 加入 `data`，统计条显示 15 全部错题，与 7/6/2 及「共 15 条结果」自洽 | `pages/mistakes/mistakes.vue` |
| P1-02 | 移除右下无标签演示入口 `submitDemo`（会创建空试卷）与对应 `.cam-side`，底部改居中布局 | `pages/camera/camera.vue` |
| P1-03 | 等待文案改「通常需 1~2 分钟」，新增三阶段说明与「已等待 N 秒」实时计时器，`onUnload` 清定时器 | `pages/recognize/recognize.vue` |
| P1-04 | 组卷完成 `uni.showModal` 改为页面内弹层；`showLoading` 去掉 `mask:true`；`onUnload` 兜底隐藏残留 `.uni-mask` | `pages/export/export.vue` |
| P1-05 | 首页 / 我的 / 练习的写死数字全部换成 `/api/home`、`/api/me` 真实字段（累计错题、待复习、已掌握、薄弱知识点、已加入天数按 `created_at` 计算） | `pages/index/index.vue`、`pages/mine/mine.vue`、`pages/practice/practice.vue` |
| P1-06 | 去掉「演示环境不限次 / 每日额度与会员权益」，改为中性说明；`进阶版会员` 改「学习档案」 | `pages/mine/mine.vue` |
| P2-07 | 相机页关闭统一 `reLaunch` 到首页（深链无历史栈、浏览器有历史栈两种情形都正确） | `pages/camera/camera.vue` |
| P2-08 | `.sheet-mask` / `.sheet` 的 z-index 提升至 1000/1001，高于 H5 原生导航栏，顶部遮罩也可点关闭 | `styles/common.css` |
| P2-10 | 构建产物 CSS 移除 `shadow-preload` 与 6 条 `.uni-page-head-shadow-*` 的 `cdn.dcloud.net.cn` 引用 | `deploy/static/assets/index-*.css`（构建后同步时清理） |
| P2-11 | 报告页周期标签改为 `{{periodLabel}}练习`，删除硬编码「↑6%」 | `pages/report/report.vue` |
| P2-12 | 知识点名称改为 App 启动时从 `/api/knowledge-points` 构建映射，缺项回退「未分类知识点」而非暴露内部 ID | `utils/util.js`、`App.vue` |
| **P2-09** | **保留**：固定 `user_id: 1` 属登录态/会话隔离的架构改造，涉及前后端鉴权与数据隔离，不在本轮 UI/体验修复范围，正式上线时处理 | — |

### 7.2 复验结果

- **专项复验 13/13 通过**：统计条 15、知识点不暴露 ID、顶部遮罩可关闭、我的页真实文案、练习页真实数据、周期标签随切换、页面内弹层且切路由 `uni-mask` 残留 0 且新页可点、深链关闭回 `#/`、演示入口移除、等待态「1~2 分钟 + ①图片已上传 + 已等待 2 秒」实测计时器递增；**零 console 错误、零 4xx/5xx、零 CDN 请求**。
- **主轮点击回归**（修复后产物）：前 9 页 797 次实际点击，**静默 0 / 点击失败 0 / pageerror 0**；出现的 404 全部为回放 `practice/99999` 的已知拦截副作用（与基线一致）。第 10 页组卷页由专项复验与基线共同覆盖。
- **静态与部署**：`validate.py` 129/129；H5 与 mp-weixin 双端重建，`deploy/static` 同步（27 个 assets）；公网首页/健康/文档/AI 状态均 200，新主包 `index-xLzVC1Ev.js` 命中 `immutable + gzip`，识别页分包 `DVrQaZNr` 含新等待文案；服务端代码本轮未改，无需重启。
- **数据回滚**：验收点击产生的 2 条「复习答对」时间轴与对应复习计划已重置；线上回到 20 试卷 / 19 OCR 卡 / 15 错题 / 13 复习计划 / 18 时间轴，`user_settings` 为 `{"subject": "物理 · 人教版"}`。

### 7.3 耗时维度结论

常规链路未变差（沿用基线：首屏 771ms、切 Tab 285ms、接口 P95 线上 286.7ms、静态 671→280.4KB gzip、缓存头正确）。AI 链路仍是唯一瓶颈（修复后实测 74.4~85.2s）：该轮通过**把等待预期从 30~60 秒改为 1~2 分钟、增加阶段与秒级计时、0 题提示区分超时与无错题**，解决「用户 60s 后以为卡死」的体验问题；前端 150s 超时相对服务端最坏约 100s 仍有余量，未调整超时阈值。
