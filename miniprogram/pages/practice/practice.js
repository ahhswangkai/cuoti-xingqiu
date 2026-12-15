const api = require('../../utils/request');
const util = require('../../utils/util');

const KP_CELLS = [
  { kp_id: 3, name: '二次函数图像与性质', pct: 32, count: 18, color: '#F5524C' },
  { kp_id: 6, name: '一元二次不等式', pct: 48, count: 12, color: '#F5A623' },
  { kp_id: 13, name: '牛顿第二定律', pct: 55, count: 24, color: '#F5A623' },
  { kp_id: 20, name: '氧化还原配平', pct: 38, count: 16, color: '#F5524C' },
  { kp_id: 14, name: '受力分析', pct: 72, count: 20, color: '#22B07D' },
  { kp_id: 25, name: '完形填空逻辑', pct: 86, count: 30, color: '#22B07D' },
];

Page({
  data: {
    kpCells: KP_CELLS,
    week: {},
    sheetShow: false, sheetTitle: '', sheetOptions: [], sheetType: '',
    bankQuestions: [],
  },

  onLoad: function () { this.load(); },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 2 });
    }
  },

  load: function () {
    const that = this;
    api.get('/home', { user_id: 1 }).then(function (d) {
      const w = d.week_summary || {};
      w.accuracyText = Math.round((w.accuracy || 0) * 100) + '%';
      const weak = d.weak_knowledge_points || [];
      const cells = KP_CELLS.map(function (c) {
        const hit = weak.find(function (x) { return x.kp_id === c.kp_id; });
        return hit ? Object.assign({}, c, { pct: Math.round((1 - hit.error_rate) * 100) }) : c;
      });
      that.setData({ week: w, kpCells: cells });
    }).catch(function () {});
  },

  startPractice: function () {
    const that = this;
    wx.showLoading({ title: '正在生成练习…', mask: true });
    api.post('/practice/generate', { user_id: 1, size: 5 }).then(function (p) {
      wx.hideLoading();
      wx.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id });
    }).catch(function () {
      wx.hideLoading();
      util.toast('暂无可练习题目');
    });
  },

  onKpTap: function (e) {
    const kp = Number(e.currentTarget.dataset.id);
    wx.showLoading({ title: '正在组题…', mask: true });
    api.post('/practice/generate', { user_id: 1, kp_ids: [kp], size: 5 }).then(function (p) {
      wx.hideLoading();
      wx.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id });
    }).catch(function () {
      wx.hideLoading();
      util.toast('该知识点暂无题目');
    });
  },

  openSheet: function (e) {
    const type = e.currentTarget.dataset.type;
    if (type === 'export') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '生成打印试卷',
                     sheetOptions: ['隐藏答案版（推荐）', '附带答案与解析'] });
    } else if (type === 'bank') {
      const that = this;
      api.get('/questions', { subject_id: 1 }).then(function (list) {
        that.setData({ sheetShow: true, sheetType: type, sheetTitle: '同步题库 · 数学',
                       sheetOptions: [], bankQuestions: (list || []).slice(0, 6).map(function (q) {
                         return { id: q.id, short: util.cut(q.stem, 34), source: q.source,
                                  difficulty: q.difficulty };
                       }) });
      });
    } else {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '错题再练',
                     sheetOptions: ['按今日复习计划重做', '只练未掌握错题', '按错因专项重做'] });
    }
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },

  onOptionTap: function (e) {
    const v = e.currentTarget.dataset.value;
    const type = this.data.sheetType;
    const that = this;
    if (type === 'export') {
      const include = v.indexOf('附带') >= 0;
      api.post('/export/paper', { user_id: 1, include_answer: include, title: '错题重做卷' })
        .then(function (d) {
          that.setData({ sheetShow: false });
          wx.showModal({ title: '组卷完成',
                         content: '共 ' + d.count + ' 题，' + (include ? '含' : '已隐藏') +
                                  '答案。服务端已返回结构化试卷数据，可渲染为 PDF 后打印。',
                         showCancel: false });
        }).catch(function () { util.toast('组卷失败'); });
    } else {
      that.setData({ sheetShow: false });
      that.startPractice();
    }
  },
});
