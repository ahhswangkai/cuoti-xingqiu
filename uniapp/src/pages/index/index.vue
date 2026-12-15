<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="greet">
      <view class="h1">{{greeting}}</view>
      <view class="h2">今天也要加油呀，先把待复习的错题搞定</view>
    </view>
  
    <view class="hero">
      <view class="hero-l">
        <view class="t">今日复习任务</view>
        <view class="n">{{today.pending_count || 0}}<text class="unit"> 题待攻克</text></view>
        <view class="pbar hero-bar"><view class="fill" :style="'width:' + (today.pct || 0) + '%;background:#fff'"></view></view>
        <view class="f">已完成 {{today.completed_today || 0}} / {{today.total_planned || 0}} · 待复习 {{today.pending_count || 0}} 题</view>
      </view>
      <view class="ring">
        <view class="ring-num">{{today.pct || 0}}%</view>
        <view class="ring-cap">完成度</view>
      </view>
    </view>
  
    <view class="quick">
      <view class="q" @click="goCamera"><view class="qi" style="background:#FFF0E6"><view class="ic ic-camera-on"></view></view><text>拍照录题</text></view>
      <view class="q" @click="goPractice"><view class="qi" style="background:#EEF1FF"><view class="ic ic-refresh-on"></view></view><text>错题再练</text></view>
      <view class="q" @click="goPractice"><view class="qi" style="background:#F2EEFF"><view class="ic ic-target-on"></view></view><text>专项突破</text></view>
      <view class="q" @click="goExport"><view class="qi" style="background:#EAF8F2"><view class="ic ic-print-on"></view></view><text>导出打印</text></view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>薄弱知识点</view>
        <view class="card-more" @click="goReport">近 30 天 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view v-for="(item, index) in weak" :key="item.kp_id" class="weak-row">
        <text class="wk">{{item.name}}</text>
        <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
        <text class="pct" :style="'color:' + (item.color)">{{item.pct}}%</text>
      </view>
      <view v-if="weak.length" class="tip">建议：优先攻克「{{weak[0].name}}」，可用「错题再练」针对性练习</view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>最近录入</view>
        <view class="card-more" @click="goMistakes">查看全部 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view v-for="(item, index) in recent" :key="item.id" class="mini" @click="goDetail" :data-id="item.id">
        <view class="mm-strip" :style="'background:' + (item.strip)"></view>
        <view class="grow">
          <view class="small ell2">{{item.short}}</view>
          <view class="tiny muted mt4">{{item.subject}} · {{item.cause}} · {{item.date}}<text v-if="item.has_figure" style="color:#7B5CF0;font-weight:600"> · 含图</text></view>
        </view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  
    <view class="card" @click="goReport">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>本周学情</view>
        <view class="card-more">完整报告 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="wk-stat">
        <view><view class="v" style="color:#4B63F0">{{week.practiced || 0}}</view><view class="l">练习题</view></view>
        <view><view class="v" style="color:#22B07D">{{week.accuracyText || '0%'}}</view><view class="l">正确率</view></view>
        <view><view class="v" style="color:#FF8A3D">{{week.total_mistakes || 0}}</view><view class="l">累计错题</view></view>
        <view><view class="v">{{week.pending_review || 0}}</view><view class="l">待复习</view></view>
      </view>
    </view>
  
    <view v-if="loading" class="loading">加载中…</view>
    <view class="safe-tip">错题星球 v1.0 · 数据由服务端 /api/home 提供</view>
  </view>
    <tab-bar :current="0" />
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';

