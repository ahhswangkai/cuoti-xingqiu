<script>
import config from './config/index';
import api from './utils/request.js';
import util from './utils/util.js';
import { handleOauthCallback } from './utils/auth.js';

export default {
  globalData: {
    apiBase: config.API_BASE_URL,
    token: '',
    openid: '',
    platform: '',
  },
  onLaunch() {
    // #ifdef MP-WEIXIN
    this.globalData.platform = 'mp-weixin';
    const mgr = uni.getUpdateManager && uni.getUpdateManager();
    if (mgr) {
      mgr.onUpdateReady(() => uni.showModal({
        title: '更新提示', content: '新版本已准备好，是否重启应用？',
        success: (r) => { if (r.confirm) mgr.applyUpdate(); },
      }));
    }
    // #endif
    // #ifdef H5
    this.globalData.platform = 'h5';
    handleOauthCallback();
    // #endif
    const t = uni.getStorageSync('token');
    if (t) this.globalData.token = t;
    // 知识点名称走服务端真实字典，避免前端常量漏项时把内部 ID 暴露给用户
    api.get('/knowledge-points').then(function (list) { util.setKPMap(list); }).catch(function () {});
  },
  onShow() {},
  onHide() {},
};
</script>

<style>
/* App.vue 的 style 会合并进两端全局样式；页面级样式写在各页面 <style> 中 */
</style>
