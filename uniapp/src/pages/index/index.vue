<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="greet">
      <view class="grow">
        <view class="h1">{{greeting}}</view>
        <view class="h2">今天先打败几道错题吧</view>
      </view>
      <view class="mascot sm orbit">
        <view class="sprout"></view><view class="bean"></view>
        <view class="eye l"></view><view class="eye r"></view>
        <view class="blush l"></view><view class="blush r"></view><view class="mouth"></view>
      </view>
    </view>
  
    <view class="hero">
      <view class="hero-l">
        <view class="t">今日复习任务</view>
        <view class="n">{{today.pending_count || 0}}<text class="unit"> 题待攻克</text></view>
        <view class="pbar hero-bar"><view class="fill" :style="'width:' + (today.pct || 0) + '%;background:#00E5FF'"></view></view>
        <view class="f">已完成 {{today.completed_today || 0}} / {{today.total_planned || 0}} · 待复习 {{today.pending_count || 0}} 题</view>
      </view>
      <view class="planet"><view class="p-body"></view><view class="p-ring"></view></view>
      <view class="ring">
        <view class="ring-num">{{today.pct || 0}}%</view>
        <view class="ring-cap">完成度</view>
      </view>
    </view>
  
    <view class="quick">
      <view class="q" @click="goCamera"><view class="qi" style="background:rgba(0,229,255,.16)"><view class="ic ic-camera-on"></view></view><text>拍照录题</text></view>
      <view class="q" @click="goPractice"><view class="qi" style="background:rgba(139,108,255,.20)"><view class="ic ic-refresh-on"></view></view><text>错题再练</text></view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>要多练的</view>
      </view>
      <view v-for="(item, index) in weak" :key="item.kp_id" class="weak-row">
        <text class="wk">{{item.name}}</text>
        <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
        <text class="pct" :style="'color:' + (item.color)">{{item.pct}}%</text>
      </view>
      <view v-if="weak.length" class="tip">先练「{{weak[0].name}}」，点「错题再练」就行</view>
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
          <view class="tiny muted mt4">{{item.subject}} · {{item.cause}} · {{item.date}}<text v-if="item.has_figure" style="color:#B6A2FF;font-weight:600"> · 含图</text></view>
        </view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  
    <view class="card" @click="goReport">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>这周的表现</view>
        <view class="card-more">完整报告 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="wk-stat">
        <view><view class="v" style="color:#5BF0FF">{{week.practiced || 0}}</view><view class="l">练习题</view></view>
        <view><view class="v" style="color:#3DFFB0">{{week.accuracyText || '0%'}}</view><view class="l">正确率</view></view>
        <view><view class="v" style="color:#FFC861">{{week.total_mistakes || 0}}</view><view class="l">累计错题</view></view>
        <view><view class="v">{{week.pending_review || 0}}</view><view class="l">待复习</view></view>
      </view>
    </view>
  
    <view v-if="loading" class="loading">加载中…</view>
  </view>
    <tab-bar :current="0" />
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';
import config from '@/config/index.js';

