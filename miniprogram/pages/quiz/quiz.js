const api = require('../../utils/request');
const util = require('../../utils/util');

function decorate(q) {
  const opts = (q.options || []).map(function (o, i) {
    const m = String(o).match(/^([A-Da-d])[\.、．]?\s*(.*)$/);
    return { key: m ? m[1].toUpperCase() : String.fromCharCode(65 + i),
             text: m ? m[2] : String(o) };
  });
  return Object.assign({}, q, {
    options: opts,
    isChoice: opts.length > 0,
    stars: util.stars(q.difficulty),
    kpText: (q.kp_ids || []).map(util.kpName).join(' / '),
  });
}

Page({
  data: {
    practiceId: 0, mistakeId: 0,
    loading: true, questions: [], idx: 0, current: {}, total: 0,
    picked: '', textAnswer: '', answered: false, feedback: null,
    progress: 0, correctCount: 0, finished: false,
  },

  onLoad: function (options) {
    this.setData({ practiceId: Number(options.practiceId || 1),
                   mistakeId: Number(options.mistakeId || 0) });
    this.load();
  },

  load: function () {
    const that = this;
    api.get('/practice/' + this.data.practiceId).then(function (d) {
      const qs = (d.questions || []).map(decorate);
      that.setData({
        loading: false, questions: qs, total: qs.length,
        current: qs[0] || {}, progress: qs.length ? Math.round(100 / qs.length) : 0,
      });
    }).catch(function () {
      that.setData({ loading: false });
      util.toast('加载练习失败');
    });
  },

  pick: function (e) {
    if (this.data.answered) return;
    this.setData({ picked: e.currentTarget.dataset.key });
  },
  onTextInput: function (e) { this.setData({ textAnswer: e.detail.value }); },

  submit: function () {
    if (this.data.answered) { this.next(); return; }
    const q = this.data.current;
    const answer = q.isChoice ? this.data.picked : this.data.textAnswer;
    if (!answer) { util.toast(q.isChoice ? '请先选择一个答案' : '请先填写答案'); return; }
    const that = this;
    api.post('/practice/submit', {
      user_id: 1, practice_id: this.data.practiceId, question_id: q.question_id,
      answer: answer, duration: 95,
      mistake_id: this.data.mistakeId || undefined,
    }).then(function (r) {
      that.setData({
        answered: true,
        correctCount: that.data.correctCount + (r.correct ? 1 : 0),
        feedback: Object.assign({}, r, {
          ok: r.correct,
          title: r.correct ? '回答正确' : '答错了，正确答案：' + r.answer,
          cls: r.correct ? 'ok' : 'no',
        }),
      });
      util.toast(r.correct ? '掌握度 +8%' : '已记入错题本');
    }).catch(function () { util.toast('提交失败'); });
  },

  next: function () {
    const idx = this.data.idx + 1;
    if (idx >= this.data.total) {
      this.setData({ finished: true, progress: 100 });
      return;
    }
    this.setData({
      idx: idx, current: this.data.questions[idx], picked: '', textAnswer: '',
      answered: false, feedback: null,
      progress: Math.round((idx + 1) / this.data.total * 100),
    });
  },

  fav: function () { util.toast('已收藏该题'); },
  addMistake: function () { util.toast('已加入错题本并自动归类'); },
  hint: function () { util.toast('提示：先把解析式配方成顶点式再求值'); },
  goReport: function () { wx.navigateTo({ url: '/pages/report/report' }); },
  goBack: function () { wx.navigateBack(); },
});
