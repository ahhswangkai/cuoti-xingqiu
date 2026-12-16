/**
 * 全局配置 —— 一码双端的唯一差异开关集中在这里
 *
 *  USE_MOCK = true   离线演示，无需服务端、无需域名，两端导入即可看全部 9 个页面
 *  USE_MOCK = false  调真实服务端（FastAPI，21 个接口）
 *
 *  H5 端开发时走 vite devServer 代理 /api -> 127.0.0.1:8000；
 *  小程序端开发需在开发者工具勾选「不校验合法域名」，或直接用上面的局域网地址。
 */
const DEV_BASE = 'http://127.0.0.1:8000';
const PROD_BASE = 'https://api.example.com';

export default {
  /** 小主人的昵称：首页问候、我的页兜底统一取这里，改一处即可 */
  NICKNAME: '毛豆',
  USE_MOCK: true,
  /** 小程序端：必须用绝对地址，并在公众平台加入 request 合法域名 */
  API_BASE_URL: DEV_BASE,
  PROD_API_BASE_URL: PROD_BASE,
  /**
   * H5 端 API 地址：
   *   ''                        = 同源。dev 由 vite proxy 转发，生产由 nginx 反代 /api（推荐）
   *   'https://api.example.com' = 前后端分离部署，服务端 CORS 已开放
   */
  H5_API_BASE: '',
  REQUEST_TIMEOUT: 150000,
  VERSION: '1.0.0',
  REVIEW_INTERVALS: [1, 3, 7, 15, 30],
  SUBSCRIBE_TEMPLATE_ID: '',

  /** H5 登录模式：'guest'（默认，免资质）| 'wx-oauth'（需认证服务号/开放平台 + 服务端配合） */
  H5_LOGIN_MODE: 'guest',
  WX_H5_APPID: '',
  /** H5 拍照：H5 无实时取景，capture 仅部分安卓/微信生效，iOS 会弹选择框 */
  H5_CAPTURE: 'environment',
};
