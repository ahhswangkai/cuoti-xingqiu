<template>
<view class="uni-root">
  <view class="page-wrap has-floatbar">
    <view class="card">
      <view class="card-head">
        <view class="card-title"><view class="bar"></view>挑出要打印的题</view>
        <text class="tiny muted">共 {{total}} 条</text>
      </view>
      <input class="title-input" placeholder="试卷标题" :value="paperTitle" @input="onTitleInput" />
      <view class="opt-row" @click="toggleAnswer">
        <view :class="['box', (includeAnswer ? 'on' : '')]">{{includeAnswer ? '✓' : ''}}</view>
        <text>把答案也印出来</text>
      </view>
    </view>

    <view class="searchbar">
      <view class="ic ic-search"></view>
      <input placeholder="搜一搜题目" :value="keyword" @input="onSearch" @confirm="doSearch" confirm-type="search" />
      <view class="sbtn" @click="doSearch">搜索</view>
    </view>

    <scroll-view scroll-x="" class="chip-row">
      <template v-for="(item, index) in subjectChips" :key="item.id">
        <view :class="['chip', (subjectIndex === index ? 'on' : '')]" @click="onSubject" :data-idx="index">{{item.name}}</view>
      </template>
    </scroll-view>

    <view class="filter-row">
      <view class="f" @click="openKp">{{filterLabel}} <view class="ic ic-right ic-sm"></view></view>
      <view class="f" @click="selectWeakQuick">只看还不会的</view>
    </view>

    <view class="result-line row between">
      <text>已选 {{selectedCount}} 题</text>
      <view class="pick-row"><text class="pick-link" @click="selectAll">全选</text><text class="pick-link" @click="selectNone">清空</text></view>
    </view>

    <view v-for="(item, index) in visibleItems" :key="item.id"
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
        </view>
        <view class="tagline">
          <text v-if="item.kpNames.length" class="tag blue">{{item.kpNames[0]}}</text>
          <text class="tag red">{{item.cause}}</text>
        </view>
      </view>
    </view>

    <view v-if="!loading && items.length === 0" class="empty">没有符合条件的错题，换个筛选试试</view>
    <view v-if="items.length > shown" class="btn ghost more-btn" @click="showMore">再看几题（还有 {{items.length - shown}} 题）</view>
    
  </view>

  <view class="floatbar">
    <view class="fb-info">已选 <text class="n">{{selectedCount}}</text> 题</view>
    <view :class="['btn', (selectedCount ? '' : 'gray')]" @click="generate">生成试卷</view>
  </view>

  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">按知识点筛选</view>
    <view v-for="(item, index) in kpOptions" :key="index" class="sheet-opt" @click="onKpOption" :data-value="item">{{item}}</view>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">取消</view>
  </view>

  <!-- 页面内弹层：随页面卸载自动消失，避免全局 showModal 遮罩跨路由残留 -->
  <view v-if="modalShow" class="sheet-mask" @click="closeModal"></view>
  <view v-if="modalShow" class="sheet">
    <view class="sheet-title">组卷完成</view>
    <view class="sheet-sub">{{modalText}}</view>
    <view v-if="printUrl" class="btn" style="margin-top:20rpx" @click="openPrint">打开试卷打印</view>
    <view class="btn gray" style="margin-top:20rpx" @click="closeModal">好的</view>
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
import { exportPaperFile, printPageUrl } from '@/utils/export.js';

// 学科 / 知识点不再写死：onLoad 从 /api/filter-options 按真实错题聚合加载
const DEFAULT_CHIPS = [{ id: 0, name: '全部学科' }];
const DEFAULT_KP_OPTIONS = ['全部知识点'];

