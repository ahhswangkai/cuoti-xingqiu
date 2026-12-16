<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="searchbar">
      <view class="ic ic-search"></view>
      <input placeholder="搜一搜题目" :value="keyword" @input="onSearch" @confirm="doSearch" confirm-type="search" />
      <view class="sbtn" @click="doSearch">搜索</view>
      <view :class="['sbtn', 'filter-btn', (filterOpen ? 'on' : '')]" @click="toggleFilter">筛选</view>
    </view>
  
    <template v-if="filterOpen">
    <scroll-view scroll-x="" class="chip-row">
      <template v-for="(item, index) in subjectChips" :key="item.id">
        <view :class="['chip', (subjectIndex === index ? 'on' : '')]" @click="onSubject" :data-idx="index">{{item.name}}</view>
      </template>
    </scroll-view>
  
    <view class="stat-strip">
      <view class="s"><view class="v">{{countTotal || 0}}</view><view class="l">全部错题</view></view>
      <view class="s"><view class="v" style="color:#FF5C7A">{{counts['未掌握'] || 0}}</view><view class="l">未掌握</view></view>
      <view class="s"><view class="v" style="color:#FFC861">{{counts['巩固中'] || 0}}</view><view class="l">巩固中</view></view>
      <view class="s"><view class="v" style="color:#3DFFB0">{{counts['已掌握'] || 0}}</view><view class="l">已掌握</view></view>
    </view>
  
    <scroll-view scroll-x="" class="chip-row" style="margin-bottom:20rpx">
      <template v-for="(item, index) in statusChips" :key="item">
        <view :class="['chip', (statusIndex === index ? 'soft' : '')]" @click="onStatus" :data-idx="index">{{item}}</view>
      </template>
    </scroll-view>
  
    <view class="filter-row">
      <view class="f" @click="openFilter" data-type="kp">{{filterLabels.kp}} <view class="ic ic-right ic-sm"></view></view>
      <view class="f" @click="openFilter" data-type="cause">{{filterLabels.cause}} <view class="ic ic-right ic-sm"></view></view>
      <view class="f" @click="openFilter" data-type="source">{{filterLabels.source}} <view class="ic ic-right ic-sm"></view></view>
      <view class="f" @click="openFilter" data-type="sort">{{filterLabels.sort}} <view class="ic ic-right ic-sm"></view></view>
    </view>
    </template>
  
    <view class="result-line row between">
      <text>共 {{total}} 条结果</text>
      <text class="pick-link" @click="toggleSelectMode">{{selectMode ? '退出选择' : '选题打印'}}</text>
    </view>

    <view v-if="selectMode" class="pick-tools">
      <text class="pt-n">已选 <text class="n">{{selectedCount}}</text> 题</text>
      <text class="pt" @click="selectAllVisible">全选本页</text>
      <text class="pt" @click="clearSelected">清空</text>
      <text class="pt main" @click="goExportWithIds">去组卷打印</text>
    </view>
  
    <view v-for="(item, index) in visibleItems" :key="item.id"
          :class="['mcard', (selectMode ? 'pickable' : ''), (selected[item.id] ? 'picked' : '')]"
          @click="onCardTap" :data-id="item.id">
      <view v-if="selectMode" :class="['pk', (selected[item.id] ? 'on' : '')]">{{selected[item.id] ? '✓' : ''}}</view>
      <view class="strip" :style="'background:' + (item.strip)"></view>
      <view class="grow">
        <view class="row between" style="margin-bottom:10rpx">
          <text class="tiny muted">{{item.subject}} · 第{{item.q_no}}题</text>
          <text :class="['tag', (item.masteryTag)]">{{item.mastery}}</text>
        </view>
        <view class="stem ell2">{{item.short}}</view>
        <view v-if="item.thumbUrl" class="mthumb-row">
          <image class="mthumb" :src="item.thumbUrl" mode="aspectFill"
                 @click.stop="previewImg" :data-src="item.thumbUrl" />
          <text v-if="item.hasFigure" class="tag purple">含图形原图</text>
          <text v-else class="tiny muted">含题目原图</text>
        </view>
        <view class="tagline">
          <text v-for="(kn, index) in item.kpNames" :key="kn" class="tag blue">{{kn}}</text>
          <text class="tag red">{{item.cause}}</text>
          <text class="tag gray">{{item.stars}}</text>
        </view>
        <view class="meta">
          <text>{{item.date}} 录入 · 错 {{item.error_count}} 次</text>
          <text>下次 {{item.nextText}}</text>
        </view>
      </view>
    </view>
  
    <view v-if="items.length > shown" class="btn ghost more-btn" @click="showMore">再看几题（还有 {{items.length - shown}} 题）</view>
    <view v-if="!loading && items.length === 0" class="empty">没有符合条件的错题，换个筛选试试</view>
    <view class="btn ghost" style="margin-top:16rpx" @click="goCamera"><view class="ic ic-plus-on ic-sm"></view>继续录入错题</view>
    
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">选择后自动刷新错题列表</view>
    <view v-for="(item, index) in sheetOptions" :key="item" class="sheet-opt" @click="onFilterOption" :data-value="item">{{item}}</view>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">取消</view>
  </view>
    <tab-bar :current="1" />
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api, { fileUrl } from '@/utils/request.js';
import util from '@/utils/util.js';

