const config = require('./config/index');
const auth = require('./utils/auth');

App({
  globalData: {
    userInfo: null,
    openid: '',
    token: '',
    useMock: config.USE_MOCK,
    apiBase: config.API_BASE_URL,
    version: config.VERSION,
  },

  onLaunch() {
    // 微信登录 -> code2session -> 建立本地会话（离线演示模式跳过）
    if (!config.USE_MOCK) {
      auth.login().catch((e) => {
        console.warn('[登录失败，将以游客模式继续]', e);
      });
    }
    // 版本更新提示
    if (wx.canIUse('getUpdateManager')) {
      const um = wx.getUpdateManager();
      um.onUpdateReady(() => {
        wx.showModal({
          title: '更新提示',
          content: '新版本已准备好，是否重启应用？',
          success: (r) => r.confirm && um.applyUpdate(),
        });
      });
    }
  },

  onShow() {},
  onHide() {},
});
