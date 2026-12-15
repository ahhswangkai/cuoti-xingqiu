const api = require('../../utils/request');
const util = require('../../utils/util');

Page({
  data: {
    cameraReady: true,
    flash: 'off',
    modes: ['整卷扫描', '单题拍摄', '相册导入'],
    modeIndex: 0,
    uploading: false,
  },

  onLoad: function () {
    const that = this;
    wx.getSetting({
      success: function (r) {
        if (r.authSetting['scope.camera'] === false) {
          wx.showModal({
            title: '需要相机权限',
            content: '拍摄试卷录入错题需要相机权限，请在设置中开启',
            confirmText: '去设置',
            success: function (m) { if (m.confirm) wx.openSetting(); },
          });
        }
      },
      fail: function () {},
    });
    // 开发者工具无相机时降级为占位背景
    if (wx.getSystemInfoSync().platform === 'devtools') {
      that.setData({ cameraReady: false });
    }
  },

  onCameraError: function () { this.setData({ cameraReady: false }); },
  toggleFlash: function () {
    this.setData({ flash: this.data.flash === 'off' ? 'on' : 'off' });
  },
  switchMode: function (e) {
    this.setData({ modeIndex: Number(e.currentTarget.dataset.idx) });
  },
  close: function () { wx.navigateBack(); },

  takePhoto: function () {
    if (!this.data.cameraReady) { this.chooseFromAlbum(); return; }
    const that = this;
    const ctx = wx.createCameraContext();
    ctx.takePhoto({
      quality: 'high',
      success: function (r) { that.submit(r.tempImagePath); },
      fail: function () { util.toast('拍摄失败，请重试或改用相册导入'); },
    });
  },

  chooseFromAlbum: function () {
    const that = this;
    wx.chooseMedia({
      count: 9, mediaType: ['image'], sourceType: ['album'], sizeType: ['compressed'],
      success: function (r) {
        const paths = (r.tempFiles || []).map(function (f) { return f.tempFilePath; });
        if (!paths.length) { util.toast('未选择图片'); return; }
        that.setData({ modeIndex: 2 });
        that.submit(paths[0], paths);
      },
      fail: function () {},
    });
  },

  /** 开发者工具 / 无相机环境下的演示入口：跳过拍照，直接进入识别流程 */
  submitDemo: function () {
    if (this.data.uploading) return;
    const that = this;
    this.setData({ uploading: true });
    wx.showLoading({ title: '正在识别…', mask: true });
    api.post('/papers/upload', {
      user_id: 1, name: '12月月考_数学_第2页', exam_type: '月考', image_urls: [],
    }).then(function (p) {
      wx.hideLoading();
      that.setData({ uploading: false });
      wx.navigateTo({ url: '/pages/recognize/recognize?paperId=' + p.paper_id });
    }).catch(function (e) {
      wx.hideLoading();
      that.setData({ uploading: false });
      util.toast((e && e.message) || '识别失败');
    });
  },

  submit: function (firstPath, allPaths) {
    if (this.data.uploading) return;
    this.setData({ uploading: true });
    const that = this;
    wx.showLoading({ title: '正在上传并识别…', mask: true });

    api.uploadImage(firstPath).then(function (up) {
      return api.post('/papers/upload', {
        user_id: 1,
        name: '试卷_' + Date.now() + '_' + that.data.modes[that.data.modeIndex],
        exam_type: '月考',
        image_urls: [up.url],
      });
    }).then(function (p) {
      wx.hideLoading();
      that.setData({ uploading: false });
      wx.navigateTo({ url: '/pages/recognize/recognize?paperId=' + p.paper_id });
    }).catch(function (e) {
      wx.hideLoading();
      that.setData({ uploading: false });
      util.toast((e && e.message) || '上传失败，请检查网络');
    });
  },
});
