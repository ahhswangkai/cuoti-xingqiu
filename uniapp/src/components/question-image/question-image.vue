<template>
  <view v-if="src" class="qimg-wrap">
    <view class="qimg-head">
      <text :class="['qimg-flag', flagClass]">{{ flagText }}</text>
      <text v-if="allPages.length && !isCropOnly && allPages[0] !== url" class="qimg-link" @click.stop="viewPaper">
        {{ allPages.length > 1 ? '查看整卷（' + allPages.length + ' 页）' : '查看整卷' }}
      </text>
    </view>
    <image class="qimg" :src="url" mode="widthFix" @click.stop="preview" />
    <view v-if="tipText" :class="['qimg-tip', (crossPage ? 'cross' : '')]">{{ tipText }}</view>
  </view>
</template>

<script>
/**
 * 题目原图展示：题干里的几何图 / 函数图像 / 电路图 / 表格无法转成文字，
 * 必须把识别阶段裁出的「整题图」原样展示，否则复习时题目不完整。
 *
 * 跨页题（文字在第 1 页、图形或续问在第 2 页）：服务端已从各页裁出该题区域并
 * 竖向拼接成一张长图（image_scope=cross_page），这里照常按单图展示，
 * 同时提供「查看整卷（N 页）」逐页预览全部原图，点题图放大也会带上所有页。
 */
import { fileUrl } from '@/utils/request.js';

function asList(v) {
  if (Array.isArray(v)) return v;
  if (typeof v === 'string' && v.trim()) {
    try {
      const a = JSON.parse(v);
      return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
  }
  return [];
}

export default {
  name: 'question-image',
  props: {
    src: { type: String, default: '' },
    paperSrc: { type: String, default: '' },
    /** 所有页整卷原图：Array 或 JSON 字符串，服务端接口返回数组 */
    paperSrcs: { type: [Array, String], default: () => [] },
    hasFigure: { type: Boolean, default: false },
    scope: { type: String, default: '' },
    crossPage: { type: [Boolean, Number], default: false },
    pageCount: { type: Number, default: 0 },
    regions: { type: [Array, String], default: () => [] },
  },
  computed: {
    url() { return fileUrl(this.src); },
    paperUrl() { return fileUrl(this.paperSrc); },
    allPages() {
      const list = asList(this.paperSrcs).map(fileUrl).filter(Boolean);
      const out = [];
      list.forEach((u) => { if (out.indexOf(u) === -1) out.push(u); });
      if (!out.length && this.paperUrl) out.push(this.paperUrl);
      return out;
    },
    flagClass() { return this.crossPage ? 'cross' : (this.hasFigure ? 'fig' : ''); },
    isCropOnly() { return this.scope === 'crop_only' || this.scope === 'crop_only_multi'; },
    flagText() {
      if (this.scope === 'crop_only_multi') return '合并题 · 已拼接多块裁剪图';
      if (this.scope === 'crop_only') return '裁剪题图 · 仅上传该题区域';
      if (this.scope === 'selection_cross_page') return '圈选合并题 · 已拼接多块原图';
      if (this.scope === 'selection') return '圈选区域 · 已保留题目原图';
      if (this.crossPage) {
        return '跨页题 · 已拼接 ' + (this.pageCount || this.allPages.length || 2) + ' 页原图';
      }
      return this.hasFigure ? '含图形 · 已保留题目原图' : '题目原图';
    },
    tipText() {
      if (this.scope === 'crop_only_multi') return '你裁出的多块小图已拼成一道题；整页原图未上传';
      if (this.scope === 'crop_only') return '这就是你裁出的题目小图，整页原图未上传';
      if (this.scope === 'selection_cross_page') {
        return '你圈选的多个区域已拼成一道题；点「查看整卷」可核对原始页面';
      }
      if (this.scope === 'selection') return '按你圈选的框裁出的题目原图，未做二次切题';
      if (this.scope === 'paper') return '当前为整卷原图（未定位到单题区域）';
      if (this.scope === 'cross_page') {
        return '已把各页的该题区域拼成一张图；点「查看整卷」可逐页核对原始页面';
      }
      if (this.crossPage && this.scope === 'crop') {
        return '跨页题仅裁到部分页，请点「查看整卷」核对另一页';
      }
      return '';
    },
  },
  methods: {
    preview() {
      if (!this.url) return;
      const urls = [this.url];
      // crop_only 只上传了题图，没有整卷图，放大时也只展示这一张
      if (!this.isCropOnly) {
        this.allPages.forEach((u) => { if (urls.indexOf(u) === -1) urls.push(u); });
      }
      uni.previewImage({ urls: urls, current: this.url });
    },
    viewPaper() {
      if (!this.allPages.length) return;
      uni.previewImage({ urls: this.allPages, current: this.allPages[0] });
    },
  },
};
</script>
