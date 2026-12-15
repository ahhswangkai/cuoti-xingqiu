const req = require('./request');
const config = require('../config/index');

/** wx.login -> 服务端 code2session -> 保存会话 token */
function login() {
  return new Promise(function (resolve, reject) {
    wx.login({
      success: function (r) {
        if (!r.code) { reject(new Error('wx.login 未返回 code')); return; }
        req.post('/wx/login', { code: r.code }, { silent: true }).then(function (d) {
          req.setToken(d.token || '');
          try {
            wx.setStorageSync('openid', d.openid || '');
            const app = getApp();
            if (app) { app.globalData.openid = d.openid; app.globalData.token = d.token; }
          } catch (e) {}
          resolve(d);
        }).catch(reject);
      },
      fail: reject,
    });
  });
}

/** 申请复习提醒订阅消息（需先在公众平台申请模板） */
function subscribe(callback) {
  const id = config.SUBSCRIBE_TEMPLATE_ID;
  if (!id || !wx.requestSubscribeMessage) {
    if (callback) callback(null);
    return;
  }
  wx.requestSubscribeMessage({
    tmplIds: [id],
    success: function (r) { if (callback) callback(r); },
    fail: function () { if (callback) callback(null); },
  });
}

module.exports = { login: login, subscribe: subscribe };
