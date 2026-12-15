/**
 * 网络层 —— 一码双端
 *
 *  H5       : 默认同源 /api，dev 由 vite devServer 代理到 127.0.0.1:8000；生产由 nginx 反代
 *  微信小程序: 用配置里的绝对地址，并在公众平台加入 request 合法域名
 *
 * 服务端统一响应 { code: 0, msg: 'ok', data: {...} }
 */
import config from '@/config/index';
import mock from '@/utils/mock.js';
import { readAsBase64 } from '@/utils/media.js';

let memoryToken = '';

export function getToken() {
  try { return uni.getStorageSync('token') || memoryToken || ''; } catch (e) { return memoryToken; }
}

export function setToken(t) {
  memoryToken = t || '';
  try { uni.setStorageSync('token', memoryToken); } catch (e) { /* 隐私模式忽略 */ }
}

function apiBase() {
  // #ifdef H5
  // 同源部署留空（vite proxy / nginx 反代）；前后端分离部署时填 config.H5_API_BASE
  return config.H5_API_BASE || '';
  // #endif
  // #ifdef MP-WEIXIN
  return config.API_BASE_URL;
  // #endif
  return config.API_BASE_URL;
}

/**
 * 发布平台的分享链接用 ?sharecode= 作为访问凭据，页面会拿到凭据 cookie，
 * 但 uni.request 在 H5 端发出的 XHR 未必携带它，导致 /api 被 403 拦截。
 * 这里把凭据显式透传到 URL query（GET/POST 都生效）；常规域名无此参数时零副作用。
 */
function attachShareCode(url) {
  // #ifdef H5
  try {
    if (typeof window !== 'undefined' && window.location && window.location.search) {
      const m = window.location.search.match(/[?&]sharecode=([^&]+)/);
      if (m) url += (url.indexOf('?') >= 0 ? '&' : '?') + 'sharecode=' + encodeURIComponent(m[1]);
    }
  } catch (e) { /* 非浏览器环境忽略 */ }
  // #endif
  return url;
}

function request(path, method, data, opts) {
  method = method || 'GET';
  data = data || {};
  opts = opts || {};
  if (config.USE_MOCK) return mock.handle(path, method, data);

  // H5 一律用 apiBase()（同源 / H5_API_BASE）；只有小程序端用 globalData.apiBase 绝对地址。
  // 绝不能让 H5 读 globalData.apiBase —— 那是 127.0.0.1，公网部署会全部请求失败。
  let base = apiBase();
  // #ifdef MP-WEIXIN
  const app = typeof getApp === 'function' ? getApp() : null;
  base = (app && app.globalData && app.globalData.apiBase) || base;
  // #endif

  return new Promise((resolve, reject) => {
    uni.request({
      url: attachShareCode(base + '/api' + path),
      method,
      data,
      timeout: config.REQUEST_TIMEOUT,
      header: {
        'Content-Type': 'application/json',
        'Authorization': getToken() ? 'Bearer ' + getToken() : '',
      },
      success: (res) => {
        const body = res.data || {};
        if (res.statusCode >= 200 && res.statusCode < 300 && body.code === 0) {
          resolve(body.data);
        } else {
          const msg = (body.detail && body.detail.msg) || body.msg || ('请求失败 ' + res.statusCode);
          if (!opts.silent) uni.showToast({ title: msg, icon: 'none', duration: 2000 });
          reject(new Error(msg));
        }
      },
      fail: (err) => {
        if (!opts.silent) uni.showToast({ title: '网络异常，请检查域名配置', icon: 'none', duration: 2200 });
        reject(err);
      },
    });
  });
}

/**
 * 题目原图：服务端返回 /uploads/... 相对路径，转成两端都能加载的 URL。
 *  H5       同源部署直接用相对路径（浏览器自动带 cookie / sharecode 凭据）
 *  小程序    必须绝对域名，与 /api 请求用同一个 base，并在公众平台配置 downloadFile 合法域名
 */
export function fileUrl(path) {
  if (!path) return '';
  if (/^(https?:\/\/|data:|blob:|file:|local:|cos:)/i.test(path)) return path;
  let base = apiBase();
  // #ifdef MP-WEIXIN
  const app = typeof getApp === 'function' ? getApp() : null;
  base = (app && app.globalData && app.globalData.apiBase) || base;
  // #endif
  return attachShareCode(base + (path.charAt(0) === '/' ? path : '/' + path));
}

/** 图片 -> base64 -> 服务端 /api/upload/image（两端统一，服务端无需改动） */
export function uploadImage(path) {
  if (config.USE_MOCK) {
    return Promise.resolve({ url: 'local://demo', name: 'demo.jpg' });
  }
  return readAsBase64(path).then((b64) => request('/upload/image', 'POST', {
    data: b64,
    // 多页并发上传时 Date.now() 会相同，加随机后缀避免同名
    name: 'paper_' + Date.now() + '_' + Math.random().toString(36).slice(2, 7) + '.jpg',
  }));
}

export default {
  get: (p, d, o) => request(p, 'GET', d, o),
  post: (p, d, o) => request(p, 'POST', d, o),
  patch: (p, d, o) => request(p, 'PATCH', d, o),
  put: (p, d, o) => request(p, 'PUT', d, o),
  request,
  uploadImage,
  fileUrl,
  getToken,
  setToken,
};
