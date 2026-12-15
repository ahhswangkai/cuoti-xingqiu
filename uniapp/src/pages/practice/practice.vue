<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="ph">
      <view class="ph-tag"><view class="ic ic-sparkle-on ic-sm"></view>基于你的错题智能生成</view>
      <view class="ph-t">今日「举一反三」练习</view>
      <view class="ph-s">从近期错题中匹配同知识点变式题，覆盖 二次函数 / 牛顿第二定律 / 氧化还原</view>
      <view class="ph-b">
        <text class="tiny muted">5 题 · 约 8 分钟 · 难度自适应</text>
        <view class="btn sm" @click="startPractice">开始练习</view>
      </view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>专项突破</view>
        <view class="card-more" @click="openSheet" data-type="bank">知识点树 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="grid2">
        <view v-for="(item, index) in kpCells" :key="item.kp_id" class="kp-cell" @click="onKpTap" :data-id="item.kp_id">
          <view class="kn">{{item.name}}</view>
          <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
          <view class="ks"><text>掌握度 {{item.pct}}%</text><text>{{item.count}} 题</text></view>
        </view>
      </view>
    </view>
  
    <view class="card">
      <view class="card-head"><view class="card-title"><view class="bar"></view>练习方式</view></view>
      <view class="entry" @click="openSheet" data-type="review">
        <view class="ei" style="background:#EEF1FF"><view class="ic ic-refresh-on"></view></view>
        <view class="grow"><view class="et">错题再练</view><view class="ed">按艾宾浩斯计划重做原错题，隐藏答案</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view class="entry" @click="openSheet" data-type="export">
        <view class="ei" style="background:#FFF0E6"><view class="ic ic-print-on"></view></view>
        <view class="grow"><view class="et">组卷打印</view><view class="ed">勾选要打印的错题，生成可打印试卷</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view class="entry" @click="openSheet" data-type="bank">
        <view class="ei" style="background:#EAF8F2"><view class="ic ic-layers-on"></view></view>
        <view class="grow"><view class="et">同步题库</view><view class="ed">人教版 · 教材章节 + 近 5 年真题</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>本周练习</view>
        <view class="card-more" @click="openSheet" data-type="bank">学情报告 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="wk-stat">
        <view><view class="v" style="color:#4B63F0">{{week.practiced || 0}}</view><view class="l">已练题目</view></view>
        <view><view class="v" style="color:#22B07D">{{week.accuracyText || '0%'}}</view><view class="l">正确率</view></view>
        <view><view class="v" style="color:#FF8A3D">{{weakCount}}</view><view class="l">薄弱知识点</view></view>
        <view><view class="v">{{week.pending_review || 0}}</view><view class="l">待复习</view></view>
      </view>
    </view>
    <view class="safe-tip">题库与错题本共用知识点树，推题基于 /api/practice/generate</view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">{{sheetType === 'bank' ? '题目均挂到知识点树叶子' : '选择后立即生效'}}</view>
    <template v-if="sheetType === 'bank'">
      <view v-for="(item, index) in bankQuestions" :key="item.id" class="bank-item">
        <view class="small bold ell2">{{item.short}}</view>
        <view class="tiny muted">{{item.source}} · 难度 {{item.difficulty}}</view>
      </view>
    </template>
    <template v-else>
      <view v-for="(item, index) in sheetOptions" :key="item" class="sheet-opt" @click="onOptionTap" :data-value="item">{{item}}</view>
    </template>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">关闭</view>
  </view>
    <tab-bar :current="2" />
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';

const KP_CELLS = [
  { kp_id: 3, name: '二次函数图像与性质', pct: 32, count: 18, color: '#F5524C' },
  { kp_id: 6, name: '一元二次不等式', pct: 48, count: 12, color: '#F5A623' },
  { kp_id: 13, name: '牛顿第二定律', pct: 55, count: 24, color: '#F5A623' },
  { kp_id: 20, name: '氧化还原配平', pct: 38, count: 16, color: '#F5524C' },
  { kp_id: 14, name: '受力分析', pct: 72, count: 20, color: '#22B07D' },
  { kp_id: 25, name: '完形填空逻辑', pct: 86, count: 30, color: '#22B07D' },
];

