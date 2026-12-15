<template>
  <view class="tabbar">
    <template v-for="(item, index) in list" :key="item.path">
      <view class="tab" :class="{ on: selected === index }" :data-tab="item.text" @click="onTap(index)">
        <view class="ic" :class="selected === index ? item.iconOn : item.iconOff"></view>
        <text>{{ item.text }}</text>
      </view>
      <!-- 凸起拍照按钮的占位：不复用 .tab 类，否则会被当成第 5 个可点 Tab -->
      <view v-if="index === 1" class="tab-mid"></view>
    </template>
    <view class="fab" @click="goCamera"><view class="ic ic-camera-white ic-lg"></view></view>
    <view class="fab-label">拍照录题</view>
  </view>
</template>

<script>
/** 双端统一的自定义 TabBar：不用原生 tabBar，避免 H5 / MP 高度与凸起按钮不一致 */
export default {
  name: 'tab-bar',
  props: { current: { type: Number, default: 0 } },
  data() {
    return {
      selected: this.current,
      list: [
        { path: '/pages/index/index', text: '首页', iconOff: 'ic-home', iconOn: 'ic-home-on' },
        { path: '/pages/mistakes/mistakes', text: '错题本', iconOff: 'ic-book', iconOn: 'ic-book-on' },
        { path: '/pages/practice/practice', text: '练习', iconOff: 'ic-dumbbell', iconOn: 'ic-dumbbell-on' },
        { path: '/pages/mine/mine', text: '我的', iconOff: 'ic-user', iconOn: 'ic-user-on' },
      ],
    };
  },
  watch: { current(v) { this.selected = v; } },
  methods: {
    onTap(i) {
      if (i === this.selected) return;
      // 先即时高亮，避免 reLaunch 生效前用户觉得「点了没反应」
      this.selected = i;
      // 不用原生 tabBar，reLaunch 在 H5 / 微信小程序行为一致；
      // H5 hash 路由下 ?sharecode= 位于 hash 之前，reLaunch 不会丢访问凭据。
      uni.reLaunch({ url: this.list[i].path });
    },
    goCamera() { uni.navigateTo({ url: '/pages/camera/camera' }); },
  },
};
</script>