export default createPage({
  data: {
    loading: true,
    greeting: '下午好，' + config.NICKNAME,
    today: {},
    week: {},
    weak: [],
    recent: [],
  },

  onLoad: function () {
    const h = new Date().getHours();
    this.setData({ greeting: (h < 11 ? '早上好' : h < 18 ? '下午好' : '晚上好') + '，' + config.NICKNAME });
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
          color: w.error_rate >= 0.75 ? '#FF5C7A' : w.error_rate >= 0.6 ? '#FFC861' : '#5BF0FF',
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
.greet { padding: 16rpx 4rpx 26rpx; display: flex; align-items: center; gap: 12rpx; }
.greet .h1 { font-size: 42rpx; font-weight: 800; letter-spacing: 1rpx; }
.greet .h2 { font-size: 24rpx; color: #93A9D0; margin-top: 8rpx; }

.hero { background: linear-gradient(125deg, #0D2452, #25105A 70%, #3A1252);
        border: 2rpx solid rgba(0,229,255,.34); border-radius: 28rpx 28rpx 28rpx 8rpx;
        padding: 38rpx 32rpx; color: #EAF4FF; display: flex; align-items: center;
        justify-content: space-between;
        box-shadow: 0 0 34rpx rgba(0,180,255,.22), 0 18rpx 44rpx rgba(0,0,0,.45);
        margin-bottom: 28rpx; position: relative; overflow: hidden; }
/* 星球与轨道：纯 CSS 装饰，不承载交互 */
.hero::before { content: ''; position: absolute; right: -100rpx; bottom: -170rpx;
                width: 380rpx; height: 380rpx; border-radius: 50%;
                background: rgba(0,229,255,.08); border: 3rpx dashed rgba(0,229,255,.42);
                box-shadow: 0 0 0 46rpx rgba(0,229,255,.035), 0 0 0 92rpx rgba(139,108,255,.04),
                            0 0 40rpx rgba(0,229,255,.25); }
.hero::after { content: ''; position: absolute; left: 44%; top: 30rpx;
               width: 10rpx; height: 10rpx; border-radius: 50%; background: #00E5FF;
               box-shadow: 0 0 14rpx #00E5FF, 54rpx 40rpx 0 -2rpx #8B6CFF, -36rpx 96rpx 0 -3rpx #FF3D9A; }
.hero .planet { right: 186rpx; top: 16rpx; }
.hero-l { flex: 1; position: relative; z-index: 1; }
.hero .t { font-size: 24rpx; opacity: .88; }
.hero .n { font-size: 70rpx; font-weight: 800; line-height: 1.15; margin: 8rpx 0 18rpx;
             letter-spacing: -2rpx; color: #5BF0FF; text-shadow: 0 0 26rpx rgba(0,229,255,.7); }
.hero .unit { font-size: 24rpx; font-weight: 400; opacity: .9; margin-left: 8rpx; }
.hero .f { font-size: 24rpx; opacity: .9; margin-top: 16rpx; }
.hero-bar { background: rgba(0,229,255,.18); width: 360rpx; }
.ring { width: 160rpx; height: 160rpx; border-radius: 50%; flex: 0 0 160rpx;
        border: 16rpx solid rgba(0,229,255,.20); border-top-color: #00E5FF;
        background: rgba(0,229,255,.07);
        border-right-color: #8B6CFF; transform: rotate(-45deg);
        box-shadow: 0 0 26rpx rgba(0,229,255,.30), inset 0 0 20rpx rgba(0,229,255,.15);
        display: flex; flex-direction: column; align-items: center; justify-content: center;
        margin-left: 20rpx; position: relative; z-index: 1; }
.ring-num { font-size: 34rpx; font-weight: 700; transform: rotate(45deg); }
.ring-cap { font-size: 22rpx; opacity: .9; transform: rotate(45deg); }

.quick { display: flex; gap: 16rpx; margin-bottom: 28rpx; }
.quick .q { flex: 1; display: flex; align-items: center; gap: 16rpx;
            background: linear-gradient(150deg, rgba(24,38,74,.92), rgba(11,19,42,.94));
            border: 2rpx solid rgba(0,229,255,.22); border-radius: 20rpx 20rpx 20rpx 8rpx;
            padding: 22rpx 18rpx; box-shadow: 0 0 22rpx rgba(0,180,255,.12);
            font-size: 26rpx; font-weight: 700; color: #EAF4FF; }
.quick .qi { width: 76rpx; height: 76rpx; border-radius: 50%; margin: 0; flex: 0 0 76rpx;
             display: flex; align-items: center; justify-content: center; }
.quick .ic { width: 42rpx; height: 42rpx; flex-basis: 42rpx; }

.weak-row { display: flex; align-items: center; gap: 18rpx; margin-bottom: 22rpx; }
.weak-row .wk { font-size: 24rpx; width: 236rpx; flex: 0 0 236rpx; }
.weak-row .pbar { flex: 1; }
.weak-row .pct { font-size: 24rpx; font-weight: 700; width: 64rpx; text-align: right; }
.tip { margin-top: 20rpx; background: #101A33; padding: 18rpx 20rpx; border-radius: 24rpx;
       font-size: 24rpx; color: #93A9D0; }

.mini { display: flex; gap: 18rpx; padding: 18rpx 0; border-bottom: 2rpx solid #101A33; }
.mini:first-of-type { padding-top: 0; }
.mini:last-of-type { border: 0; padding-bottom: 0; }
.mm-strip { width: 8rpx; border-radius: 8rpx; flex: 0 0 8rpx; }
.mt4 { margin-top: 8rpx; }

.wk-stat { display: flex; justify-content: space-around; text-align: center; }
.wk-stat .v { font-size: 34rpx; font-weight: 700; }
.wk-stat .l { font-size: 24rpx; color: #93A9D0; }
</style>
