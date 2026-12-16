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
      <view class="tiny muted" style="margin-top:12rpx">用来生成你的学习报告和复习提醒</view>
    </view>
  
    <view class="list">
      <view v-for="(item, index) in visibleItems" :key="item.key" class="li" @click="openItem" :data-key="item.key">
        <view class="lic" :style="'background:' + (item.bg)"><view :class="['ic', (item.icon)]"></view></view>
        <view class="lt">{{item.title}}</view>
        <view class="lv">{{item.value}}</view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view v-if="showMore" class="li" @click="goReport">
        <view class="lic" style="background:#101A33"><view class="ic ic-chart-on"></view></view>
        <view class="lt">学情报告</view>
        <view class="lv">看看学得怎么样</view>
        <view class="ic ic-right ic-sm"></view>
      </view>
      <view class="li more" @click="toggleMore">
        <text class="lt">{{ showMore ? '收起设置' : '更多设置' }}</text>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">选择后立即生效</view>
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
import auth from '@/utils/auth.js';

const ITEMS = [
  { key: 'subject', icon: 'ic-layers-on', bg: '#101A33', title: '我的学科与教材', value: '6 学科 · 人教版',
    options: ['数学 · 人教A版', '物理 · 人教版', '化学 · 人教版', '语文 · 统编版', '英语 · 外研版', '生物 · 人教版'] },
  { key: 'remind', icon: 'ic-bell-on', bg: '#101A33', title: '复习提醒', value: '每天 19:30',
    options: ['每天 19:30 提醒', '仅工作日提醒', '考试前 7 天加强提醒', '关闭提醒'] },
  { key: 'export', icon: 'ic-download-on', bg: '#101A33', title: '错题本导出 / 打印', value: '可勾选题目',
    advanced: true, options: ['全部错题 PDF（含答案）', '未掌握错题 PDF（隐藏答案）', '按知识点分册导出'] },
  { key: 'plan', icon: 'ic-calendar-on', bg: '#101A33', title: '复习计划设置', value: '1/3/7/15/30 天',
    advanced: true, options: ['标准：1/3/7/15/30 天', '紧凑：1/2/4/7/15 天', '每日最大复习 20 题'] },
  { key: 'privacy', icon: 'ic-shield-on', bg: '#101A33', title: '隐私与数据', value: '原图仅本人可见',
    advanced: true, options: ['试卷原图加密存储', '不对外共享题目数据', '注销并删除全部数据'] },
  { key: 'help', icon: 'ic-bulb-on', bg: '#101A33', title: '帮助与反馈', value: '',
    options: ['拍照识别不准怎么办？', '如何修改知识点标签？', '题库题目来源说明', '提交反馈'] },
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
    me: { stats: {} }, items: ITEMS, joinedDays: 0, showMore: false,
    nickname: config.NICKNAME,
    modeText: config.USE_MOCK ? '离线演示模式' : '已连接服务端',
    modeDesc: serverDesc(),
    apiBase: config.API_BASE_URL,
    sheetShow: false, sheetTitle: '', sheetOptions: [], sheetKey: '',
  },

  computed: {
    // 默认只给小孩看 3 项，家长向的设置收进「更多设置」，一次点击可达
    visibleItems: function () {
      return this.showMore ? this.items : (this.items || []).filter(function (x) { return !x.advanced; });
    },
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
    // 已保存的设置回显到列表，刷新后不丢失
    api.get('/me/settings', { user_id: 1 }).then(function (s) {
      const items = (that.items || []).map(function (x) {
        return s && s[x.key] ? Object.assign({}, x, { value: s[x.key] }) : x;
      });
      that.setData({ items: items });
    }).catch(function () {});
  },

  openItem: function (e) {
    const key = ds(e, 'key');
    const it = ITEMS.find(function (x) { return x.key === key; });
    if (!it) return;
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
    // 其余设置项真实落库（/api/me/settings），并同步更新列表上显示的值
    const items = (this.items || []).map(function (x) {
      return x.key === key ? Object.assign({}, x, { value: v }) : x;
    });
    this.setData({ items: items });
    api.patch('/me/settings', { user_id: 1, key: key || 'common', value: v })
      .then(function () { util.toast('已保存：' + v); })
      .catch(function () { util.toast('已选择：' + v + '（离线未保存）'); });
  },

  subscribe: function () {
    auth.subscribe(function (r) {
      util.toast(r ? '订阅消息设置已提交'
                   : '当前环境不支持微信订阅消息，可在「复习提醒」中设置提醒时间');
    });
  },
  toggleMore: function () { this.setData({ showMore: !this.showMore }); },
  goReport: function () { uni.navigateTo({ url: '/pages/report/report' }); },
  showDeploy: function () {
    uni.showModal({
      title: '服务端连接',
      content: '当前连接：' + serverDesc() + '。AI 识别、归类、题库、复习计划均为真实接口；'
             + '正式上线需在微信公众平台配置 request 合法域名并接入自有备案域名。',
      showCancel: false,
    });
  },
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