export default createPage({
  data: {
    loading: true,
    greeting: '下午好，林同学',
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
    this.load(function () { uni.stopPullDownRefresh(); });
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

  goCamera: function () { uni.navigateTo({ url: '/pages/camera/camera' }); },
  goPractice: function () { uni.reLaunch({ url: '/pages/practice/practice' }); },
  goMistakes: function () { uni.reLaunch({ url: '/pages/mistakes/mistakes' }); },
  goReport: function () { uni.navigateTo({ url: '/pages/report/report' }); },
  goMine: function () { uni.reLaunch({ url: '/pages/mine/mine' }); },
  goExport: function () { uni.navigateTo({ url: '/pages/export/export' }); },
  goDetail: function (e) {
    uni.navigateTo({ url: '/pages/detail/detail?id=' + ds(e, 'id') });
  },
});
</script>

<style>
.greet { padding: 16rpx 4rpx 24rpx; }
.greet .h1 { font-size: 38rpx; font-weight: 700; }
.greet .h2 { font-size: 23rpx; color: #8A93A6; margin-top: 6rpx; }

.hero { background: linear-gradient(135deg, #546BF5, #7C5BEF); border-radius: 36rpx;
        padding: 32rpx; color: #fff; display: flex; align-items: center;
        justify-content: space-between; box-shadow: 0 16rpx 40rpx rgba(80,98,235,.28); margin-bottom: 28rpx; }
.hero-l { flex: 1; }
.hero .t { font-size: 24rpx; opacity: .88; }
.hero .n { font-size: 58rpx; font-weight: 700; line-height: 1.2; margin: 6rpx 0 16rpx; }
.hero .unit { font-size: 24rpx; font-weight: 400; opacity: .9; margin-left: 8rpx; }
.hero .f { font-size: 21rpx; opacity: .9; margin-top: 16rpx; }
.hero-bar { background: rgba(255,255,255,.25); width: 360rpx; }
.ring { width: 152rpx; height: 152rpx; border-radius: 50%; flex: 0 0 152rpx;
        border: 14rpx solid rgba(255,255,255,.25); border-top-color: #fff;
        border-right-color: #fff; transform: rotate(-45deg);
        display: flex; flex-direction: column; align-items: center; justify-content: center; margin-left: 20rpx; }
.ring-num { font-size: 34rpx; font-weight: 700; transform: rotate(45deg); }
.ring-cap { font-size: 18rpx; opacity: .85; transform: rotate(45deg); }

.quick { display: flex; gap: 12rpx; margin-bottom: 28rpx; }
.quick .q { flex: 1; background: #fff; border-radius: 28rpx; padding: 24rpx 8rpx 20rpx;
            text-align: center; box-shadow: 0 6rpx 20rpx rgba(31,45,92,.06); font-size: 22rpx; color: #4E586D; }
.quick .qi { width: 72rpx; height: 72rpx; border-radius: 22rpx; margin: 0 auto 12rpx;
             display: flex; align-items: center; justify-content: center; }
.quick .ic { width: 38rpx; height: 38rpx; flex-basis: 38rpx; }

.weak-row { display: flex; align-items: center; gap: 18rpx; margin-bottom: 22rpx; }
.weak-row .wk { font-size: 23rpx; width: 236rpx; flex: 0 0 236rpx; }
.weak-row .pbar { flex: 1; }
.weak-row .pct { font-size: 23rpx; font-weight: 700; width: 64rpx; text-align: right; }
.tip { margin-top: 20rpx; background: #F7F9FE; padding: 16rpx; border-radius: 16rpx;
       font-size: 22rpx; color: #6C768C; }

.mini { display: flex; gap: 18rpx; padding: 18rpx 0; border-bottom: 2rpx solid #EDF0F6; }
.mini:first-of-type { padding-top: 0; }
.mini:last-of-type { border: 0; padding-bottom: 0; }
.mm-strip { width: 6rpx; border-radius: 6rpx; flex: 0 0 6rpx; }
.mt4 { margin-top: 8rpx; }

.wk-stat { display: flex; justify-content: space-around; text-align: center; }
.wk-stat .v { font-size: 34rpx; font-weight: 700; }
.wk-stat .l { font-size: 20rpx; color: #8A93A6; }
</style>
