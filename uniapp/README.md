# 错题星球 · uni-app 一码双端工程

**C 方案落地**：一套 Vue 3 代码，同时编译出**微信小程序**和 **H5**，共用同一个服务端、同一套设计、同一套业务逻辑。9 个页面全部迁移完毕，双端均已真实构建通过并在浏览器里跑通。

## 工程关系（别搞混）

| 目录 | 角色 | 说明 |
|---|---|---|
| `/workspace/uniapp` | **新主工程（本次交付）** | 双端唯一代码源，后续功能只改这里 |
| `/workspace/miniprogram` | 原生小程序工程 | 上一轮产物，**保留作参考/回退**，已被本工程取代 |
| `/workspace/server` | FastAPI 服务端 | 双端共用，本次新增 `/api/wx/h5-login` |
| `/workspace/mistake-notebook-prototype.html` | 高保真设计原型 | 视觉与交互基准，也是服务端托管的静态页 |

> 如果继续维护两套代码，以后每加一个功能都要做两遍 —— 这正是选 C 方案要消除的成本。

## 快速开始

```bash
cd /workspace/uniapp
npm install --registry=https://registry.npmmirror.com

npm run dev:h5           # H5 开发  http://localhost:5173
npm run dev:mp-weixin    # 小程序开发（用开发者工具导入 dist/dev/mp-weixin）
npm run build:h5         # -> dist/build/h5          （可直接静态部署）
npm run build:mp-weixin  # -> dist/build/mp-weixin   （可直接导入开发者工具）
npm run build:all        # 双端一起构建
python3 scripts/validate.py   # 静态校验，不依赖 node_modules
```

**默认 `USE_MOCK: true`** —— 免服务器、免域名、免备案，两端导入即可点完 9 个页面。这也是录审核素材最快的方式。

## 目录结构

```
src/
├── pages.json            # 9 个页面路由（不配原生 tabBar）
├── manifest.json         # 双端配置：mp-weixin appid / h5 路由与代理
├── App.vue               # 应用生命周期 + H5 网页授权回调
├── main.js               # 全局样式入口
├── pages/                # 9 个页面（8 个由脚本生成 + camera 手工适配）
├── components/tab-bar/   # easycom 自定义 TabBar（双端一致，中间凸起）
├── config/index.js       # ★ 唯一差异开关：USE_MOCK / API 地址 / H5 登录模式
├── utils/
│   ├── page.js           # ★ createPage() 兼容层：setData / data 对象 / 平级 methods
│   ├── request.js        # 网络层（H5 同源 /api，MP 绝对地址）
│   ├── media.js          # ★ 条件编译：拍照、选图、读 base64
│   ├── auth.js           # ★ 条件编译：登录、订阅消息降级
│   ├── mock.js  util.js  # 离线演示数据与工具函数（由脚本自动转 ESM）
└── styles/               # common.css（rpx 通用）+ icons.css（31 个 base64 图标）
scripts/
├── migrate.py            # 可复现迁移脚本：原生小程序 → Vue SFC
└── validate.py           # 静态校验
```

## 一码双端是怎么做到的

**1. 兼容层让原页面 JS 零改写**
`utils/page.js` 的 `createPage()` 在运行时把小程序 `Page({})` 适配成 Vue Options API：`this.setData()`、`data` 对象、平级 methods 全部保留，`wx.*` 由迁移脚本统一换成 `uni.*`。所以 9 个页面的业务逻辑是从原工程**机器迁移**过来的，不是重写。

**2. 迁移脚本可复现**
`python3 scripts/migrate.py` 把 WXML → Vue template（`wx:for`/`wx:if`/`bindtap`/`data-*`/混合插值 class、style）、WXSS 原样保留（`rpx` 两端通用）、JS → ESM。8 个页面全自动生成；`camera` 因双端 UI 差异最大，手工维护（脚本里已标注，重跑不会覆盖它）。

**3. 平台差异只收敛在 3 个文件**
全工程的 `#ifdef` 只出现在 `utils/media.js`、`utils/auth.js`、`src/pages/camera/camera.vue`（外加 `App.vue` 的平台标记）。页面代码里**没有任何** `uni.createCameraContext` / `uni.chooseMedia` / `wx.login` 之类的平台 API。

**4. 自定义 TabBar 替代原生 tabBar**
原生 tabBar 不支持中间凸起，且 H5 / MP 高度不一致。改用 easycom 组件 `components/tab-bar/tab-bar.vue`，两端渲染同一套 DOM，切换用 `uni.reLaunch`（迁移脚本已把原 `wx.switchTab` 全部替换）。

## 平台差异对照