export default createPage({
  data: {
    subjectChips: DEFAULT_CHIPS, kpOptions: DEFAULT_KP_OPTIONS, kpIdByLabel: {},
    subjectIndex: 0, keyword: '', filterLabel: '知识点', kpId: 0, mastery: '',
    paperTitle: '错题重做卷', includeAnswer: false,
    items: [], total: 0, loading: true, selected: {}, shown: 5,
    sheetShow: false, generating: false,
    modalShow: false, modalText: '', printUrl: '',
  },

  computed: {
    selectedCount() {
      const s = this.selected || {};
      return Object.keys(s).filter(function (k) { return !!s[k]; }).length;
    },
    visibleItems() { return (this.items || []).slice(0, this.shown); },
  },

  onLoad: function (options) {
    const o = options || {};
    if (o.include === '1' || o.include === 1) this.setData({ includeAnswer: true });
    if (o.title) this.setData({ paperTitle: decodeURIComponent(o.title) });
    if (o.scope === 'weak') this.setData({ mastery: '未掌握' });
    if (o.picker === 'kp') this._pendingKpSheet = true;
    this.loadOptions();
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

  /** 筛选项来自真实错题聚合，新增学科 / 知识点 / 错因自动出现 */
  loadOptions: function () {
    const that = this;
    api.get('/filter-options', { user_id: 1 }).then(function (d) {
      const chips = (d.subjects && d.subjects.length) ? d.subjects : DEFAULT_CHIPS;
      const opts = DEFAULT_KP_OPTIONS.slice();
      const map = {};
      (d.knowledge_points || []).forEach(function (k) {
        map[k.name] = k.id;
        opts.push(k.name);
      });
      that.setData({ subjectChips: chips, kpOptions: opts, kpIdByLabel: map });
      if (that._pendingKpSheet) {
        that._pendingKpSheet = false;
        that.setData({ sheetShow: true });
      }
    }).catch(function () {});
  },

  showMore: function () { this.setData({ shown: this.shown + 5 }); },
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
      kpId: (this.kpIdByLabel || {})[v] || 0,
      filterLabel: v === '全部知识点' ? '知识点' : util.cut(v, 6),
    });
    this.load();
  },

  load: function (cb) {
    const that = this;
    const params = { user_id: 1, limit: 200 };
    const chips = this.subjectChips || DEFAULT_CHIPS;
    const sid = (chips[this.subjectIndex] || chips[0]).id;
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
  selectWeakQuick: function () {
    const s = Object.assign({}, this.selected || {});
    (this.items || []).forEach(function (m) { if (m.mastery === '未掌握') s[String(m.id)] = true; });
    this.setData({ selected: s });
    util.toast('已勾选当前页的未掌握错题');
  },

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
    // #ifdef H5
    try {
      const m = window.location.search.match(/[?&]sharecode=([^&]+)/);
      if (m) body.sharecode = m[1];
    } catch (e) { /* 非浏览器环境忽略 */ }
    // #endif
    this.setData({ generating: true });
    uni.showLoading({ title: '正在组卷…' });
    api.post('/export/paper', body).then(function (d) {
      uni.hideLoading();
      that.setData({ generating: false });
      const head = '共 ' + d.count + ' 题，' + (that.includeAnswer ? '含答案' : '已隐藏答案') + '。';
      // 主路径：服务端直出可打印页，微信内置浏览器也能打开后打印
      const url = printPageUrl(d);
      if (url) {
        that.setData({ printUrl: url, modalShow: true,
                       modalText: head + '已生成可打印试卷，点「打开试卷打印」即可打印或另存为 PDF。' });
      } else {
        // 离线演示 / 老服务端：退回桌面浏览器的 HTML 下载
        const saved = exportPaperFile(d);
        that.setData({ printUrl: '', modalShow: true,
                       modalText: head + (saved ? '已生成可打印的 HTML 试卷，打开后可打印为 PDF。'
                                                : '请在网页端导出打印。') });
      }
    }).catch(function () {
      uni.hideLoading();
      that.setData({ generating: false });
      util.toast('组卷失败，请检查网络');
    });
  },

  openPrint: function () {
    const u = this.printUrl;
    if (!u) return;
    // #ifdef H5
    if (typeof window !== 'undefined' && window.open) { window.open(u, '_blank'); return; }
    // #endif
    util.toast('请在网页端打开可打印试卷');
  },
});
</script>

<style>
.ex-desc { font-size: 24rpx; color: var(--sub); line-height: 1.7; margin-bottom: 20rpx; }
.title-input { background: #101A33; border-radius: 16rpx; padding: 18rpx 20rpx;
               font-size: 25rpx; color: var(--text); }
.opt-row { display: flex; align-items: center; gap: 14rpx; margin-top: 20rpx; font-size: 24rpx; }
.opt-row .box { width: 34rpx; height: 34rpx; border: 2rpx solid #101A33; border-radius: 8rpx;
                display: flex; align-items: center; justify-content: center;
                font-size: 24rpx; color: #fff; flex: 0 0 34rpx; }
.opt-row .box.on { background: var(--primary); border-color: var(--primary); }
.opt-row .muted { margin-left: auto; }
.filter-row { display: flex; gap: 12rpx; margin-bottom: 18rpx; }
.filter-row .f { flex: 1; background: #101A33; border-radius: 18rpx; padding: 14rpx 4rpx;
                 text-align: center; font-size: 24rpx; color: #93A9D0;
                 box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06);
                 display: flex; align-items: center; justify-content: center; gap: 4rpx; }
.tool-row { display: flex; gap: 12rpx; margin-bottom: 14rpx; }
.tool-row .tl { flex: 1; text-align: center; background: #101A33; border: 2rpx solid #101A33;
                border-radius: 16rpx; padding: 12rpx 0; font-size: 24rpx; color: var(--primary); }
.result-line { font-size: 24rpx; color: #64789F; padding: 0 4rpx 12rpx; }
.pick-row { display: flex; gap: 28rpx; }
.pick-link { color: var(--primary); font-weight: 600; }
.ecard { display: flex; align-items: flex-start; gap: 18rpx; background: #101A33;
         border: 2rpx solid transparent; border-radius: 24rpx; padding: 22rpx;
         box-shadow: var(--shadow); margin-bottom: 18rpx; }
.ecard.on { border-color: var(--primary); background: #101A33; }
.ecard .ck { flex: 0 0 36rpx; width: 36rpx; height: 36rpx; margin-top: 4rpx;
             border: 2rpx solid #101A33; border-radius: 10rpx; color: #fff;
             display: flex; align-items: center; justify-content: center; font-size: 24rpx; }
.ecard .ck.on { background: var(--primary); border-color: var(--primary); }
.ecard .stem { font-size: 25rpx; line-height: 1.6; margin-bottom: 10rpx; }
.thumb-row { display: flex; align-items: center; gap: 12rpx; margin: 8rpx 0; }
.thumb { width: 88rpx; height: 66rpx; border-radius: 10rpx; background: #101A33;
         border: 2rpx solid #101A33; flex: 0 0 88rpx; }
.fb-info { font-size: 24rpx; color: var(--sub); white-space: nowrap; }
.fb-info .n { font-size: 34rpx; font-weight: 700; color: var(--primary); }
</style>
