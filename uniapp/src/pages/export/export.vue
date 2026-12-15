<template>
<view class="uni-root">
  <view class="page-wrap has-floatbar">
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>选择要打印的错题</view>
        <text class="tiny muted">共 {{total}} 条</text>
      </view>
      <view class="ex-desc">勾选需要的题目，生成可打印试卷（浏览器打开后可另存为 PDF）；题目原图会一并保留，答案可自行决定是否附带。</view>
      <input class="title-input" placeholder="试卷标题" :value="paperTitle" @input="onTitleInput" />
      <view class="opt-row" @click="toggleAnswer">
        <view :class="['box', (includeAnswer ? 'on' : '')]">{{includeAnswer ? '✓' : ''}}</view>
        <text>附带正确答案与我的答案</text>
        <text class="tiny muted">{{includeAnswer ? '含答案版' : '隐藏答案版'}}</text>
      </view>
    </view>

    <view class="searchbar">
      <view class="ic ic-search"></view>
      <input placeholder="搜索题干、知识点或试卷名" :value="keyword" @input="onSearch" @confirm="doSearch" confirm-type="search" />
      <view class="sbtn" @click="doSearch">搜索</view>
    </view>

    <scroll-view scroll-x="" class="chip-row">
      <template v-for="(item, index) in subjectChips" :key="item.id">
        <view :class="['chip', (subjectIndex === index ? 'on' : '')]" @click="onSubject" :data-idx="index">{{item.name}}</view>
      </template>
    </scroll-view>

    <view class="filter-row">
      <view class="f" @click="openKp">{{filterLabel}} <view class="ic ic-right ic-sm"></view></view>
      <view class="f" @click="selectWeakQuick">只练未掌握</view>
    </view>

    <view class="tool-row">
      <view class="tl" @click="selectAll">全选本页</view>
      <view class="tl" @click="selectNone">清空已选</view>
      <view class="tl" @click="selectInvert">反选</view>
      <view class="tl" @click="exportAll">导出全部</view>
    </view>
    <view class="result-line">当前显示 {{items.length}} 题 · 已选 {{selectedCount}} 题（切换筛选不会清掉已选）</view>

    <view v-for="(item, index) in items" :key="item.id"
          :class="['ecard', (selected[item.id] ? 'on' : '')]" @click="toggleItem" :data-id="item.id">
      <view :class="['ck', (selected[item.id] ? 'on' : '')]">{{selected[item.id] ? '✓' : ''}}</view>
      <view class="grow">
        <view class="row between" style="margin-bottom:10rpx">
          <text class="tiny muted">{{item.subject}} · 第{{item.q_no}}题</text>
          <text :class="['tag', item.masteryTag]">{{item.mastery}}</text>
        </view>
        <view class="stem ell2">{{item.short}}</view>
        <view v-if="item.thumbUrl" class="thumb-row">
          <image class="thumb" :src="item.thumbUrl" mode="aspectFill" />
          <text class="tiny muted">含题目原图</text>
        </view>
        <view class="tagline">
          <text v-for="(kn, ki) in item.kpNames" :key="ki" class="tag blue">{{kn}}</text>
          <text class="tag red">{{item.cause}}</text>
          <text class="tag gray">{{item.stars}}</text>
        </view>
      </view>
    </view>

    <view v-if="!loading && items.length === 0" class="empty">没有符合条件的错题，换个筛选试试</view>
    <view class="safe-tip">导出内容来自 /api/export/paper · 仅包含你勾选的题目</view>
  </view>

  <view class="floatbar">
    <view class="fb-info">已选 <text class="n">{{selectedCount}}</text> 题</view>
    <view :class="['btn', (selectedCount ? '' : 'gray')]" @click="generate">生成打印试卷</view>
  </view>

  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">按知识点筛选</view>
    <view class="sheet-sub">选择后只显示该知识点的错题，已选题目仍保留</view>
    <view v-for="(item, index) in kpOptions" :key="index" class="sheet-opt" @click="onKpOption" :data-value="item">{{item}}</view>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">取消</view>
  </view>

  <!-- 页面内弹层：随页面卸载自动消失，避免全局 showModal 遮罩跨路由残留 -->
  <view v-if="modalShow" class="sheet-mask" @click="closeModal"></view>
  <view v-if="modalShow" class="sheet">
    <view class="sheet-title">组卷完成</view>
    <view class="sheet-sub">{{modalText}}</view>
    <view class="btn" style="margin-top:20rpx" @click="closeModal">好的</view>
  </view>
</view>
</template>

<script>
/**
 * 组卷打印页：把「一键全量导出」升级为「逐题勾选后再导出」。
 *
 * 服务端 /api/export/paper 早已支持 mistake_ids，只是此前前端三个入口都
 * 没传，导致无论选什么条件都导出全部错题。这里把选题能力暴露出来：
 *   - 支持搜索 / 学科 / 知识点筛选，跨筛选保留已选
 *   - 全选本页、清空、反选、只选未掌握、导出全部
 *   - 错题本多选模式可带 ids=1,2,3 跳进来预选
 *   - 生成时按 mistake_ids 精确导出，题图与整卷原图随试卷一起保留
 */
