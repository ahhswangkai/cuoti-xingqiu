# 错题星球 · 微信小程序工程

原生小程序工程（无构建步骤，导入微信开发者工具即可运行），与 `../server/` 服务端、`../错题本小程序-产品设计方案.md` 一一对应。

## 快速开始（无需服务器）

1. 微信开发者工具（Windows / macOS）→ 导入项目 → 目录选本文件夹
2. AppID 可先用「测试号」
3. 默认 `config/index.js` 中 `USE_MOCK: true`，9 个页面全部可交互，数据来自 `utils/mock.js`
4. 想连真实服务端：见 [DEPLOY.md](DEPLOY.md)

## 目录结构

```
miniprogram/
├── app.js / app.json / app.wxss     全局逻辑、配置、样式
├── project.config.json              开发者工具工程配置（含 appid）
├── sitemap.json
├── config/index.js                  ★ 环境配置（USE_MOCK / API_BASE_URL / AppID）
├── utils/
│   ├── request.js                   ★ 网络层：真实请求 + 离线 mock 双模式
│   ├── mock.js                      20+ 接口的离线演示数据
│   ├── auth.js                      wx.login → code2session、订阅消息
│   └── util.js                      学科色、掌握度色、星级、日期等
├── styles/icons.wxss               31 个 PNG base64 图标（由 scripts/gen_icons.py 生成）
├── custom-tab-bar/                 自定义 TabBar（中间凸起拍照按钮）
├── pages/                          9 个页面，每个含 js/json/wxml/wxss
├── scripts/
│   ├── gen_icons.py                重新生成图标
│   ├── validate.py                 静态校验（JSON/JS/WXML/页面/图标）
│   ├── upload.js                   命令行上传体验版
│   └── preview.js                  生成预览二维码
├── DEPLOY.md                       ★ 发布上线清单（含我已完成 / 需你提供 / 需你操作）
└── package.json                    npm run validate / upload / preview
```

## 页面与接口对照

| 页面 | 路径 | 主要接口 |
|---|---|---|
| 首页 | `pages/index/index` | `GET /home` |
| 拍照录入 | `pages/camera/camera` | `POST /upload/image`、`POST /papers/upload` |
| AI 识别归类 | `pages/recognize/recognize` | `POST /papers/{id}/recognize`、`PATCH /ocr-questions/{id}`、`POST /mistakes/confirm` |
| 错题本 | `pages/mistakes/mistakes` | `GET /mistakes` |
| 错题详情 | `pages/detail/detail` | `GET /mistakes/{id}`、`PATCH /mistakes/{id}/tags`、`POST /review/submit` |
| 练习与题库 | `pages/practice/practice` | `POST /practice/generate`、`GET /questions`、`POST /export/paper` |
| 在线答题 | `pages/quiz/quiz` | `GET /practice/{id}`、`POST /practice/submit` |
| 学情报告 | `pages/report/report` | `GET /report` |
| 我的 | `pages/mine/mine` | `GET /me`、`POST /wx/login` |

TabBar 为自定义组件：`pages/index`、`pages/mistakes`、`pages/practice`、`pages/mine` 是 tab 页；
`camera` 通过 `wx.navigateTo` 进入，作为沉浸式二级页不显示 TabBar（与设计原型一致）。

## 三种运行模式

| 模式 | config 设置 | 用途 |
|---|---|---|
| 离线演示 | `USE_MOCK: true` | 无服务器即可看全部页面（默认） |
| 本地联调 | `USE_MOCK: false`，`API_BASE_URL: 'http://localhost:8000'` | 开发者工具勾选「不校验合法域名」 |
| 生产 | `USE_MOCK: false`，`API_BASE_URL: 'https://已备案域名'` | 配合法域名 + HTTPS |

切换只需改 `config/index.js`，页面代码零改动。

## 常用命令

```bash
python3 scripts/validate.py     # 静态校验：JSON / JS 语法 / WXML 标签 / 页面完整性 / 图标类
python3 scripts/gen_icons.py    # 重新生成 icons.wxss
npm install                     # 安装 miniprogram-ci（仅上传/预览需要）
WX_APPID=wx... npm run upload -- 1.0.0 "首次提审"
WX_APPID=wx... npm run preview
```

当前校验结果：**78 项通过，0 错误，0 警告**。

## 已实现的原生能力

- `camera` 组件 + `wx.createCameraContext().takePhoto()` 拍照
- `wx.chooseMedia` 相册导入（最多 9 张）
- `wx.getFileSystemManager().readFile` 转 base64 上传
- `wx.login` → 服务端 `code2session`
- `wx.requestSubscribeMessage` 复习提醒
- 自定义 TabBar、下拉刷新、安全区适配、版本更新提示
- CSS 变量 + rpx 适配，无外部字体/图片/CDN 依赖

## 说明

- 图标是 base64 PNG 而非 SVG：小程序 WXSS 的 `background-image` 不支持本地路径，SVG data URI 在部分真机不渲染。
- 服务端接口统一返回 `{code:0, msg:'ok', data:{...}}`，`utils/request.js` 已封装错误处理与 token。
- 离线演示数据与服务端真实返回结构一致，切换模式不会白屏。