| 能力 | 微信小程序 | H5 | 处理位置 |
|---|---|---|---|
| 拍照 | `<camera>` 实时取景、连拍、透视矫正预览 | `<input type="file" capture>` 调系统相机，**无实时取景** | `media.js` + `camera.vue` 条件编译 |
| 选图 | `uni.chooseMedia` 最多 9 张 | `<input multiple>`，返回 `File` 对象 | `media.js` |
| 图片上传 | `getFileSystemManager` 读 base64 | `FileReader` 读 base64 | `media.js` → `request.js`（服务端接口不变） |
| 登录 | `uni.login` → `jscode2session` | 默认游客会话；可选微信网页授权 `snsapi_base` | `auth.js` + `/api/wx/h5-login` |
| 复习提醒 | 订阅消息 | **无等价能力**，降级为站内提示（生产建议服务号模板消息或短信） | `auth.js` |
| 页面切换 | `uni.reLaunch` | `uni.reLaunch`（hash 路由） | `tab-bar.vue` |
| 下拉刷新 | `onPullDownRefresh` | 同名钩子，uni-app 已抹平 | 页面内 |
| 样式 | rpx | rpx（uni-app 按 750 设计稿换算） | `common.css` |
| 请求地址 | 配置里的绝对域名 + 合法域名 | 同源 `/api`（dev 由 vite 代理，生产由 nginx 反代） | `request.js` |

## 拍照录入流程（待识别队列）

`pages/camera/camera.vue` 拍完 / 选完**不立即上传**，先进 `pending` 待识别队列：

1. 快门、相册、H5 引导框都只把图片追加到队列（最多 5 页，数组顺序即页序）。
2. 队列显示缩略图 + 页码：点图放大预览、点 `×` 删除拍糊的页、「清空重拍」、「加拍下一页」。H5 的 `path` 是 `File` 对象，用 `URL.createObjectURL` 生成 `blob:` 预览地址，删除 / 提交后 `revokeObjectURL` 释放。
3. 只有点「**开始识别（N 页）**」才调 `submit(pending)`：并发上传全部页 → `/api/papers/upload` 一次性提交 `image_urls` → 跳转识别页。
4. 之所以必须这样：整页拍摄若拍完即上传，用户既没机会重拍，也没法补拍第 2 页，跨页题（题干在第 1 页、图形在第 2 页）会永远缺图。

> 已在 Chromium 无头浏览器实测：选第 1 页后 0 个上传请求，加拍 / 删除 / 重拍全程不上传，点开始识别后才发出 2 次 `/api/upload/image` + 1 次 `/api/papers/upload`，且服务端收到的两页顺序与拍摄顺序一致。

## 服务端对接

`src/config/index.js` 是唯一开关：

| 模式 | 配置 | 说明 |
|---|---|---|
| 离线演示（默认） | `USE_MOCK: true` | 两端独立可跑，无需服务端 |
| 本地联调 | `USE_MOCK: false`, `API_BASE_URL: 'http://127.0.0.1:8000'` | H5 走 vite 代理；小程序开发者工具勾选「不校验合法域名」 |
| 生产 | 改成已备案 HTTPS 域名 | 小程序在公众平台加入 request 合法域名；H5 用 nginx 反代 `/api` |

服务端本次新增 `/api/wx/h5-login`（游客会话 / 微信网页授权两种模式），并把 `/api/wx/login` 增加 `platform` 字段。接口总数 **25 个路径**，`/docs` 可在线调试。

## 上线清单

**H5**：`npm run build:h5` → 把 `dist/build/h5` 丢到任意静态托管（nginx / OSS / CDN）→ 配 nginx 反代 `/api` 到服务端 → 已备案域名 + HTTPS。**不需要** AppID、代码上传密钥、微信审核、request 合法域名。

**微信小程序**：`npm run build:mp-weixin` → 把 `dist/build/mp-weixin` 导入微信开发者工具（填自己的 AppID 到 `manifest.json` 与产物 `project.config.json`）→ 真机预览 → 上传体验版 → 提交审核。详见 `/workspace/miniprogram/DEPLOY.md`（资质、备案、类目、隐私指引那几项仍然适用）。

> 沙箱是 Linux 且无微信开发者工具，**没有做真机编译验证**，只有静态校验 + 双端构建 + H5 浏览器实测。首次真机导入若遇基础库差异，把报错发我即可。

## 已验证

- `build:h5` / `build:mp-weixin` 均 `DONE Build complete`
- 条件编译实测生效：MP 产物含 `<camera>`、无 H5 文案；H5 产物含 H5 引导、无 `<camera>`
- H5 产物在 Chromium 手机视口**真实渲染**：首页、错题本、答题、学情报告、相机页 5 个页面均内容与 TabBar 完整，无应用级报错
- 服务端 13 步全链路回归通过；`/api/wx/h5-login` 与 `/api/wx/login` 均返回正常
- 修复了原工程里就存在的 bug：`gen_icons.py` 生成的 `url("data:...` **缺闭合引号**（63 行），源头已修并同步到两个工程

## 已知限制

- OCR / LLM 打标仍是可插拔 mock，替换入口在 `server/app/ai_adapter.py`
- H5 游客会话是演示级（固定 `h5_guest_001`），生产需换成按设备/手机号生成唯一 ID + JWT
- H5 无订阅消息、无实时取景，属平台能力差异，无法靠代码抹平
- 数据库仍是 SQLite，生产建议 PostgreSQL + pgvector
- 未做多租户、老师/家长角色、PDF 文件生成

## 维护提示

改了原 `/workspace/miniprogram/pages` 下的文件后，执行 `python3 scripts/migrate.py` 可重新生成 8 个页面；`camera` 页是手工维护的，改动请直接编辑 `src/pages/camera/camera.vue`。**日常开发请直接改 `uniapp/src`，不要再改原生小程序工程。**
