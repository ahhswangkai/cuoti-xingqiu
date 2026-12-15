/**
 * 全局配置 —— 上线前只需改这里
 *
 * 三种模式：
 *  1) 离线演示（默认）：USE_MOCK = true，无需服务器，导入开发者工具即可看全部页面
 *  2) 本地联调：USE_MOCK = false，API_BASE_URL = 'http://localhost:8000'
 *               （开发者工具需勾选「不校验合法域名、web-view、TLS 版本以及 HTTPS 证书」）
 *  3) 生产：USE_MOCK = false，API_BASE_URL = 'https://你的已备案域名/api'
 *           并在微信公众平台把该域名加入 request 合法域名
 */
module.exports = {
  // ===== 上线必改 =====
  USE_MOCK: true,
  API_BASE_URL: 'https://api.example.com',

  // ===== 可选 =====
  DEV_API_BASE_URL: 'http://localhost:8000',
  APPID: 'wxYOUR_APPID_HERE',     // 同时替换 project.config.json 里的 appid
  REQUEST_TIMEOUT: 15000,
  VERSION: '1.0.0',
  // 订阅消息模板 ID（微信公众平台申请后填入）
  SUBSCRIBE_TEMPLATE_ID: '',
  // 复习计划间隔（与服务端 review.py 保持一致）
  REVIEW_INTERVALS: [1, 3, 7, 15, 30],
};
