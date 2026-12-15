const api = require('../../utils/request');
const util = require('../../utils/util');
const config = require('../../config/index');
const auth = require('../../utils/auth');

const ITEMS = [
  { key: 'subject', icon: 'ic-layers-on', bg: '#EEF1FF', title: '我的学科与教材', value: '6 学科 · 人教版',
    options: ['数学 · 人教A版', '物理 · 人教版', '化学 · 人教版', '语文 · 统编版', '英语 · 外研版', '生物 · 人教版'] },
  { key: 'remind', icon: 'ic-bell-on', bg: '#FFF0E6', title: '复习提醒', value: '每天 19:30',
    options: ['每天 19:30 提醒', '仅工作日提醒', '考试前 7 天加强提醒', '关闭提醒'] },
  { key: 'export', icon: 'ic-download-on', bg: '#EAF8F2', title: '错题本导出 / 打印', value: 'PDF · 隐藏答案版',
    options: ['全部错题 PDF（含答案）', '未掌握错题 PDF（隐藏答案）', '按知识点分册导出'] },
  { key: 'plan', icon: 'ic-calendar-on', bg: '#F2EEFF', title: '复习计划设置', value: '艾宾浩斯 1/3/7/15/30',
    options: ['标准：1/3/7/15/30 天', '紧凑：1/2/4/7/15 天', '每日最大复习 20 题'] },
  { key: 'privacy', icon: 'ic-shield-on', bg: '#EEF4FF', title: '隐私与数据', value: '原图仅本人可见',
    options: ['试卷原图加密存储', '不对外共享题目数据', '注销并删除全部数据'] },
  { key: 'help', icon: 'ic-bulb-on', bg: '#F2F4F9', title: '帮助与反馈', value: '',
    options: ['拍照识别不准怎么办？', '如何修改知识点标签？', '题库题目来源说明', '提交反馈'] },
];

Page({
  data: {
    me: {}, items: ITEMS,
    modeText: config.USE_MOCK ? '离线演示模式' : '已连接服务端',
    modeDesc: config.USE_MOCK ? '无需服务器，数据来自本地演示数据集' : config.API_BASE_URL,
    apiBase: config.API_BASE_URL,
    sheetShow: false, sheetTitle: '', sheetOptions: [],
  },

  onLoad: function () { this.load(); },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 3 });
    }
  },

  load: function () {
    const that = this;
    api.get('/me', { user_id: 1 }).then(function (d) {
      that.setData({ me: d, quotaPct: Math.round((d.quota_used || 0) / (d.daily_quota || 10) * 100) });
    }).catch(function () {});
  },

  openItem: function (e) {
    const key = e.currentTarget.dataset.key;
    const it = ITEMS.find(function (x) { return x.key === key; });
    if (!it) return;
    this.setData({ sheetShow: true, sheetTitle: it.title, sheetOptions: it.options });
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  onOption: function (e) { util.toast('已选择：' + e.currentTarget.dataset.value); this.setData({ sheetShow: false }); },

  subscribe: function () {
    auth.subscribe(function (r) {
      util.toast(r ? '订阅消息设置已提交' : '请先在公众平台配置模板 ID');
    });
  },
  goReport: function () { wx.navigateTo({ url: '/pages/report/report' }); },
  showDeploy: function () {
    wx.showModal({
      title: '连接真实服务端',
      content: '修改 config/index.js：USE_MOCK 改为 false，API_BASE_URL 填已备案的 HTTPS 域名；并在微信公众平台配置 request 合法域名。详见 DEPLOY.md。',
      showCancel: false,
    });
  },
});