import { createPage, ds } from '@/utils/page.js';
import api, { fileUrl } from '@/utils/request.js';
import util from '@/utils/util.js';
import { exportPaperFile } from '@/utils/export.js';

const SUBJECT_CHIPS = [
  { id: 0, name: '全部学科' }, { id: 1, name: '数学' }, { id: 2, name: '物理' },
  { id: 3, name: '化学' }, { id: 4, name: '语文' }, { id: 5, name: '英语' },
  { id: 6, name: '生物' },
];
const KP_OPTIONS = ['全部知识点', '二次函数·图像与性质', '一元二次不等式',
                    '牛顿第二定律应用', '氧化还原·方程式配平', '完形填空·上下文逻辑'];
const KP_ID_BY_LABEL = {
  '二次函数·图像与性质': 3, '一元二次不等式': 6, '牛顿第二定律应用': 13,
  '氧化还原·方程式配平': 20, '完形填空·上下文逻辑': 25,
};

export default createPage({
  data: {
    subjectChips: SUBJECT_CHIPS, kpOptions: KP_OPTIONS,
    subjectIndex: 0, keyword: '', filterLabel: '知识点', kpId: 0, mastery: '',
    paperTitle: '错题重做卷', includeAnswer: false,
    items: [], total: 0, loading: true, selected: {},
    sheetShow: false, generating: false,
    modalShow: false, modalText: '',
  },

  computed: {
    selectedCount() {
      const s = this.selected || {};
      return Object.keys(s).filter(function (k) { return !!s[k]; }).length;
    },
  },

  onLoad: function (options) {
    const o = options || {};
    if (o.include === '1' || o.include === 1) this.setData({ includeAnswer: true });
    if (o.title) this.setData({ paperTitle: decodeURIComponent(o.title) });
    if (o.scope === 'weak') this.setData({ mastery: '未掌握' });
    if (o.picker === 'kp') this.setData({ sheetShow: true });
    const ids = String(o.ids || '').split(',').filter(function (x) { return /^\d+$/.test(x); });
    if (ids.length) {
      const pre = {};
      ids.forEach(function (x) { pre[x] = true; });
      this.setData({ selected: pre });
      util.toast('已从错题本带入 ' + ids.length + ' 道题');
    }
    this.load(function () {
      if (o.scope === 'all' || o.scope === 'weak') this.selectAll();
    }.bind(this));
  },

  onTitleInput: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ paperTitle: v });
  },
  onSearch: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ keyword: v });
  },
  doSearch: function () { this.load(); },
  toggleAnswer: function () { this.setData({ includeAnswer: !this.includeAnswer }); },
  onSubject: function (e) { this.setData({ subjectIndex: Number(ds(e, 'idx')) }); this.load(); },

  openKp: function () { this.setData({ sheetShow: true }); },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  closeModal: function () { this.setData({ modalShow: false }); },
  // 兜底清理框架 showLoading 可能遗留的透明遮罩，切路由后不应挡住新页面
  onUnload: function () {
    uni.hideLoading();
    if (typeof document !== 'undefined') {
      const m = document.querySelector('.uni-mask');
      if (m && m.style) m.style.display = 'none';
    }
  },
  onKpOption: function (e) {
    const v = ds(e, 'value');
    this.setData({
      sheetShow: false,
      kpId: KP_ID_BY_LABEL[v] || 0,
      filterLabel: v === '全部知识点' ? '知识点' : util.cut(v, 6),
    });
    this.load();
  },

  load: function (cb) {
    const that = this;
    const params = { user_id: 1, limit: 200 };
    const sid = SUBJECT_CHIPS[this.subjectIndex].id;
    if (sid) params.subject_id = sid;
    if (this.mastery) params.mastery = this.mastery;
    if (this.kpId) params.kp_id = this.kpId;
    if (this.keyword) params.keyword = this.keyword;
    api.get('/mistakes', params).then(function (d) {
      const items = (d.items || []).map(function (m) {
        return Object.assign({}, m, {
          subject: util.subjectName(m.subject_id),
          masteryTag: util.masteryTag(m.mastery),
          stars: util.stars(m.difficulty),
          short: util.cut(m.stem, 60),
          thumbUrl: fileUrl(m.image_url),
          kpNames: (m.kp_ids || []).map(util.kpName),
        });
      });
      that.setData({ loading: false, items: items, total: d.total || items.length });
      if (cb) cb();
    }).catch(function () {
      that.setData({ loading: false });
      if (cb) cb();
    });
  },

  toggleItem: function (e) {
    const id = String(ds(e, 'id'));
    const s = Object.assign({}, this.selected || {});
    if (s[id]) delete s[id]; else s[id] = true;
    this.setData({ selected: s });
  },
  selectAll: function () {
    const s = Object.assign({}, this.selected || {});
    (this.items || []).forEach(function (m) { s[String(m.id)] = true; });
    this.setData({ selected: s });
  },
  selectNone: function () { this.setData({ selected: {} }); },
  selectInvert: function () {
    const s = Object.assign({}, this.selected || {});
    (this.items || []).forEach(function (m) {
      const k = String(m.id);
      if (s[k]) delete s[k]; else s[k] = true;
    });
    this.setData({ selected: s });
  },
  selectWeakQuick: function () {
    const s = Object.assign({}, this.selected || {});
    (this.items || []).forEach(function (m) { if (m.mastery === '未掌握') s[String(m.id)] = true; });
    this.setData({ selected: s });
    util.toast('已勾选当前页的未掌握错题');
  },

  /** 一键导出全部错题（不传 mistake_ids），保留原来的快捷能力 */
  exportAll: function () { this.doExport(null); },
  /** 只导出勾选的题目 */
  generate: function () {
    const s = this.selected || {};
    const ids = Object.keys(s).filter(function (k) { return !!s[k]; }).map(Number);
    if (!ids.length) { util.toast('请先勾选至少一道题，或点「导出全部」'); return; }
    this.doExport(ids);
  },

  doExport: function (ids) {
    if (this.generating) return;
    const that = this;
    const body = {
      user_id: 1,
      include_answer: !!this.includeAnswer,
      title: this.paperTitle || '错题重做卷',
    };
    if (ids && ids.length) body.mistake_ids = ids;
    this.setData({ generating: true });
    uni.showLoading({ title: '正在组卷…' });
    api.post('/export/paper', body).then(function (d) {
      uni.hideLoading();
      that.setData({ generating: false });
      const saved = exportPaperFile(d);
      that.setData({
        modalShow: true,
        modalText: '共 ' + d.count + ' 题，' + (that.includeAnswer ? '含答案' : '已隐藏答案') +
                    '。' + (saved ? '已生成可打印的 HTML 试卷，打开后可直接打印为 PDF。'
                                  : '请在网页端导出打印。'),
      });
    }).catch(function () {
      uni.hideLoading();
      that.setData({ generating: false });
      util.toast('组卷失败，请检查网络');
    });
  },
});
</script>

