/**
 * 网络层：USE_MOCK=true 时走本地演示数据；否则请求真实服务端。
 * 服务端统一响应 { code: 0, msg: 'ok', data: {...} }
 */
const config = require('../config/index');
const mock = require('./mock');

function getToken() {
  try { return wx.getStorageSync('token') || ''; } catch (e) { return ''; }
}
function setToken(t) {
  try { wx.setStorageSync('token', t); } catch (e) {}
}

function request(path, method, data, opts) {
  method = method || 'GET';
  data = data || {};
  opts = opts || {};
  if (config.USE_MOCK) return mock.handle(path, method, data);

  const app = getApp();
  const base = (app && app.globalData && app.globalData.apiBase) || config.API_BASE_URL;
  return new Promise(function (resolve, reject) {
    wx.request({
      url: base + '/api' + path,
      method: method,
      data: data,
      timeout: config.REQUEST_TIMEOUT,
      header: {
        'Content-Type': 'application/json',
        'Authorization': getToken() ? 'Bearer ' + getToken() : '',
      },
      success: function (res) {
        const body = res.data || {};
        if (res.statusCode >= 200 && res.statusCode < 300 && body.code === 0) {
          resolve(body.data);
        } else {
          const msg = (body.detail && body.detail.msg) || body.msg || ('请求失败 ' + res.statusCode);
          if (!opts.silent) wx.showToast({ title: msg, icon: 'none', duration: 2000 });
          reject(new Error(msg));
        }
      },
      fail: function (err) {
        if (!opts.silent) {
          wx.showToast({ title: '网络异常，请检查域名配置', icon: 'none', duration: 2200 });
        }
        reject(err);
      },
    });
  });
}

/** 拍照/相册图片 -> base64 -> 服务端保存（生产环境应改为 COS 直传） */
function uploadImage(filePath) {
  if (config.USE_MOCK) {
    return Promise.resolve({ url: 'local://' + filePath, name: 'demo.jpg' });
  }
  return new Promise(function (resolve, reject) {
    wx.getFileSystemManager().readFile({
      filePath: filePath,
      encoding: 'base64',
      success: function (r) {
        request('/upload/image', 'POST', {
          data: r.data,
          name: 'paper_' + Date.now() + '.jpg',
        }).then(resolve).catch(reject);
      },
      fail: reject,
    });
  });
}

module.exports = {
  get: function (p, d, o) { return request(p, 'GET', d, o); },
  post: function (p, d, o) { return request(p, 'POST', d, o); },
  patch: function (p, d, o) { return request(p, 'PATCH', d, o); },
  put: function (p, d, o) { return request(p, 'PUT', d, o); },
  request: request,
  uploadImage: uploadImage,
  getToken: getToken,
  setToken: setToken,
};
