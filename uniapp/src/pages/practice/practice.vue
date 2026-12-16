<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="ph">
      <view class="ph-tag"><view class="ic ic-sparkle-on ic-sm"></view>照着你的错题出</view>
      <view class="ph-t">今天练这些</view>
      <view class="ph-b">
        <text class="tiny muted">5 题 · 由易到难</text>
        <view class="btn sm" @click="startPractice">开始练习</view>
      </view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>专项突破</view>
        <view class="card-more" @click="openKpSheet">全部知识点 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="grid2">
        <view v-for="(item, index) in kpTop" :key="item.kp_id" class="kp-cell" @click="onKpTap" :data-id="item.kp_id">
          <view class="kn">{{item.name}}</view>
          <view class="pbar"><view class="fill" :style="'width:' + (item.pct) + '%;background:' + (item.color)"></view></view>
          <view class="ks"><text>会了 {{item.pct}}%</text><text>{{item.count}} 题</text></view>
        </view>
      </view>
      <view v-if="!kpTop.length" class="tiny muted" style="padding:12rpx 0">录入错题后，这里会出现要练的知识点</view>
    </view>
  
    <view class="card">
      <view class="card-head"><view class="card-title"><view class="bar"></view>练习方式</view></view>
      <view class="entry" @click="openSheet" data-type="review">
        <view class="ei" style="background:#101A33"><view class="ic ic-refresh-on"></view></view>
        <view class="grow"><view class="et">错题再练</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view class="entry" @click="openSheet" data-type="export">
        <view class="ei" style="background:#101A33"><view class="ic ic-print-on"></view></view>
        <view class="grow"><view class="et">组卷打印</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view class="entry" @click="openSheet" data-type="bank">
        <view class="ei" style="background:#101A33"><view class="ic ic-layers-on"></view></view>
        <view class="grow"><view class="et">同步题库</view></view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>这周练了什么</view>
        <view class="card-more" @click="goReport">看看报告 <view class="ic ic-right ic-sm"></view></view>
      </view>
      <view class="wk-stat">
        <view><view class="v" style="color:#5BF0FF">{{week.practiced || 0}}</view><view class="l">已练题目</view></view>
        <view><view class="v" style="color:#3DFFB0">{{week.accuracyText || '0%'}}</view><view class="l">正确率</view></view>
      </view>
    </view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">{{sheetSub}}</view>
    <template v-if="sheetType === 'bank'">
      <view v-for="(item, index) in bankQuestions" :key="item.id" class="bank-item" @click="onBankTap" :data-id="item.id">
        <view class="small bold ell2">{{item.short}}</view>
        <view class="tiny muted">{{item.source}} · 难度 {{item.difficulty}}　<text class="bi-hint">练这类题 ›</text></view>
      </view>
    </template>
    <template v-else-if="sheetType === 'kps'">
      <view v-for="(item, index) in kpAll" :key="item.kp_id" class="sheet-opt" @click="onKpOption" :data-id="item.kp_id">{{item.name}} · 会了 {{item.pct}}%</view>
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
/**
 * 练习页（P0）：全部入口接真实数据
 *  - 专项突破格子 / 全部知识点：/api/knowledge-progress 按掌握度真实聚合
 *  - 错题再练三个选项：各自取真实 mistake_ids 再生成练习，不再一律 startPractice()
 *  - 同步题库题项：可点，按该题知识点生成同类练习
 *  - 看看报告：跳真实报告页
 */
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';

const REVIEW_OPTIONS = ['按今日复习计划重做', '只练未掌握错题', '按错因专项重做'];

