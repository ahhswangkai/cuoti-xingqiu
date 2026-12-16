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
        <view class="s"><view class="v">{{r.summary.total_mistakes}}</view><view class="l">累计错题</view></view>
        <view class="s"><view class="v" style="color:#22B07D">{{r.summary.mastered}}<text class="unit"> 道</text></view><view class="l">已掌握 · {{r.summary.masteryText}}</view></view>
        <view class="s"><view class="v" style="color:#D6561F">{{r.summary.practiced}}<text class="unit"> 题</text></view><view class="l">{{periodLabel}}练习</view></view>
        <view class="s"><view class="v" style="color:#FF8A3D">{{r.summary.accuracyText}}</view><view class="l">正确率</view></view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>各科学得怎么样</view><text class="tiny muted">按错题情况统计</text></view>
        <view v-for="(item, index) in radar" :key="item.subject_id" class="bar-row">
          <text class="bn">{{item.subject}}</text>
          <view class="pbar"><view class="fill" :style="'width:' + (item.score) + '%;background:' + (item.color)"></view></view>
          <text class="bv" :style="'color:' + (item.color)">{{item.score}}</text>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>错因分布</view><text class="tiny muted">共 {{r.summary.total_mistakes}} 题</text></view>
        <view v-for="(item, index) in causes" :key="item.cause" class="bar-row">
          <text class="bn">{{item.cause}}</text>
          <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
          <text class="bv">{{item.count}}</text>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>正确率趋势</view><text class="tiny muted">近 6 周</text></view>
        <view class="chart">
          <view v-for="(item, index) in trend" :key="item.week" class="col">
            <text class="cv">{{item.label}}</text>
            <view class="bar" :style="'height:' + (item.barH) + 'rpx'"></view>
            <text class="cl">{{item.week}}</text>
          </view>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head"><view class="card-title"><view class="bar"></view>薄弱学科排行</view></view>
        <view v-for="(item, index) in r.weak_ranking" :key="item.subject" class="rank">
          <view :class="['rk', (item.rank <= 2 ? 'top' : '')]">{{item.rank}}</view>
          <view class="grow">
            <view class="small bold">{{item.subject}}</view>
            <view class="tiny muted">{{item.mistakes}} 题未掌握</view>
          </view>
          <text :class="['tag', (item.score < 65 ? 'red' : 'amber')]">{{item.score}} 分</text>
        </view>
      </view>
  
      <view class="advice">{{r.advice}}</view>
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
  data: {
    periods: PERIODS, periodIndex: 0, periodLabel: '本周',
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
          color: ['#D6561F', '#7B5CF0', '#FF8A3D', '#12B3A8', '#F5A623'][i % 5],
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
</script>

<style>
.seg { display: flex; background: #FFF1E6; border-radius: 18rpx; padding: 6rpx; margin-bottom: 24rpx; }
.seg view { flex: 1; text-align: center; font-size: 24rpx; padding: 12rpx;
            border-radius: 14rpx; color: #78839A; }
.seg view.on { background: #fff; color: #D6561F; font-weight: 700;
               box-shadow: 0 4rpx 12rpx rgba(198,126,78,.08); }
.stat4 { display: flex; flex-wrap: wrap; gap: 18rpx; margin-bottom: 24rpx; }
.stat4 .s { width: calc(50% - 9rpx); background: #fff; border-radius: 26rpx;
            padding: 24rpx; box-shadow: 0 6rpx 20rpx rgba(198,126,78,.06); box-sizing: border-box; }
.stat4 .v { font-size: 42rpx; font-weight: 700; }
.stat4 .unit { font-size: 24rpx; font-weight: 400; color: #8C817A; }
.stat4 .l { font-size: 24rpx; color: #8C817A; margin-top: 4rpx; }
.bar-row { display: flex; align-items: center; gap: 16rpx; margin-bottom: 18rpx; }
.bar-row .bn { font-size: 24rpx; width: 132rpx; flex: 0 0 132rpx; color: #5E677D; }
.bar-row .pbar { flex: 1; height: 16rpx; }
.bar-row .bv { width: 60rpx; text-align: right; font-size: 24rpx; font-weight: 700; }
.chart { display: flex; align-items: flex-end; justify-content: space-around;
         height: 260rpx; padding-top: 20rpx; }
.chart .col { display: flex; flex-direction: column; align-items: center;
              justify-content: flex-end; height: 100%; width: 84rpx; }
.chart .cv { font-size: 18rpx; color: #D6561F; margin-bottom: 8rpx; }
.chart .bar { width: 40rpx; border-radius: 10rpx 10rpx 0 0;
              background: linear-gradient(180deg, #FFB96E, #D6561F); }
.chart .cl { font-size: 18rpx; color: #9AA4B8; margin-top: 10rpx; }
.rank { display: flex; align-items: center; gap: 18rpx; padding: 16rpx 0;
        border-bottom: 2rpx solid #F7E9DC; }
.rank:last-child { border: 0; }
.rank .rk { width: 36rpx; height: 36rpx; border-radius: 10rpx; background: #FFF1E6;
            color: #8C817A; font-size: 24rpx; font-weight: 700;
            display: flex; align-items: center; justify-content: center; flex: 0 0 36rpx; }
.rank .rk.top { background: #FFF0EF; color: #F5524C; }
.advice { background: linear-gradient(120deg, #FFF8EE, #FFF3F0);
          border: 2rpx solid #FFE7D2; border-radius: 22rpx; padding: 24rpx;
          font-size: 24rpx; line-height: 1.75; color: #8A6234; }
</style>
