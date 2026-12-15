const api = require('../../utils/request');
const util = require('../../utils/util');
const CAUSES = ['概念不清', '计算失误', '审题偏差', '思路卡壳',
                '知识遗忘', '表达不规范', '时间不够', '完全不会'];

Page({
  data: {
    id: 0, loading: true, d: {},
    sheetShow: false, sheetType: '', sheetTitle: '', sheetOptions: [], editText: '',
  },

  onLoad: function (options) {
    this.setData({ id: Number(options.id || 1) });
    this.load();
  },

  load: function () {
    const that = this;
    api.get('/mistakes/' + this.data.id, { user_id: 1 }).then(function (d) {
      const kpText = (d.kp_paths || []).map(function (k) { return k.name; }).join(' › ');
      const timeline = (d.timeline || []).map(function (t) {
        return Object.assign({}, t, { date: util.formatDate(t.created_at) });
      });
      that.setData({
        loading: false,
        d: Object.assign({}, d, {
          kpText: kpText || '未标注知识点',
          stars: util.stars(d.difficulty),
          masteryTag: util.masteryTag(d.mastery),
          subject: util.subjectName(d.subject_id),
          timeline: timeline,
          steps: (d.analysis && d.analysis.steps) || [],
          noteText: d.note || '',
          nextText: (d.review_plan && d.review_plan.length) ?
            util.formatDate(d.review_plan[d.review_plan.length - 1].due_date) : '已归档',
        }),
      });
    }).catch(function () {
      that.setData({ loading: false });
      util.toast('加载失败');
    });
  },

  openSheet: function (e) {
    const type = e.currentTarget.dataset.type;
    if (type === 'tag') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '修改错因', sheetOptions: CAUSES,
                     editText: this.data.d.cause || '' });
    } else if (type === 'note') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '我的笔记', sheetOptions: [],
                     editText: this.data.d.noteText || '' });
    } else {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '调整复习计划',
                     sheetOptions: ['这次复习答对了', '又做错了，重新安排'], editText: '' });
    }
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  onEditInput: function (e) { this.setData({ editText: e.detail.value }); },

  onOptionTap: function (e) {
    const v = e.currentTarget.dataset.value;
    const that = this;
    if (this.data.sheetType === 'tag') {
      api.patch('/mistakes/' + this.data.id + '/tags', { cause: v }).then(function () {
        that.setData({ sheetShow: false });
        that.load();
        util.toast('错因已更新，后续推题将采用新标签');
      }).catch(function () { util.toast('修改失败'); });
    } else {
      const correct = v.indexOf('答对') >= 0;
      api.post('/review/submit', { user_id: 1, mistake_id: this.data.id, correct: correct, duration: 90 })
        .then(function (r) {
          that.setData({ sheetShow: false });
          that.load();
          wx.showModal({ title: '复习已记录', content: r.detail || '掌握度已更新', showCancel: false });
        }).catch(function () { util.toast('提交失败'); });
    }
  },

  saveNote: function () {
    const that = this;
    api.patch('/mistakes/' + this.data.id + '/tags', { note: this.data.editText }).then(function () {
      that.setData({ sheetShow: false });
      that.load();
      util.toast('笔记已保存');
    }).catch(function () { util.toast('保存失败'); });
  },

  goPractice: function () {
    const that = this;
    wx.showLoading({ title: '正在匹配同类题…', mask: true });
    api.post('/practice/generate', { user_id: 1, mistake_ids: [this.data.id], size: 5 })
      .then(function (p) {
        wx.hideLoading();
        wx.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id + '&mistakeId=' + that.data.id });
      }).catch(function () {
        wx.hideLoading();
        util.toast('暂无匹配的同类题');
      });
  },
});