export default createPage({
  computed: {
    kpTop() { return (this.kpCells || []).slice(0, 3); },
  },

  data: {
    kpCells: [], kpAll: [],
    week: {}, weakCount: 0,
    sheetShow: false, sheetTitle: '', sheetSub: '', sheetOptions: [], sheetType: '',
    bankQuestions: [], causeOptions: [],
  },

  onLoad: function () { this.load(); this.loadProgress(); this.loadOptions(); },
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
      that.setData({ week: w });
    }).catch(function () {});
  },

  /** 真实知识点掌握度，薄弱优先；格子数随实际错题知识点变化 */
  loadProgress: function () {
    const that = this;
    api.get('/knowledge-progress', { user_id: 1, limit: 12 }).then(function (d) {
      const items = (d.items || []).map(function (x) {
        return Object.assign({}, x, {
          color: x.pct < 50 ? '#FF5C7A' : x.pct < 75 ? '#FFC861' : '#3DFFB0',
        });
      });
      that.setData({ kpCells: items, kpAll: items,
                     weakCount: items.filter(function (x) { return x.pct < 65; }).length });
    }).catch(function () {});
  },

  loadOptions: function () {
    const that = this;
    api.get('/filter-options', { user_id: 1 }).then(function (d) {
      that.setData({ causeOptions: (d.causes || []).map(function (c) { return c.name; }) });
    }).catch(function () {});
  },

  /** 统一生成练习：按真实 ids / kp_ids 调 /api/practice/generate */
  generate: function (body) {
    uni.showLoading({ title: '正在组题…', mask: true });
    api.post('/practice/generate', Object.assign({ user_id: 1, size: 5 }, body || {}))
      .then(function (p) {
        uni.hideLoading();
        uni.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id });
      }).catch(function () {
        uni.hideLoading();
        util.toast('暂无可练习题目');
      });
  },

  startPractice: function () { this.generate({}); },

  onKpTap: function (e) { this.generate({ kp_ids: [Number(ds(e, 'id'))] }); },
  onKpOption: function (e) {
    const id = Number(ds(e, 'id'));
    this.setData({ sheetShow: false });
    if (id) this.generate({ kp_ids: [id] });
  },
  openKpSheet: function () {
    this.setData({ sheetShow: true, sheetType: 'kps', sheetTitle: '全部知识点',
                   sheetSub: '选一个就开始练' });
  },

  openSheet: function (e) {
    const type = ds(e, 'type');
    if (type === 'export') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '生成打印试卷',
                     sheetSub: '选一个就开始', sheetOptions: ['隐藏答案版（推荐）', '附带答案与解析'] });
    } else if (type === 'bank') {
      const that = this;
      api.get('/questions', { subject_id: 1 }).then(function (list) {
        that.setData({ sheetShow: true, sheetType: type, sheetTitle: '同步题库 · 数学',
                       sheetSub: '点一道题，练它这一类', sheetOptions: [],
                       bankQuestions: (list || []).slice(0, 6).map(function (q) {
                         return { id: q.id, short: util.cut(q.stem, 34), source: q.source,
                                  difficulty: q.difficulty, kp_ids: q.kp_ids || [] };
                       }) });
      });
    } else {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '错题再练',
                     sheetSub: '选一个就开始', sheetOptions: REVIEW_OPTIONS });
    }
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },

  /** 题库题项可点：按这道题的知识点召回同类练习 */
  onBankTap: function (e) {
    const id = Number(ds(e, 'id'));
    const q = (this.bankQuestions || []).find(function (x) { return x.id === id; });
    const kpIds = (q && q.kp_ids) || [];
    this.setData({ sheetShow: false });
    if (!kpIds.length) { util.toast('这道题暂无知识点标签'); return; }
    this.generate({ kp_ids: kpIds });
  },

  onOptionTap: function (e) {
    const v = ds(e, 'value');
    const type = this.sheetType;
    const that = this;
    if (type === 'export') {
      const include = v.indexOf('附带') >= 0;
      that.setData({ sheetShow: false });
      uni.navigateTo({ url: '/pages/export/export?include=' + (include ? '1' : '0') });
    } else if (type === 'cause') {
      that.setData({ sheetShow: false });
      api.get('/mistakes', { user_id: 1, cause: v, limit: 50 }).then(function (d) {
        const ids = (d.items || []).map(function (m) { return m.id; });
        if (!ids.length) { util.toast('该错因暂时没有题目'); return; }
        that.generate({ mistake_ids: ids.slice(0, 10) });
      }).catch(function () { util.toast('获取题目失败'); });
    } else {
      that.setData({ sheetShow: false });
      this.reviewPractice(v);
    }
  },

  /** 三个「错题再练」选项各自走真实数据源，取到 ids 再交给推题引擎 */
  reviewPractice: function (v) {
    const that = this;
    if (v.indexOf('错因') >= 0) {
      const cs = this.causeOptions || [];
      if (!cs.length) { util.toast('暂无错因数据'); return; }
      this.setData({ sheetShow: true, sheetType: 'cause', sheetTitle: '按错因专项重做',
                     sheetSub: '选一个错因就开始练', sheetOptions: cs });
      return;
    }
    const p = v.indexOf('复习计划') >= 0
      ? api.get('/review/today', { user_id: 1 }).then(function (d) {
          return (d.tasks || []).map(function (t) { return t.mistake_id; }); })
      : api.get('/mistakes', { user_id: 1, mastery: '未掌握', limit: 50 }).then(function (d) {
          return (d.items || []).map(function (m) { return m.id; }); });
    p.then(function (ids) {
      if (!ids.length) { util.toast('这一类暂时没有题目'); return; }
      that.generate({ mistake_ids: ids.slice(0, 10) });
    }).catch(function () { util.toast('获取题目失败'); });
  },

  goReport: function () { uni.navigateTo({ url: '/pages/report/report' }); },
});
</script>

