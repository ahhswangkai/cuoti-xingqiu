/**
 * 登录与消息触达 —— 平台差异的第二个集中点
 *
 *  MP-WEIXIN : uni.login -> code -> /api/wx/login (jscode2session) + 订阅消息
 *  H5 guest  : 游客会话（免资质，默认），调 /api/wx/h5-login
 *  H5 oauth  : 微信网页授权 snsapi_base（需认证服务号/开放平台 + 已备案域名）
 *              设置 config.H5_LOGIN_MODE='wx-oauth' 并填 WX_H5_APPID
 */
import config from '@/config/index';
import api from '@/utils/request.js';

function saveSession(d) {
  api.setToken(d.token || '');
  try { uni.setStorageSync('openid', d.openid || ''); } catch (e) { /* ignore */ }
  const app = typeof getApp === 'function' ? getApp() : null;
  if (app && app.globalData) {
    app.globalData.openid = d.openid;
    app.globalData.token = d.token;
  }
  return d;
}

/** 微信网页授权第一步：跳转授权页（仅 H5 且 mode=wx-oauth 时调用） */
export function redirectToWxOauth() {
  // #ifdef H5
  if (config.H5_LOGIN_MODE !== 'wx-oauth' || !config.WX_H5_APPID) return false;
  const redirect = encodeURIComponent(location.origin + location.pathname);
  const url = 'https://open.weixin.qq.com/connect/oauth2/authorize?appid=' + config.WX_H5_APPID +
    '&redirect_uri=' + redirect + '&response_type=code&scope=snsapi_base' +
    '&state=mistake-planet#wechat_redirect';
  location.href = url;
  return true;
  // #endif
  // #ifdef MP-WEIXIN
  return false;
  // #endif
  return false;
}

/** 授权回调：URL query 上的 code 换会话；无 code 返回 null */
export function handleOauthCallback() {
  // #ifdef H5
  if (config.USE_MOCK) return Promise.resolve(null);
  const m = location.search.match(/[?&]code=([^&]+)/);
  if (!m) return Promise.resolve(null);
  return api.post('/wx/h5-login', { code: m[1], platform: 'h5' }, { silent: true })
    .then((d) => {
      // 清掉 URL 上的 code，避免刷新重复换 session
      try { history.replaceState({}, '', location.pathname + location.hash); } catch (e) { /* ignore */ }
      return saveSession(d);
    });
  // #endif
  // #ifdef MP-WEIXIN
  return Promise.resolve(null);
  // #endif
  return Promise.resolve(null);
}

export function login() {
  // #ifdef MP-WEIXIN
  return new Promise((resolve, reject) => {
    uni.login({
      provider: 'weixin',
      success: (r) => {
        if (!r.code) { reject(new Error('uni.login 未返回 code')); return; }
        api.post('/wx/login', { code: r.code, platform: 'mp-weixin' }, { silent: true })
          .then((d) => resolve(saveSession(d))).catch(reject);
      },
      fail: reject,
    });
  });
  // #endif
  // #ifdef H5
  if (config.H5_LOGIN_MODE === 'wx-oauth') {
    return handleOauthCallback().then((d) => {
      if (d) return d;
      if (redirectToWxOauth()) return new Promise(() => {});  // 正在跳转
      return guestLogin();
    });
  }
  return guestLogin();
  // #endif
  return Promise.resolve({ mode: 'unknown' });
}

/** H5 游客会话：服务端未配资质时返回 demo 身份，配了资质时走 h5-login 的游客分支 */
function guestLogin() {
  if (config.USE_MOCK) return Promise.resolve({ mode: 'mock', openid: 'demo_openid_001', token: '' });
  return api.post('/wx/h5-login', { code: '', platform: 'h5-guest' }, { silent: true })
    .then(saveSession);
}

/** 复习提醒：MP 用订阅消息；H5 无等价能力，降级为站内提示 */
export function subscribe(callback) {
  // #ifdef MP-WEIXIN
  const id = config.SUBSCRIBE_TEMPLATE_ID;
  if (!id || !uni.requestSubscribeMessage) { if (callback) callback(null); return; }
  uni.requestSubscribeMessage({
    tmplIds: [id],
    success: (r) => { if (callback) callback(r); },
    fail: () => { if (callback) callback(null); },
  });
  // #endif
  // #ifdef H5
  if (callback) callback(null);
  // #endif
}

export default { login, subscribe, handleOauthCallback, redirectToWxOauth };
