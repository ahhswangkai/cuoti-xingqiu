const api = require('../../utils/request');
const util = require('../../utils/util');

Page({
  data: {
    loading: true,
    greeting: '下午好，林同学',
    daysLeft: 23,
    today: {},
    week: {},
    weak: [],
    recent: [],
  },

  onLoad: function () {
    const h = new Date().getHours();
    this.setData({ greeting: (h < 11 ? '早上好' : h < 18 ? '下午好' : '晚上好') + '，林同学' });
    this.load();
  },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 });
    }
  },
  onPullDownRefresh: function () {
    this.load(function () { wx.stopPullDownRefresh(); });
  },

  load: function (cb) {
    const that = this;
    api.get('/home', { user_id: 1 }).then(function (d) {
      const weak = (d.weak_knowledge_points || []).map(function (w) {
        return Object.assign({}, w, {
          pct: Math.round((w.error_rate || 0) * 100),
          color: w.error_rate >= 0.75 ? '#F5524C' : w.error_rate >= 0.6 ? '#F5A623' : '#4B63F0',
        });
      });
      const recent = (d.recent_mistakes || []).map(function (m) {
        return Object.assign({}, m, {
          short: util.cut(m.stem, 38),
          subject: util.subjectName(m.subject_id),
          strip: util.subjectColor(m.subject_id),
          date: util.formatDate(m.created_at),
          cause: m.cause,
        });
      });
      const today = d.today || {};
      today.pct = Math.round((today.completion_rate || 0) * 100);
      const week = d.week_summary || {};
      week.accuracyText = Math.round((week.accuracy || 0) * 100) + '%';
      that.setData({
        loading: false, today: today, week: week,
        weak: weak, recent: recent,
      });
      if (cb) cb();
    }).catch(function () {
      that.setData({ loading: false });
      if (cb) cb();
    });
  },

  goCamera: function () { wx.navigateTo({ url: '/pages/camera/camera' }); },
  goPractice: function () { wx.switchTab({ url: '/pages/practice/practice' }); },
  goMistakes: function () { wx.switchTab({ url: '/pages/mistakes/mistakes' }); },
  goReport: function () { wx.navigateTo({ url: '/pages/report/report' }); },
  goMine: function () { wx.switchTab({ url: '/pages/mine/mine' }); },
  goDetail: function (e) {
    wx.navigateTo({ url: '/pages/detail/detail?id=' + e.currentTarget.dataset.id });
  },
});