export default createPage({
  data: {
    kpCells: KP_CELLS,
    week: {}, weakCount: 0,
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
      that.setData({ week: w, kpCells: cells, weakCount: weak.length });
    }).catch(function () {});
  },

  startPractice: function () {
    const that = this;
    uni.showLoading({ title: '正在生成练习…', mask: true });
    api.post('/practice/generate', { user_id: 1, size: 5 }).then(function (p) {
      uni.hideLoading();
      uni.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id });
    }).catch(function () {
      uni.hideLoading();
      util.toast('暂无可练习题目');
    });
  },

  onKpTap: function (e) {
    const kp = Number(ds(e, 'id'));
    uni.showLoading({ title: '正在组题…', mask: true });
    api.post('/practice/generate', { user_id: 1, kp_ids: [kp], size: 5 }).then(function (p) {
      uni.hideLoading();
      uni.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id });
    }).catch(function () {
      uni.hideLoading();
      util.toast('该知识点暂无题目');
    });
  },

  openSheet: function (e) {
    const type = ds(e, 'type');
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
    const v = ds(e, 'value');
    const type = this.sheetType;
    const that = this;
    if (type === 'export') {
      const include = v.indexOf('附带') >= 0;
      that.setData({ sheetShow: false });
      uni.navigateTo({ url: '/pages/export/export?include=' + (include ? '1' : '0') });
    } else {
      that.setData({ sheetShow: false });
      that.startPractice();
    }
  },
});
</script>

<style>
.ph { background: linear-gradient(120deg, #EEF1FF, #F6EEFF); border: 2rpx solid #E2E6FF;
      border-radius: 32rpx; padding: 28rpx; margin-bottom: 24rpx; }
.ph-tag { display: inline-flex; align-items: center; gap: 6rpx; background: #4B63F0; color: #fff;
          font-size: 20rpx; padding: 6rpx 16rpx; border-radius: 40rpx; margin-bottom: 16rpx; }
.ph-t { font-size: 30rpx; font-weight: 700; margin-bottom: 8rpx; }
.ph-s { font-size: 22rpx; color: #77809A; line-height: 1.6; }
.ph-b { margin-top: 22rpx; display: flex; align-items: center; justify-content: space-between; }

.grid2 { display: flex; flex-wrap: wrap; gap: 18rpx; }
.kp-cell { width: calc(50% - 9rpx); background: #fff; border-radius: 24rpx; padding: 22rpx;
           box-shadow: 0 6rpx 20rpx rgba(31,45,92,.06); box-sizing: border-box; }
.kp-cell .kn { font-size: 23rpx; font-weight: 600; margin-bottom: 14rpx; }
.kp-cell .pbar { height: 10rpx; margin-bottom: 10rpx; }
.kp-cell .ks { display: flex; justify-content: space-between; font-size: 20rpx; color: #8A93A6; }

.entry { display: flex; align-items: center; gap: 22rpx; padding: 22rpx 0;
         border-bottom: 2rpx solid #EDF0F6; }
.entry:first-of-type { padding-top: 0; }
.entry:last-of-type { border: 0; padding-bottom: 0; }
.entry .ei { width: 72rpx; height: 72rpx; border-radius: 20rpx; flex: 0 0 72rpx;
             display: flex; align-items: center; justify-content: center; }
.entry .et { font-size: 25rpx; font-weight: 600; }
.entry .ed { font-size: 21rpx; color: #8A93A6; margin-top: 2rpx; }
.wk-stat { display: flex; justify-content: space-around; text-align: center; }
.wk-stat .v { font-size: 34rpx; font-weight: 700; }
.wk-stat .l { font-size: 20rpx; color: #8A93A6; }
.bank-item { background: #F7F8FC; border-radius: 18rpx; padding: 20rpx; margin-bottom: 14rpx; }
</style>