<style>
.ph { background: linear-gradient(120deg, rgba(0,229,255,.12), rgba(139,108,255,.12));
       border: 2rpx solid rgba(0,229,255,.30);
      border-radius: 32rpx; padding: 28rpx; margin-bottom: 24rpx; }
.ph-tag { display: inline-flex; align-items: center; gap: 6rpx; background: #5BF0FF; color: #07101F;
          font-size: 24rpx; padding: 6rpx 16rpx; border-radius: 40rpx; margin-bottom: 16rpx; }
.ph-t { font-size: 30rpx; font-weight: 700; margin-bottom: 8rpx; }
.ph-s { font-size: 24rpx; color: #93A9D0; line-height: 1.6; }
.ph-b { margin-top: 22rpx; display: flex; align-items: center; justify-content: space-between; }

.grid2 { display: flex; flex-wrap: wrap; gap: 18rpx; }
.kp-cell { width: calc(50% - 9rpx); background: #101A33; border-radius: 24rpx; padding: 22rpx;
           box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); box-sizing: border-box; }
.kp-cell .kn { font-size: 24rpx; font-weight: 600; margin-bottom: 14rpx; }
.kp-cell .pbar { height: 10rpx; margin-bottom: 10rpx; }
.kp-cell .ks { display: flex; justify-content: space-between; font-size: 24rpx; color: #93A9D0; }

.entry { display: flex; align-items: center; gap: 22rpx; padding: 22rpx 0;
         border-bottom: 2rpx solid #101A33; }
.entry:first-of-type { padding-top: 0; }
.entry:last-of-type { border: 0; padding-bottom: 0; }
.entry .ei { width: 72rpx; height: 72rpx; border-radius: 20rpx; flex: 0 0 72rpx;
             display: flex; align-items: center; justify-content: center; }
.entry .et { font-size: 25rpx; font-weight: 600; }
.entry .ed { font-size: 24rpx; color: #93A9D0; margin-top: 2rpx; }
.wk-stat { display: flex; justify-content: space-around; text-align: center; }
.wk-stat .v { font-size: 34rpx; font-weight: 700; }
.wk-stat .l { font-size: 24rpx; color: #93A9D0; }
.bank-item { background: #101A33; border-radius: 18rpx; padding: 20rpx; margin-bottom: 14rpx; }
.bi-hint { color: var(--primary); }
</style>
