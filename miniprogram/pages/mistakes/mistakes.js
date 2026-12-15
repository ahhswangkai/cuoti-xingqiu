const api = require('../../utils/request');
const util = require('../../utils/util');

const SUBJECT_CHIPS = [
  { id: 0, name: '全部学科' }, { id: 1, name: '数学' }, { id: 2, name: '物理' },
  { id: 3, name: '化学' }, { id: 4, name: '语文' }, { id: 5, name: '英语' },
  { id: 6, name: '生物' },
];
const STATUS_CHIPS = ['全部状态', '未掌握', '巩固中', '已掌握', '待复习'];
const FILTERS = {
  kp: { title: '选择知识点', options: ['全部知识点', '二次函数·图像与性质', '一元二次不等式',
                                    '牛顿第二定律应用', '氧化还原·方程式配平', '完形填空·上下文逻辑'] },
  cause: { title: '选择错因', options: ['全部错因', '概念不清', '计算失误', '审题偏差',
                                     '思路卡壳', '知识遗忘', '表达不规范', '时间不够'] },
  source: { title: '选择来源', options: ['全部来源', '12月月考', '周测卷', '单元测', '期末模拟', '高考真题'] },
  sort: { title: '时间范围', options: ['全部时间', '近 7 天', '近 30 天', '本学期'] },
};

Page({
  data: {
    subjectChips: SUBJECT_CHIPS, statusChips: STATUS_CHIPS,
    subjectIndex: 0, statusIndex: 0,
    keyword: '', counts: {}, items: [], total: 0, loading: true,
    filterLabels: { kp: '知识点', cause: '错因', source: '来源', sort: '时间' },
    sheetShow: false, sheetTitle: '', sheetOptions: [], sheetType: '',
    filterState: { kp: '', cause: '', source: '', days: 0 },
  },

  onLoad: function () { this.load(); },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 });
    }
  },
  onPullDownRefresh: function () { this.load(function () { wx.stopPullDownRefresh(); }); },

  load: function (cb) {
    const that = this;
    const s = this.data.filterState;
    const params = { user_id: 1, limit: 50 };
    const sid = SUBJECT_CHIPS[this.data.subjectIndex].id;
    if (sid) params.subject_id = sid;
    const st = STATUS_CHIPS[this.data.statusIndex];
    if (st === '未掌握' || st === '巩固中' || st === '已掌握') params.mastery = st;
    if (s.cause && s.cause !== '全部错因') params.cause = s.cause;
    if (s.source && s.source !== '全部来源') params.source = s.source;
    if (s.days) params.days = s.days;
    if (this.data.keyword) params.keyword = this.data.keyword;

    api.get('/mistakes', params).then(function (d) {
      const items = (d.items || []).map(function (m) {
        return Object.assign({}, m, {
          subject: util.subjectName(m.subject_id),
          strip: util.subjectColor(m.subject_id),
          masteryTag: util.masteryTag(m.mastery),
          stars: util.stars(m.difficulty),
          date: util.formatDate(m.created_at),
          short: util.cut(m.stem, 46),
          kpNames: (m.kp_ids || []).map(util.kpName),
          nextText: m.next_review ? util.formatDate(m.next_review) : '已归档',
        });
      });
      const c = d.counts || {};
      const countTotal = (c['未掌握'] || 0) + (c['巩固中'] || 0) + (c['已掌握'] || 0);
      that.setData({ loading: false, items: items, counts: c, countTotal: countTotal,
                     total: d.total || items.length });
      if (cb) cb();
    }).catch(function () {
      that.setData({ loading: false });
      if (cb) cb();
    });
  },

  onSubject: function (e) { this.setData({ subjectIndex: Number(e.currentTarget.dataset.idx) }); this.load(); },
  onStatus: function (e) { this.setData({ statusIndex: Number(e.currentTarget.dataset.idx) }); this.load(); },
  onSearch: function (e) { this.setData({ keyword: e.detail.value }); },
  doSearch: function () { this.load(); },

  openFilter: function (e) {
    const type = e.currentTarget.dataset.type;
    const f = FILTERS[type];
    this.setData({ sheetShow: true, sheetType: type, sheetTitle: f.title, sheetOptions: f.options });
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },

  onFilterOption: function (e) {
    const v = e.currentTarget.dataset.value;
    const type = this.data.sheetType;
    const state = Object.assign({}, this.data.filterState);
    const labels = Object.assign({}, this.data.filterLabels);
    if (type === 'kp') {
      labels.kp = v === '全部知识点' ? '知识点' : util.cut(v, 6);
      state.kp = v;
    } else if (type === 'cause') {
      labels.cause = v === '全部错因' ? '错因' : v;
      state.cause = v;
    } else if (type === 'source') {
      labels.source = v === '全部来源' ? '来源' : v;
      state.source = v;
    } else {
      labels.sort = v === '全部时间' ? '时间' : v;
      state.days = v === '近 7 天' ? 7 : v === '近 30 天' ? 30 : v === '本学期' ? 120 : 0;
    }
    this.setData({ sheetShow: false, filterState: state, filterLabels: labels });
    this.load();
    util.toast('已应用：' + v);
  },

  goDetail: function (e) {
    wx.navigateTo({ url: '/pages/detail/detail?id=' + e.currentTarget.dataset.id });
  },
  goCamera: function () { wx.navigateTo({ url: '/pages/camera/camera' }); },
});
