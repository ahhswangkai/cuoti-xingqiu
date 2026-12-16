<template>
<view class="uni-root">
  <view class="page-wrap has-tabbar">
    <view class="profile">
      <view class="avatar">
        <view class="mascot sm">
          <view class="sprout"></view><view class="bean"></view>
          <view class="eye l"></view><view class="eye r"></view>
          <view class="blush l"></view><view class="blush r"></view><view class="mouth"></view>
        </view>
      </view>
      <view class="grow">
        <view class="pn">{{me.nickname || nickname}}</view>
        <view class="pd">已加入 {{joinedDays}} 天啦</view>
        <view class="vip">错题星球小主人</view>
      </view>
      <view class="ic ic-right ic-sm"></view>
      <view class="planet small"><view class="p-body"></view><view class="p-ring"></view></view>
    </view>
  
    <view class="m3">
      <view><view class="v">{{me.stats.total_mistakes || 0}}</view><view class="l">累计错题</view></view>
      <view><view class="v">{{me.stats.week_practiced || 0}}</view><view class="l">本周练习</view></view>
      <view><view class="v">{{me.stats.mastered || 0}}</view><view class="l">已掌握</view></view>
    </view>
  
    <view class="card">
      <view class="row between">
        <text class="small bold">AI 帮过你</text>
        <text class="small" style="color:#5BF0FF">{{me.quota_used || 0}} 次</text>
      </view>
      <view class="tiny muted" style="margin-top:12rpx">用来生成你的学习报告和针对性练习</view>
    </view>
  
    <view class="list">
      <view v-for="(item, index) in visibleItems" :key="item.key" class="li" @click="openItem" :data-key="item.key">
        <view class="lic" :style="'background:' + (item.bg)"><view :class="['ic', (item.icon)]"></view></view>
        <view class="lt">{{item.title}}</view>
        <view class="lv">{{item.value}}</view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">选择后进入对应功能</view>
    <view v-for="(item, index) in sheetOptions" :key="item" class="sheet-opt" @click="onOption" :data-value="item">{{item}}</view>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">关闭</view>
  </view>
    <tab-bar :current="3" />
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';
import config from '@/config/index.js';

/**
 * P0：只留核心链路里真实可用的入口。
 * 教材/年级、复习提醒、订阅、帮助反馈、隐私等非核心摆设项全部收起，
 * 避免「点了已保存但业务无处读取」的误导状态。
 */
const ITEMS = [
  { key: 'export', icon: 'ic-download-on', bg: '#101A33', title: '错题本导出 / 打印', value: '可勾选题目',
    options: ['全部错题（含答案）', '未掌握错题（隐藏答案）', '按知识点挑题'] },
  { key: 'report', icon: 'ic-chart-on', bg: '#101A33', title: '学情报告', value: '看看学得怎么样' },
];

/** 显示真实在用的服务地址：H5 同源部署时不能把源码里的小程序绝对地址露给用户 */
function serverDesc() {
  if (config.USE_MOCK) return '无需服务器，数据来自本地演示数据集';
  // #ifdef H5
  if (typeof window !== 'undefined' && window.location && window.location.origin) {
    return window.location.origin + ' · 同源服务端';
  }
  // #endif
  return config.API_BASE_URL;
}