const SUBJECT_CHIPS = [
  { id: 0, name: '全部学科' }, { id: 1, name: '数学' }, { id: 2, name: '物理' },
  { id: 3, name: '化学' }, { id: 4, name: '语文' }, { id: 5, name: '英语' },
  { id: 6, name: '生物' },
];
const STATUS_CHIPS = ['全部状态', '未掌握', '巩固中', '已掌握', '待复习'];
// 知识点下拉项 -> 服务端 knowledge_points.id，选择后以 kp_id 精确筛选
const KP_ID_BY_LABEL = {
  '二次函数·图像与性质': 3, '一元二次不等式': 6, '牛顿第二定律应用': 13,
  '氧化还原·方程式配平': 20, '完形填空·上下文逻辑': 25,
};
const FILTERS = {
  kp: { title: '选择知识点', options: ['全部知识点', '二次函数·图像与性质', '一元二次不等式',
                                    '牛顿第二定律应用', '氧化还原·方程式配平', '完形填空·上下文逻辑'] },
  cause: { title: '选择错因', options: ['全部错因', '概念不清', '计算失误', '审题偏差',
                                     '思路卡壳', '知识遗忘', '表达不规范', '时间不够'] },
  source: { title: '选择来源', options: ['全部来源', '12月月考', '周测卷', '单元测', '期末模拟', '高考真题'] },
  sort: { title: '时间范围', options: ['全部时间', '近 7 天', '近 30 天', '本学期'] },
};