<style>
.ex-desc { font-size: 22rpx; color: var(--sub); line-height: 1.7; margin-bottom: 20rpx; }
.title-input { background: #F7F8FC; border-radius: 16rpx; padding: 18rpx 20rpx;
               font-size: 25rpx; color: var(--text); }
.opt-row { display: flex; align-items: center; gap: 14rpx; margin-top: 20rpx; font-size: 24rpx; }
.opt-row .box { width: 34rpx; height: 34rpx; border: 2rpx solid #C9D1E4; border-radius: 8rpx;
                display: flex; align-items: center; justify-content: center;
                font-size: 22rpx; color: #fff; flex: 0 0 34rpx; }
.opt-row .box.on { background: var(--primary); border-color: var(--primary); }
.opt-row .muted { margin-left: auto; }
.filter-row { display: flex; gap: 12rpx; margin-bottom: 18rpx; }
.filter-row .f { flex: 1; background: #fff; border-radius: 18rpx; padding: 14rpx 4rpx;
                 text-align: center; font-size: 21rpx; color: #606B82;
                 box-shadow: 0 6rpx 20rpx rgba(31,45,92,.06);
                 display: flex; align-items: center; justify-content: center; gap: 4rpx; }
.tool-row { display: flex; gap: 12rpx; margin-bottom: 14rpx; }
.tool-row .tl { flex: 1; text-align: center; background: #fff; border: 2rpx solid #E7EAF4;
                border-radius: 16rpx; padding: 12rpx 0; font-size: 21rpx; color: var(--primary); }
.result-line { font-size: 21rpx; color: #B4BBC9; padding: 0 4rpx 12rpx; }
.ecard { display: flex; align-items: flex-start; gap: 18rpx; background: #fff;
         border: 2rpx solid transparent; border-radius: 24rpx; padding: 22rpx;
         box-shadow: var(--shadow); margin-bottom: 18rpx; }
.ecard.on { border-color: var(--primary); background: #FAFBFF; }
.ecard .ck { flex: 0 0 36rpx; width: 36rpx; height: 36rpx; margin-top: 4rpx;
             border: 2rpx solid #C9D1E4; border-radius: 10rpx; color: #fff;
             display: flex; align-items: center; justify-content: center; font-size: 22rpx; }
.ecard .ck.on { background: var(--primary); border-color: var(--primary); }
.ecard .stem { font-size: 25rpx; line-height: 1.6; margin-bottom: 10rpx; }
.thumb-row { display: flex; align-items: center; gap: 12rpx; margin: 8rpx 0; }
.thumb { width: 88rpx; height: 66rpx; border-radius: 10rpx; background: #F2F3F7;
         border: 2rpx solid #EDF0F6; flex: 0 0 88rpx; }
.fb-info { font-size: 23rpx; color: var(--sub); white-space: nowrap; }
.fb-info .n { font-size: 34rpx; font-weight: 700; color: var(--primary); }
</style>