export default createPage({
  data: {
    // stats 预置空对象：接口返回前模板访问 me.stats.xxx 不会抛 TypeError
    me: { stats: {} }, items: ITEMS, joinedDays: 0,
    nickname: config.NICKNAME,
    modeText: config.USE_MOCK ? '离线演示模式' : '已连接服务端',
    modeDesc: serverDesc(),
    apiBase: config.API_BASE_URL,
    sheetShow: false, sheetTitle: '', sheetOptions: [], sheetKey: '',
  },

  computed: {
    // 只展示真实可用的入口，不做折叠的摆设项
    visibleItems: function () { return this.items || ITEMS; },
  },

  onLoad: function () { this.load(); },
  onShow: function () {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 3 });
    }
  },

  load: function () {
    const that = this;
    api.get('/me', { user_id: 1 }).then(function (d) {
      const born = d.created_at ? new Date(String(d.created_at).replace(/-/g, '/')).getTime() : 0;
      const days = born ? Math.max(1, Math.ceil((Date.now() - born) / 86400000)) : 0;
      that.setData({ me: d, joinedDays: days });
    }).catch(function () {});
  },

  openItem: function (e) {
    const key = ds(e, 'key');
    const it = ITEMS.find(function (x) { return x.key === key; });
    if (!it) return;
    if (key === 'report') { this.goReport(); return; }
    this.setData({ sheetShow: true, sheetTitle: it.title, sheetOptions: it.options, sheetKey: key });
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  onOption: function (e) {
    const v = ds(e, 'value');
    const key = this.sheetKey;
    this.setData({ sheetShow: false });
    if (key === 'export') {
      // 导出入口统一进组卷页：先选答案版本，再逐题勾选，也可一键导出全部
      const s = String(v);
      let url = '/pages/export/export?include=' + (s.indexOf('含答案') >= 0 ? '1' : '0');
      if (s.indexOf('未掌握') >= 0) url += '&scope=weak';
      else if (s.indexOf('知识点') >= 0) url += '&picker=kp';
      else url += '&scope=all';
      uni.navigateTo({ url: url });
      return;
    }
  },

  goReport: function () { uni.navigateTo({ url: '/pages/report/report' }); },
});
</script>

<style>
.profile { background: linear-gradient(125deg, #0E2A5E, #2E1258);
           border: 2rpx solid rgba(0,229,255,.32); border-radius: 28rpx 28rpx 28rpx 8rpx;
           padding: 32rpx; color: #fff; display: flex; align-items: center; gap: 24rpx;
           margin-bottom: 24rpx; box-shadow: 0 18rpx 40rpx rgba(0,200,255,.28);
           position: relative; overflow: hidden; }
.profile::after { content: ''; position: absolute; right: -60rpx; top: -90rpx;
                  width: 240rpx; height: 240rpx; border-radius: 50%; background: rgba(255,255,255,.12); }
.profile .avatar, .profile .grow { position: relative; z-index: 1; }
.profile .planet { right: 62rpx; top: 18rpx; }
.avatar { width: 112rpx; height: 112rpx; border-radius: 50%;
          background: rgba(255,255,255,.30); border: 5rpx solid rgba(255,255,255,.75);
          display: flex; align-items: center; justify-content: center;
          flex: 0 0 112rpx; overflow: visible; }
.pn { font-size: 32rpx; font-weight: 700; }
.pd { font-size: 24rpx; opacity: .88; margin-top: 4rpx; }
.vip { font-size: 24rpx; background: rgba(255,255,255,.2); padding: 4rpx 14rpx;
       border-radius: 40rpx; display: inline-block; margin-top: 10rpx; }
.m3 { display: flex; background: #101A33; border-radius: 32rpx; padding: 26rpx 0;
      border: 2rpx solid #2A1028; margin-bottom: 24rpx; box-shadow: 0 10rpx 30rpx rgba(0,150,255,.10); }
.m3 view { flex: 1; text-align: center; border-right: 2rpx solid #101A33; }
.m3 view:last-child { border: 0; }
.m3 .v { font-size: 34rpx; font-weight: 700; }
.m3 .l { font-size: 24rpx; color: #93A9D0; }
.mode-card { background: #101A33; border-radius: 24rpx; padding: 24rpx;
             margin-bottom: 24rpx; box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); }
.mode-dot { width: 20rpx; height: 20rpx; border-radius: 50%; flex: 0 0 20rpx; }
.list { background: #101A33; border-radius: 32rpx; overflow: hidden;
        border: 2rpx solid #2A1028; box-shadow: 0 10rpx 30rpx rgba(0,150,255,.10); }
.li { display: flex; align-items: center; gap: 22rpx; padding: 26rpx 24rpx;
      border-bottom: 2rpx solid #101A33; }
.li:last-child { border: 0; }
.li .lic { width: 60rpx; height: 60rpx; border-radius: 20rpx; flex: 0 0 60rpx;
           display: flex; align-items: center; justify-content: center; }
.li .lt { flex: 1; font-size: 26rpx; }
.li .lv { font-size: 24rpx; color: #93A9D0; max-width: 220rpx; text-align: right; }
.li.more { justify-content: center; background: #101A33; }
.li.more .lt { flex: 0 0 auto; color: #93A9D0; font-size: 25rpx; }
</style>
