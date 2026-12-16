<template>
<view class="uni-root">
  <view class="page-wrap">
    <view class="seg">
      <template v-for="(item, index) in periods" :key="item.key">
        <view :class="periodIndex === index ? 'on' : ''" @click="onPeriod" :data-idx="index">{{item.name}}</view>
      </template>
    </view>
  
    <view v-if="loading" class="loading">统计中…</view>
  
    <template v-if="!loading">
      <view class="stat4">
        <view class="s"><view class="v">{{r.summary.total_mistakes}}</view><view class="l">{{periodLabel}}新增</view></view>
        <view class="s"><view class="v" style="color:#FFC861">{{r.summary.accuracyText}}</view><view class="l">正确率</view></view>
      </view>
      <view class="tiny muted range-line">统计范围 {{r.since}} 起 · {{periodLabel}}</view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>各科学得怎么样</view></view>
        <view v-for="(item, index) in radar" :key="item.subject_id" class="bar-row">
          <text class="bn">{{item.subject}}</text>
          <view class="pbar"><view class="fill" :style="'width:' + (item.score) + '%;background:' + (item.color)"></view></view>
          <text class="bv" :style="'color:' + (item.color)">{{item.score}}</text>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>错因分布</view></view>
        <view v-for="(item, index) in causesTop" :key="item.cause" class="bar-row">
          <text class="bn">{{item.cause}}</text>
          <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
          <text class="bv">{{item.count}}</text>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>薄弱学科排行</view></view>
        <view v-for="(item, index) in r.weak_ranking" :key="item.subject" class="rank">
          <view :class="['rk', (item.rank <= 2 ? 'top' : '')]">{{item.rank}}</view>
          <view class="grow">
            <view class="small bold">{{item.subject}}</view>
          </view>
          <text :class="['tag', (item.score < 65 ? 'red' : 'amber')]">{{item.score}} 分</text>
        </view>
      </view>
  
      <view class="trend-tip">{{trendSummary}}</view>
      <view class="advice">{{adviceShort}}</view>
    </template>
    
  </view>
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';

const PERIODS = [
  { key: 'week', name: '本周' }, { key: 'month', name: '本月' }, { key: 'term', name: '本学期' },
];

export default createPage({
  computed: {
    causesTop() { return (this.causes || []).slice(0, 4); },
    adviceShort() { const a = String(this.r && this.r.advice || ''); return a.length > 42 ? a.slice(0, 42) + '…' : a; },
  },

  data: {
    periods: PERIODS, periodIndex: 0, periodLabel: '本周', trendSummary: '',
    loading: true, r: {}, trend: [],
  },
  onLoad: function () { this.load(); },
  onPeriod: function (e) {
    const idx = Number(ds(e, 'idx'));
    this.setData({ periodIndex: idx, periodLabel: PERIODS[idx] ? PERIODS[idx].name : '本周' });
    this.load();
  },

  load: function () {
    const that = this;
    const period = PERIODS[this.periodIndex].key;
    api.get('/report', { user_id: 1, period: period }).then(function (d) {
      const maxCause = Math.max.apply(null, (d.cause_distribution || []).map(function (c) { return c.count; }).concat([1]));
      const causes = (d.cause_distribution || []).map(function (c, i) {
        return Object.assign({}, c, {
          pct: Math.round(c.count / maxCause * 100),
          color: ['#5BF0FF', '#B6A2FF', '#FFC861', '#00E5FF', '#FFC861'][i % 5],
        });
      });
      const radar = (d.radar || []).map(function (s) {
        return Object.assign({}, s, {
          color: s.score < 65 ? '#FF5C7A' : s.score < 80 ? '#FFC861' : '#3DFFB0',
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
      // 趋势摘要由服务端按周期分桶的真实流水算出，切周期一定会变
      const active = (d.accuracy_trend || []).filter(function (t) { return t.count > 0; });
      const avg = active.length ? Math.round(active.reduce(function (s, t) {
        return s + (t.accuracy || 0); }, 0) / active.length * 100) : 0;
      const label = d.period_label || '本周';
      that.setData({ loading: false, r: Object.assign({}, d, { summary: s }),
                     periodLabel: label,
                     trendSummary: active.length
                       ? label + '有 ' + active.length + ' ' + (d.bucket_unit || '天') + '记录练习，平均正确率 ' + avg + '%'
                       : label + '还没有练习记录',
                     causes: causes, radar: radar, trend: trend });
    }).catch(function () {
      that.setData({ loading: false });
    });
  },
});
</script>

<style>
.seg { display: flex; background: #101A33; border-radius: 18rpx; padding: 6rpx; margin-bottom: 24rpx; }
.seg view { flex: 1; text-align: center; font-size: 24rpx; padding: 12rpx;
            border-radius: 14rpx; color: #00E5FF; }
.seg view.on { background: rgba(0,229,255,.18); color: #5BF0FF; font-weight: 700;
               box-shadow: 0 4rpx 12rpx rgba(0,150,255,.08); }
.stat4 { display: flex; flex-wrap: wrap; gap: 18rpx; margin-bottom: 24rpx; }
.stat4 .s { width: calc(50% - 9rpx); background: #101A33; border-radius: 26rpx;
            padding: 24rpx; box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); box-sizing: border-box; }
.stat4 .v { font-size: 42rpx; font-weight: 700; }
.stat4 .unit { font-size: 24rpx; font-weight: 400; color: #93A9D0; }
.stat4 .l { font-size: 24rpx; color: #93A9D0; margin-top: 4rpx; }
.bar-row { display: flex; align-items: center; gap: 16rpx; margin-bottom: 18rpx; }
.bar-row .bn { font-size: 24rpx; width: 132rpx; flex: 0 0 132rpx; color: #00E5FF; }
.bar-row .pbar { flex: 1; height: 16rpx; }
.bar-row .bv { width: 60rpx; text-align: right; font-size: 24rpx; font-weight: 700; }
.chart { display: flex; align-items: flex-end; justify-content: space-around;
         height: 260rpx; padding-top: 20rpx; }
.chart .col { display: flex; flex-direction: column; align-items: center;
              justify-content: flex-end; height: 100%; width: 84rpx; }
.chart .cv { font-size: 18rpx; color: #5BF0FF; margin-bottom: 8rpx; }
.chart .bar { width: 40rpx; border-radius: 10rpx 10rpx 0 0;
              background: linear-gradient(180deg, #00E5FF, #8B6CFF); }
.chart .cl { font-size: 18rpx; color: #00E5FF; margin-top: 10rpx; }
.rank { display: flex; align-items: center; gap: 18rpx; padding: 16rpx 0;
        border-bottom: 2rpx solid #101A33; }
.rank:last-child { border: 0; }
.rank .rk { width: 36rpx; height: 36rpx; border-radius: 10rpx; background: #101A33;
            color: #93A9D0; font-size: 24rpx; font-weight: 700;
            display: flex; align-items: center; justify-content: center; flex: 0 0 36rpx; }
.rank .rk.top { background: #101A33; color: #FF5C7A; }
.range-line { margin: -12rpx 4rpx 20rpx; }
.trend-tip { font-size: 24rpx; color: #93A9D0; padding: 0 4rpx 18rpx; }
.advice { background: linear-gradient(120deg, rgba(0,229,255,.10), rgba(139,108,255,.10));
          border: 2rpx solid #2A1028; border-radius: 22rpx; padding: 24rpx;
          font-size: 24rpx; line-height: 1.75; color: #FF7A45; }
</style>