export default createPage({
  data: {
    subjectChips: SUBJECT_CHIPS, statusChips: STATUS_CHIPS,
    subjectIndex: 0, statusIndex: 0,
    keyword: '', counts: {}, countTotal: 0, items: [], total: 0, loading: true,
    filterLabels: { kp: '知识点', cause: '错因', source: '来源', sort: '时间' },
    sheetShow: false, sheetTitle: '', sheetOptions: [], sheetType: '',
    filterState: { kp: '', kpId: 0, cause: '', source: '', paperId: 0, days: 0 },
    sourceOptions: FILTERS.source.options.slice(), paperByLabel: {},
    selectMode: false, selected: {}, filterOpen: false, shown: 5,
  },

  computed: {
    selectedCount() {
      const s = this.selected || {};
      return Object.keys(s).filter(function (k) { return !!s[k]; }).length;
    },
    // 默认只看 5 条，避免一屏铺满 15 条；点「再看几题」逐步展开
    visibleItems() { return (this.items || []).slice(0, this.shown); },
  },

  onLoad: function () { this.load(); this.loadPapers(); },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 });
    }
  },
  onPullDownRefresh: function () { this.load(function () { uni.stopPullDownRefresh(); }); },

  load: function (cb) {
    const that = this;
    const s = this.filterState;
    const params = { user_id: 1, limit: 50 };
    const sid = SUBJECT_CHIPS[this.subjectIndex].id;
    if (sid) params.subject_id = sid;
    const st = STATUS_CHIPS[this.statusIndex];
    if (st === '未掌握' || st === '巩固中' || st === '已掌握') params.mastery = st;
    if (st === '待复习') params.due_today = 1;
    if (s.kpId) params.kp_id = s.kpId;
    if (s.cause && s.cause !== '全部错因') params.cause = s.cause;
    // 来源是用户实际上传过的试卷，按 paper_id 精确筛选，避免写死名称筛出 0 条
    if (s.paperId) params.paper_id = s.paperId;
    else if (s.source && s.source !== '全部来源') params.source = s.source;
    if (s.days) params.days = s.days;
    if (this.keyword) params.keyword = this.keyword;

    api.get('/mistakes', params).then(function (d) {
      const items = (d.items || []).map(function (m) {
        return Object.assign({}, m, {
          subject: util.subjectName(m.subject_id),
          strip: util.subjectColor(m.subject_id),
          masteryTag: util.masteryTag(m.mastery),
          stars: util.stars(m.difficulty),
          date: util.formatDate(m.created_at),
          short: util.cut(m.stem, 46),
          thumbUrl: fileUrl(m.image_url),
          hasFigure: !!m.has_figure,
          kpNames: (m.kp_ids || []).map(util.kpName),
          nextText: m.next_review ? util.formatDate(m.next_review) : '已归档',
        });
      });
      const c = d.counts || {};
      const countTotal = (c['未掌握'] || 0) + (c['巩固中'] || 0) + (c['已掌握'] || 0);
      that.setData({ loading: false, items: items, counts: c, countTotal: countTotal,
                     total: d.total || items.length, shown: 5 });
      if (cb) cb();
    }).catch(function () {
      that.setData({ loading: false });
      if (cb) cb();
    });
  },

  onSubject: function (e) { this.setData({ subjectIndex: Number(ds(e, 'idx')) }); this.load(); },
  onStatus: function (e) { this.setData({ statusIndex: Number(ds(e, 'idx')) }); this.load(); },
  onSearch: function (e) {
    // 小程序 input 事件带 e.detail.value；H5 端部分编译形态下是原生 e.target.value
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ keyword: v });
  },
  doSearch: function () {
    this.load();
    if (this.keyword) util.toast('正在搜索：' + this.keyword);
  },

  loadPapers: function () {
    const that = this;
    api.get('/papers', { user_id: 1 }).then(function (list) {
      const opts = ['全部来源'];
      const map = {};
      (list || []).forEach(function (p) {
        const label = p.label + '（' + p.count + ' 题）';
        opts.push(label);
        map[label] = p.id;
      });
      that.setData({ sourceOptions: opts, paperByLabel: map });
    }).catch(function () { /* 接口失败时保留兜底选项 */ });
  },

  openFilter: function (e) {
    const type = ds(e, 'type');
    const f = FILTERS[type];
    const opts = type === 'source' ? this.sourceOptions : f.options;
    this.setData({ sheetShow: true, sheetType: type, sheetTitle: f.title, sheetOptions: opts });
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  previewImg: function (e) {
    const url = ds(e, 'src');
    if (url) uni.previewImage({ urls: [url], current: url });
  },

  onFilterOption: function (e) {
    const v = ds(e, 'value');
    const type = this.sheetType;
    const state = Object.assign({}, this.filterState);
    const labels = Object.assign({}, this.filterLabels);
    if (type === 'kp') {
      labels.kp = v === '全部知识点' ? '知识点' : util.cut(v, 6);
      state.kp = v;
      state.kpId = KP_ID_BY_LABEL[v] || 0;
    } else if (type === 'cause') {
      labels.cause = v === '全部错因' ? '错因' : v;
      state.cause = v;
    } else if (type === 'source') {
      labels.source = v === '全部来源' ? '来源' : util.cut(v, 8);
      state.source = v;
      state.paperId = (this.paperByLabel || {})[v] || 0;
    } else {
      labels.sort = v === '全部时间' ? '时间' : v;
      state.days = v === '近 7 天' ? 7 : v === '近 30 天' ? 30 : v === '本学期' ? 120 : 0;
    }
    this.setData({ sheetShow: false, filterState: state, filterLabels: labels });
    this.load();
    util.toast('已应用：' + v);
  },

  goDetail: function (e) {
    uni.navigateTo({ url: '/pages/detail/detail?id=' + ds(e, 'id') });
  },
  goCamera: function () { uni.navigateTo({ url: '/pages/camera/camera' }); },

  /** 批量选择：勾选若干错题后带 ids 跳到组卷页，可继续增减题目再打印 */
  toggleFilter: function () { this.setData({ filterOpen: !this.filterOpen }); },
  showMore: function () { this.setData({ shown: this.shown + 5 }); },
  toggleSelectMode: function () {
    if (this.selectMode) this.setData({ selectMode: false, selected: {} });
    else this.setData({ selectMode: true });
  },
  onCardTap: function (e) {
    if (!this.selectMode) { this.goDetail(e); return; }
    const id = String(ds(e, 'id'));
    const s = Object.assign({}, this.selected || {});
    if (s[id]) delete s[id]; else s[id] = true;
    this.setData({ selected: s });
  },
  selectAllVisible: function () {
    const s = Object.assign({}, this.selected || {});
    (this.visibleItems || []).forEach(function (m) { s[String(m.id)] = true; });
    this.setData({ selected: s });
  },
  clearSelected: function () { this.setData({ selected: {} }); },
  goExportWithIds: function () {
    const s = this.selected || {};
    const ids = Object.keys(s).filter(function (k) { return !!s[k]; });
    if (!ids.length) { util.toast('请先勾选要打印的错题'); return; }
    uni.navigateTo({ url: '/pages/export/export?ids=' + ids.join(',') });
  },
});
</script>

