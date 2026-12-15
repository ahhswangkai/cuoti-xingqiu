const api = require('../../utils/request');

const PERIODS = [
  { key: 'week', name: '本周' }, { key: 'month', name: '本月' }, { key: 'term', name: '本学期' },
];

Page({
  data: {
    periods: PERIODS, periodIndex: 0,
    loading: true, r: {}, trend: [],
  },
  onLoad: function () { this.load(); },
  onPeriod: function (e) {
    this.setData({ periodIndex: Number(e.currentTarget.dataset.idx) });
    this.load();
  },

  load: function () {
    const that = this;
    const period = PERIODS[this.data.periodIndex].key;
    api.get('/report', { user_id: 1, period: period }).then(function (d) {
      const maxCause = Math.max.apply(null, (d.cause_distribution || []).map(function (c) { return c.count; }).concat([1]));
      const causes = (d.cause_distribution || []).map(function (c, i) {
        return Object.assign({}, c, {
          pct: Math.round(c.count / maxCause * 100),
          color: ['#4B63F0', '#7B5CF0', '#FF8A3D', '#12B3A8', '#F5A623'][i % 5],
        });
      });
      const radar = (d.radar || []).map(function (s) {
        return Object.assign({}, s, {
          color: s.score < 65 ? '#F5524C' : s.score < 80 ? '#F5A623' : '#22B07D',
        });
      });
      const trend = (d.accuracy_trend || []).map(function (t) {
        return Object.assign({}, t, {
          barH: Math.round((t.accuracy || 0) * 180),
          label: Math.round((t.accuracy || 0) * 100) + '%',
        });
      });
      const s = d.summary || {};
      s.masteryText = Math.round((s.mastery_rate || 0) * 100) + '%';
      s.accuracyText = Math.round((s.accuracy || 0) * 100) + '%';
      that.setData({ loading: false, r: Object.assign({}, d, { summary: s }),
                     causes: causes, radar: radar, trend: trend });
    }).catch(function () {
      that.setData({ loading: false });
    });
  },
});