<style>
.sbtn { border-left: 2rpx solid #101A33; padding-left: 20rpx; font-size: 24rpx; color: #5BF0FF; }
.filter-btn { padding-right: 4rpx; color: #93A9D0; }
.filter-btn.on { color: #5BF0FF; font-weight: 700; }
.more-btn { margin-top: 16rpx; font-weight: 600; }
.filter-row { display: flex; gap: 12rpx; margin-bottom: 20rpx; }
.filter-row .f { flex: 1; background: #101A33; border-radius: 18rpx; padding: 14rpx 4rpx;
                 text-align: center; font-size: 24rpx; color: #93A9D0;
                 box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06);
                 display: flex; align-items: center; justify-content: center; gap: 4rpx; }
.result-line { font-size: 24rpx; color: #64789F; padding: 0 4rpx 12rpx; }
.mcard .grow { flex: 1; min-width: 0; }
.pick-link { color: var(--primary); font-weight: 600; }
.pick-tools { position: sticky; top: 0; z-index: 12; display: flex; align-items: center; gap: 14rpx;
              background: #101A33; border-radius: 18rpx; padding: 14rpx 16rpx; margin-bottom: 16rpx;
              box-shadow: 0 6rpx 20rpx rgba(0,150,255,.10); }
.pick-tools .pt-n { font-size: 24rpx; color: var(--sub); margin-right: auto; white-space: nowrap; }
.pick-tools .n { font-size: 28rpx; font-weight: 700; color: var(--primary); }
.pick-tools .pt { font-size: 24rpx; color: var(--primary); white-space: nowrap; }
.pick-tools .pt.main { background: var(--primary); color: #fff; border-radius: 14rpx; padding: 10rpx 18rpx; font-weight: 600; }
.mcard.pickable { cursor: pointer; }
.mcard.picked { border: 2rpx solid var(--primary); background: #101A33; }
.mcard .pk { flex: 0 0 36rpx; width: 36rpx; height: 36rpx; margin: 18rpx 0 0 4rpx;
             border: 2rpx solid #101A33; border-radius: 10rpx; color: #fff;
             display: flex; align-items: center; justify-content: center; font-size: 24rpx; }
.mcard .pk.on { background: var(--primary); border-color: var(--primary); }
.mthumb-row { display: flex; align-items: center; gap: 12rpx; margin: 10rpx 0 4rpx; }
.mthumb { width: 96rpx; height: 72rpx; border-radius: 10rpx; background: #101A33;
          border: 2rpx solid #101A33; flex: 0 0 96rpx; }
</style>
