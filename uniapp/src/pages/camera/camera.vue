<template>
  <view class="cam-page">
    <!-- #ifdef MP-WEIXIN -->
    <camera v-if="cameraReady" device-position="back" :flash="flash" @error="onCameraError" class="cam-layer"></camera>
    <view v-else class="cam-placeholder">
      <view class="ic ic-image ic-lg"></view>
      <text>相机不可用，请点「相册」或用真机预览</text>
    </view>
    <!-- #endif -->

    <view class="cam-top">
      <view class="ct-l" @click="close"><view class="ic ic-close"></view></view>
      <text class="ct-title">拍照录入错题</text>
      <view class="ct-l" @click="toggleFlash"><view class="ic ic-flash"></view><text class="ct-txt">{{ flash === 'off' ? '闪光灯' : '已开启' }}</text></view>
    </view>
    <view class="cam-tip">{{ platformTip }}</view>

    <!-- #ifdef MP-WEIXIN -->
    <view :class="['cam-frame', (pending.length ? 'compact' : '')]">
      <view class="corner c1"></view><view class="corner c2"></view><view class="corner c3"></view><view class="corner c4"></view>
      <view class="paper">
        <view class="pt">高二年级 12 月月考 · 数学</view>
        <view class="pl"></view><view class="pl s"></view><view class="pl m"></view>
        <view class="pq">11. 已知函数 f(x) 的解析式…</view>
        <view class="pl m"></view><view class="pl xs"></view>
        <view class="paper-block"><view class="badge">识别中 · 第12题</view>
          <view class="bl"></view><view class="bl short"></view><view class="bl xshort"></view></view>
        <view class="pq">13. 如图，在 △ABC 中…</view>
        <view class="pl"></view><view class="pl s"></view>
      </view>
    </view>
    <!-- #endif -->
    <!-- #ifdef H5 -->
    <view :class="['h5-stage', (pending.length ? 'compact' : '')]" @click="chooseFromAlbum">
      <view class="h5-box">
        <view class="ic ic-image ic-lg"></view>
        <text class="h5-title">点这里从相册选试卷图片</text>
        <text class="h5-sub">{{ pending.length ? '已选 ' + pending.length + ' 页 · 可点这里继续加图，点缩略图裁出题图' : '从相册选已有的试卷照片；现场拍照点下方「拍照」' }}</text>
      </view>
    </view>
    <!-- #endif -->

    <!-- 已拍摄待识别队列：拍完不上传，先确认照片、裁出题目、可删可加拍 -->
    <view v-if="pending.length" class="pending-bar">
      <view class="pb-head">
        <text class="pb-title">已拍摄 {{ pending.length }} 页 · 点缩略图裁剪题目</text>
        <text class="pb-clear" @click="clearPending">清空重拍</text>
      </view>
      <scroll-view scroll-x class="pb-scroll">
        <view class="pb-row">
          <view v-for="(p, i) in pending" :key="p.id" class="pb-item">
            <image class="pb-thumb" :src="p.preview" mode="aspectFill"
                   @click="openSelect" :data-idx="i" />
            <text class="pb-no">{{ i + 1 }}</text>
            <view class="pb-del" @click.stop="removePending" :data-idx="i">×</view>
            <view v-if="p.boxes && p.boxes.length" class="pb-badge">裁 {{ p.boxes.length }} 块</view>
            <view class="pb-ops">
              <text class="pb-op main" @click.stop="openSelect" :data-idx="i">裁剪</text>
              <text class="pb-op" @click.stop="previewPending" :data-idx="i">放大</text>
            </view>
          </view>
          <view v-if="pending.length < 5" class="pb-add" @click="addMore">
            <text class="pa-plus">＋</text>
            <text class="pa-txt">{{ isH5 ? '继续加图' : '加拍下一页' }}</text>
          </view>
        </view>
      </scroll-view>
    </view>

    <!-- 只有两个模式 tab：它们影响识别方式，不承担选图动作 -->
    <view class="cam-modes">
      <template v-for="(item, index) in modes" :key="item">
        <text :class="['mode-tab', (modeIndex === index ? 'on' : '')]" @click="switchMode" :data-idx="index">{{ item }}</text>
      </template>
    </view>

    <!-- #ifdef MP-WEIXIN -->
    <!-- 小程序端没有 H5 那个虚线框，这里就是唯一的相册入口 -->
    <view class="cam-bottom mp">
      <view class="cam-album" @click="chooseFromAlbum"><view class="ic ic-image"></view><text>相册</text></view>
      <view class="shutter" @click="takePhoto"><view class="shutter-inner"></view></view>
      <view class="cam-album ghost"></view>
    </view>
    <!-- #endif -->
    <!-- #ifdef H5 -->
    <!-- H5 唯一相册入口是上方虚线框，这里只放拍照 -->
    <view class="cam-bottom">
      <view class="shutter" @click="takePhoto"><view class="shutter-inner"></view></view>
      <text class="shutter-label">拍照</text>
    </view>
    <!-- #endif -->

    <view class="cam-actions">
      <!-- 未裁剪时的显式入口：点「去裁剪」把题目框出来，只上传裁出的小图 -->
      <view v-if="pending.length && !selBoxCount" class="select-cta" @click="openSelectFirst">
        <text class="sc-ic">▣</text>
        <text class="sc-txt">裁出题目 · 只上传裁剪图（不裁则整页自动识别）</text>
        <text class="sc-go">去裁剪</text>
      </view>
      <!-- 有图才出现「开始识别」，无图时不存在点了没反应的按钮 -->
      <view v-if="pending.length" :class="['start-btn', (uploading ? 'busy' : '')]"
            @click="startRecognize">
        <text>{{ startLabel }}</text>
      </view>
      <view v-else class="start-tip">选好图片后，这里会出现「开始识别」</view>
      <view class="cam-hint">一框 = 一张题目小图 · 裁剪后只传裁剪图 · 不裁剪则整卷自动切题 · 最多 5 页 / 12 题</view>
    </view>

    <!-- 裁剪浮层：在预览图上拖拽框出题目，提交时只上传裁出的小图 -->
    <view v-if="selectShow" class="sel-mask">
      <view class="sel-panel">
        <view class="sel-top">
          <text class="st-side" @click="toggleSelMore">{{ selMore ? '收起' : '更多' }}</text>
          <text class="st-title">框住题目 · 第 {{ selPage + 1 }}/{{ pending.length }} 页</text>
          <text class="st-done" @click="finishSelect">完成</text>
        </view>
        <view class="sel-tip">在题目上拖一个框，框住几道就识别几道</view>
        <view class="sel-stage">
          <image class="sel-img" :src="selImg" mode="aspectFit" />
          <view class="sel-overlay" :style="overlayStyle"
                @touchstart="onTouchStart" @touchmove.stop.prevent="onTouchMove" @touchend="onTouchEnd">
            <view v-for="(b, bi) in curBoxes" :key="b.id"
                  :class="['sel-box', (isActive(b.id) ? 'active' : '')]"
                  :style="boxStyle(b)"
                  @touchstart.stop="noop" @click.stop="toggleBox(b)">
              <text class="sb-no">{{ boxLabel(b) }}</text>
              <view class="sb-del" @click.stop="removeBox(b)">×</view>
            </view>
            <view v-if="drag" class="sel-box drawing" :style="boxStyle(drag)"></view>
          </view>
        </view>
        <view class="sel-pager">
          <text :class="['sp-btn', (selPage <= 0 ? 'off' : '')]" @click="goSelPage" data-step="-1">上一页</text>
          <text class="sp-info">已裁 {{ selBoxCount }} 块 · 合并后 {{ selQuestionCount }} 道题</text>
          <text :class="['sp-btn', (selPage >= pending.length - 1 ? 'off' : '')]" @click="goSelPage" data-step="1">下一页</text>
        </view>
        <view v-if="selMore" class="sel-tools">
          <text @click="undoBox">撤销</text>
          <text @click="clearBoxes">清空本页</text>
          <text @click="removeActive">删除选中</text>
          <text :class="activeBoxIds.length >= 2 ? '' : 'off'" @click="mergeActive">合并为一题</text>
          <text @click="clearAllBoxes">清空全部</text>
        </view>
        <view class="sel-foot">框好后点「完成」，再点「开始识别」</view>
      </view>
    </view>
    <!-- 小程序端裁剪用的离屏画布（H5 用内存 Canvas，无需 DOM） -->
    <!-- #ifdef MP-WEIXIN -->
    <canvas canvas-id="cropCanvas" :style="cropCanvasStyle" class="crop-canvas"></canvas>
    <!-- #endif -->
  </view>
</template>

<script>
/**
 * 拍照录入页 —— 唯一手工维护的双端差异页
 *   MP-WEIXIN : <camera> 实时取景 + media.takePhoto()
 *   H5        : 无实时取景，media.chooseImages() 调系统相机/相册（File 对象）
 *
 * 交互：拍完 / 选完**不立即上传**，先进入 pending 待识别队列。
 * 点缩略图进入裁剪浮层，在图上拖拽画框，一框 = 裁出一道题的小图；
 * 可跨页选中多个框「合并为一题」（服务端把多张小图拼成一道）。
 * 全部确认后点「开始识别」：**只上传裁出的小图**，整页原图不上传，
 * 服务端一图一题 OCR；没裁剪则仍走原来的整卷自动切题（含跨页合并）。
 */
import api from '@/utils/request.js';
import util from '@/utils/util.js';
import { ds } from '@/utils/page.js';
import { chooseImages, takePhoto, ensureCameraAuth } from '@/utils/media.js';
import { cropAll } from '@/utils/crop.js';

const MAX_PAGES = 5;
const MAX_CROPS = 12;      // 一次最多裁 12 道题（视觉接口与体验上限）
const MIN_BOX = 30;        // 归一化 0~1000 下的最小框宽/高，过滤误触

/** H5 的 path 是 File 对象，不能直接给 <image src>；生成 blob URL 供本地预览 */
function toPreviewUrl(path) {
  // #ifdef H5
  if (typeof File !== 'undefined' && path instanceof File
      && typeof URL !== 'undefined' && URL.createObjectURL) {
    try { return URL.createObjectURL(path); } catch (e) { /* 降级用原值 */ }
  }
  // #endif
  return path || '';
}

/** 删除 / 清空 / 提交后释放 blob URL，避免内存泄漏 */
function revokePreview(item) {
  // #ifdef H5
  if (item && typeof item.preview === 'string' && item.preview.indexOf('blob:') === 0) {
    try { URL.revokeObjectURL(item.preview); } catch (e) { /* 忽略 */ }
  }
  // #endif
}

/** 把框的四个角整理成左上 / 右下，便于渲染与上传 */
function normBox(b) {
  return {
    id: b.id, group: b.group || 0,
    x1: Math.max(0, Math.min(1000, Math.round(Math.min(b.x1, b.x2)))),
    y1: Math.max(0, Math.min(1000, Math.round(Math.min(b.y1, b.y2)))),
    x2: Math.max(0, Math.min(1000, Math.round(Math.max(b.x1, b.x2)))),
    y2: Math.max(0, Math.min(1000, Math.round(Math.max(b.y1, b.y2)))),
  };
}

export default {
  data() {
    return {
      cameraReady: true,
      flash: 'off',
      modes: ['整卷扫描', '单题拍摄'],
      modeIndex: 0,
      uploading: false,
      platformTip: '',
      pending: [],          // [{ id, path, name, preview, boxes: [] }]
      // 裁剪浮层状态
      selectShow: false,
      selMore: false,       // 裁剪浮层的高级操作默认收起
      selPage: 0,
      selImg: '',
      imgW: 0, imgH: 0,
      stageRect: {},        // { left, top, width, height } 视口像素
      drag: null,
      activeBoxIds: [],
      nextGroup: 1000,
      isH5: false,          // H5 端用 Pointer 事件（鼠标 + 触摸都能画框）
      ptrHandle: null,      // H5 Pointer 监听句柄
      cropSize: { w: 1, h: 1 },   // 小程序裁剪画布尺寸（随每块动态变化）
    };
  },
  computed: {
    cropCanvasStyle() {
      return 'width:' + this.cropSize.w + 'px;height:' + this.cropSize.h + 'px;';
    },
    curBoxes() {
      const p = this.pending[this.selPage];
      return (p && p.boxes) || [];
    },
    selBoxCount() {
      return this.pending.reduce((n, p) => n + ((p.boxes || []).length), 0);
    },
    selQuestionCount() {
      let n = 0;
      const seen = {};
      this.pending.forEach((p) => (p.boxes || []).forEach((b) => {
        if (b.group > 0) {
          if (!seen[b.group]) { seen[b.group] = 1; n += 1; }
        } else { n += 1; }
      }));
      return n;
    },
    /** 框序号：合并组显示同一个题号 */
    boxNoMap() {
      const map = {};
      const groupNo = {};
      let no = 0;
      this.pending.forEach((p) => (p.boxes || []).forEach((b) => {
        if (b.group > 0) {
          if (!groupNo[b.group]) { no += 1; groupNo[b.group] = no; }
          map[b.id] = groupNo[b.group];
        } else { no += 1; map[b.id] = no; }
      }));
      return map;
    },
    /** 覆盖层精确盖在 aspectFit 后的图片显示矩形上，坐标才不会因留白偏移 */
    overlayStyle() {
      const r = this.dispRect();
      if (!r) return 'left:0;top:0;width:100%;height:100%;';
      return 'left:' + r.ox + 'px;top:' + r.oy + 'px;width:' + r.w + 'px;height:' + r.h + 'px;';
    },
    startLabel() {
      if (this.uploading) return '正在上传并识别…';
      if (this.selQuestionCount) {
        return '开始识别（' + this.selQuestionCount + ' 道题 · 仅传裁剪图）';
      }
      return '开始识别（' + this.pending.length + ' 页整卷 · 自动切题）';
    },
  },
  onLoad() {
    // #ifdef MP-WEIXIN
    this.platformTip = '请对准试卷，保持光线充足 · 拍完可裁出多道题';
    ensureCameraAuth();
    // #endif
    // #ifdef H5
    this.platformTip = '点上方虚线框从相册选图 · 点下方「拍照」现场拍摄';
    this.cameraReady = false;
    this.isH5 = true;
    // #endif
  },
  onUnload() { this.unbindPointer(); },
  methods: {
    onCameraError() { this.cameraReady = false; },
    toggleFlash() { this.flash = this.flash === 'off' ? 'on' : 'off'; },
    /** 两个模式 tab 必须真的改变行为，并明确告诉用户变成了什么 */
    switchMode(e) {
      const idx = Number(ds(e, 'idx'));
      this.modeIndex = idx;
      util.toast(idx === 1
        ? '单题拍摄：拍完自动进入裁剪，框出一道题'
        : '整卷扫描：可连拍多页，整页自动切题');
    },
    close() {
      // 相机页是自定义导航的临时页：直接回首页，避免深链无历史栈时静默无响应，
      // 也避免浏览器历史里还有别的页面时 navigateBack 退到无关页面
      uni.reLaunch({ url: '/pages/index/index' });
    },
    noop() {},

    /** 快门：只把照片放进待识别队列，不上传；单题模式下直接引导裁剪 */
    takePhoto() {
      if (this.uploading) return;
      const self = this;
      const single = this.modeIndex === 1;
      takePhoto().then((list) => {
        self.addPages(list);
        if (single && list && list.length) {
          self.$nextTick(function () { self.openSelect(self.pending.length - 1); });
        }
      }).catch(() => util.toast('拍摄失败，请重试或点「相册导入」'));
    },

    /**
     * 相册导入：唯一且真实的「从相册选已有照片」入口。
     * 明确传 'album'，绝不调起相机；选多张也只是追加到队列，不上传。
     */
    chooseFromAlbum() {
      if (this.uploading) return;
      if (this.pending.length >= MAX_PAGES) { util.toast('最多 5 页，请先删除不需要的页'); return; }
      const self = this;
      const single = this.modeIndex === 1;
      chooseImages(MAX_PAGES - this.pending.length, 'album').then((list) => {
        self.addPages(list);
        if (single && list && list.length) {
          self.$nextTick(function () { self.openSelect(self.pending.length - 1); });
        }
      }).catch(() => {});
    },

    /** 队列里的「加拍下一页」：MP 走实时相机，H5 一次可再选多张 */
    addMore() {
      if (this.uploading) return;
      if (this.pending.length >= MAX_PAGES) { util.toast('最多 5 页'); return; }
      const self = this;
      // #ifdef MP-WEIXIN
      takePhoto().then((list) => self.addPages(list)).catch(() => util.toast('拍摄失败'));
      // #endif
      // #ifdef H5
      chooseImages(MAX_PAGES - this.pending.length, 'album')
        .then((list) => self.addPages(list)).catch(() => {});
      // #endif
    },

    /** 追加拍摄结果；超过 5 页只取前几张并提示 */
    addPages(list) {
      const incoming = list || [];
      const room = MAX_PAGES - this.pending.length;
      if (room <= 0) { util.toast('最多 5 页，请先删除不需要的页'); return; }
      const picked = incoming.slice(0, room);
      if (!picked.length) { util.toast('未获取到图片'); return; }
      const added = picked.map((f, i) => ({
        id: Date.now() + '_' + i + '_' + Math.random().toString(36).slice(2, 6),
        path: f.path,
        name: f.name || 'paper.jpg',
        preview: toPreviewUrl(f.path),
        boxes: [],
      }));
      this.pending = this.pending.concat(added);
      util.toast(incoming.length > room
        ? '最多 5 页，已添加前 ' + room + ' 张'
        : '已添加 ' + added.length + ' 页，共 ' + this.pending.length + ' 页');
    },

    removePending(e) {
      const i = Number(ds(e, 'idx'));
      if (i < 0 || i >= this.pending.length) return;
      revokePreview(this.pending[i]);
      this.pending = this.pending.filter((_, k) => k !== i);
      this.activeBoxIds = [];
    },

    clearPending() {
      this.pending.forEach(revokePreview);
      this.pending = [];
      this.activeBoxIds = [];
      this.selectShow = false;
    },

    previewPending(e) {
      const i = Number(ds(e, 'idx'));
      const urls = this.pending.map((p) => p.preview);
      if (urls[i]) uni.previewImage({ urls: urls, current: urls[i] });
    },

    // ------------------------------------------------------------ 裁剪浮层
    openSelect(e) {
      if (this.uploading) return;
      const i = typeof e === 'number' ? e : Number(ds(e, 'idx'));
      if (!(i >= 0) || i >= this.pending.length) return;
      this.selPage = i;
      this.activeBoxIds = [];
      this.drag = null;
      this.selMore = false;
      this.selectShow = true;
      const self = this;
      this.$nextTick(function () {
        self.loadSelImage();
        self.bindPointer();
      });
    },

    finishSelect() {
      this.selectShow = false;
      this.drag = null;
      this.activeBoxIds = [];
      this.unbindPointer();
      util.toast(this.selQuestionCount
        ? '已裁出 ' + this.selQuestionCount + ' 道题，点「开始识别」只上传裁剪图'
        : '未裁剪，将上传整页图自动切题');
    },

    /** 底部引导按钮：直接打开第 1 页的裁剪浮层 */
    openSelectFirst() { this.openSelect(0); },
    toggleSelMore() { this.selMore = !this.selMore; },

    /** 读取当前页图片真实尺寸，并测量舞台；两者决定 aspectFit 显示矩形 */
    loadSelImage() {
      const p = this.pending[this.selPage];
      if (!p) return;
      const self = this;
      this.selImg = p.preview;
      this.imgW = 0;
      this.imgH = 0;
      // #ifdef H5
      const im = new Image();
      im.onload = function () { self.imgW = im.naturalWidth; self.imgH = im.naturalHeight; };
      im.onerror = function () { self.imgW = 0; self.imgH = 0; };
      im.src = p.preview;
      // #endif
      // #ifdef MP-WEIXIN
      uni.getImageInfo({
        src: p.preview,
        success: function (r) { self.imgW = r.width; self.imgH = r.height; },
        fail: function () { self.imgW = 0; self.imgH = 0; },
      });
      // #endif
      this.measureStage();
    },

    measureStage() {
      const self = this;
      // #ifdef H5
      try {
        const el = document.querySelector('.sel-stage');
        if (el) {
          const r = el.getBoundingClientRect();
          self.stageRect = { left: r.left, top: r.top, width: r.width, height: r.height };
        }
      } catch (e) { /* 忽略，后续 touch 会用兜底 */ }
      // #endif
      // #ifdef MP-WEIXIN
      uni.createSelectorQuery().in(self).select('.sel-stage').boundingClientRect(function (r) {
        if (r) self.stageRect = { left: r.left, top: r.top, width: r.width, height: r.height };
      }).exec();
      // #endif
    },

    /** aspectFit（等比居中）后的图片显示矩形，返回视口坐标 + 相对舞台偏移 */
    dispRect() {
      const r = this.stageRect;
      if (!r || !r.width || !this.imgW || !this.imgH) return null;
      const s = Math.min(r.width / this.imgW, r.height / this.imgH);
      const w = this.imgW * s;
      const h = this.imgH * s;
      const ox = (r.width - w) / 2;
      const oy = (r.height - h) / 2;
      return { x: r.left + ox, y: r.top + oy, w: w, h: h, ox: ox, oy: oy };
    },

    /** 触点 / 鼠标点 → 相对原图的 0~1000 归一化坐标 */
    pointOf(e) {
      const r = this.dispRect();
      if (!r || !e) return null;
      let cx;
      let cy;
      const t = (e.touches && e.touches[0]) || (e.changedTouches && e.changedTouches[0]);
      if (t) {
        cx = typeof t.clientX === 'number' ? t.clientX : t.pageX;
        cy = typeof t.clientY === 'number' ? t.clientY : t.pageY;
      } else if (typeof e.clientX === 'number') {
        cx = e.clientX;      // H5 Pointer / Mouse 事件
        cy = e.clientY;
      } else {
        return null;
      }
      if (typeof cx !== 'number' || typeof cy !== 'number') return null;
      const clamp = (v) => Math.max(0, Math.min(1000, v));
      return { x: clamp((cx - r.x) / r.w * 1000), y: clamp((cy - r.y) / r.h * 1000) };
    },

    onTouchStart(e) {
      if (this.isH5) return;   // H5 统一走 Pointer，避免触摸屏重复触发
      const p = this.pointOf(e);
      if (!p) return;
      // 不在 start 时清空选中：用户常「第 1 页选中 → 切页再画框 → 合并」，
      // 画框清掉选中会让跨页合并永远凑不齐 2 个框。
      this.drag = { x1: p.x, y1: p.y, x2: p.x, y2: p.y };
    },

    onTouchMove(e) {
      if (this.isH5 || !this.drag) return;
      const p = this.pointOf(e);
      if (!p) return;
      this.drag = Object.assign({}, this.drag, { x2: p.x, y2: p.y });
    },

    onTouchEnd(e) {
      if (this.isH5) return;
      this.commitDrag();
    },

    // ------------------------------------------------------------ H5 Pointer
    /** H5 端鼠标与触摸统一用 Pointer：桌面浏览器之前只有 touch 事件，鼠标怎么拖都画不出框 */
    bindPointer() {
      // #ifdef H5
      const self = this;
      this.unbindPointer();
      const el = document.querySelector('.sel-overlay');
      if (!el) return;
      const move = function (ev) { ev.preventDefault(); self.onPointerMove(ev); };
      const up = function () { self.commitDrag(); self.detachPointerMove(); };
      const down = function (ev) {
        if (ev.button !== undefined && ev.button !== 0) return;
        const t = ev.target;
        if (t && t.closest && t.closest('.sel-box')) return;  // 点框交给 click 选中 / 删除
        ev.preventDefault();
        self.onPointerDown(ev);
        window.addEventListener('pointermove', move, { passive: false });
        window.addEventListener('pointerup', up);
        window.addEventListener('pointercancel', up);
      };
      this.ptrHandle = { el: el, down: down, move: move, up: up };
      el.addEventListener('pointerdown', down);
      // #endif
    },

    detachPointerMove() {
      // #ifdef H5
      const h = this.ptrHandle;
      if (!h) return;
      window.removeEventListener('pointermove', h.move);
      window.removeEventListener('pointerup', h.up);
      window.removeEventListener('pointercancel', h.up);
      // #endif
    },

    unbindPointer() {
      // #ifdef H5
      this.detachPointerMove();
      const h = this.ptrHandle;
      if (h && h.el) h.el.removeEventListener('pointerdown', h.down);
      this.ptrHandle = null;
      // #endif
    },

    onPointerDown(ev) {
      const p = this.pointOf(ev);
      if (!p) return;
      this.drag = { x1: p.x, y1: p.y, x2: p.x, y2: p.y };
    },

    onPointerMove(ev) {
      if (!this.drag) return;
      const p = this.pointOf(ev);
      if (!p) return;
      this.drag = Object.assign({}, this.drag, { x2: p.x, y2: p.y });
    },

    /** 结束一次拖拽：够大就落框，太小视为点空白并取消选中 */
    commitDrag() {
      const d = this.drag;
      this.drag = null;
      if (!d) return;   // 点框时 touchstart 被拦截，不能顺带清掉跨页选中
      if (Math.abs(d.x2 - d.x1) < MIN_BOX || Math.abs(d.y2 - d.y1) < MIN_BOX) {
        this.activeBoxIds = [];   // 只有点空白（未画出有效框）才取消选中
        return;
      }
      const box = normBox(Object.assign({}, d, {
        id: 'b' + Date.now() + '_' + Math.random().toString(36).slice(2, 6),
        group: 0,
      }));
      const boxes = (this.curBoxes || []).concat([box]);
      this.setPageBoxes(this.selPage, boxes);
    },

    setPageBoxes(i, boxes) {
      this.pending = this.pending.map((p, k) =>
        (k === i ? Object.assign({}, p, { boxes: boxes }) : p));
    },

    boxStyle(b) {
      const n = normBox(b);
      return 'left:' + (n.x1 / 10) + '%;top:' + (n.y1 / 10) + '%;width:'
             + ((n.x2 - n.x1) / 10) + '%;height:' + ((n.y2 - n.y1) / 10) + '%;';
    },
    boxLabel(b) { return this.boxNoMap[b.id] || '·'; },
    isActive(id) { return this.activeBoxIds.indexOf(id) >= 0; },

    toggleBox(b) {
      const i = this.activeBoxIds.indexOf(b.id);
      this.activeBoxIds = i >= 0
        ? this.activeBoxIds.filter((x) => x !== b.id)
        : this.activeBoxIds.concat([b.id]);
    },

    removeBox(b) {
      this.setPageBoxes(this.selPage, this.curBoxes.filter((x) => x.id !== b.id));
      this.activeBoxIds = this.activeBoxIds.filter((x) => x !== b.id);
    },

    undoBox() {
      const boxes = this.curBoxes || [];
      if (!boxes.length) { util.toast('本页还没有裁剪框'); return; }
      this.setPageBoxes(this.selPage, boxes.slice(0, -1));
      util.toast('已撤销最后一个框');
    },

    clearBoxes() {
      if (!(this.curBoxes || []).length) return;
      const ids = this.curBoxes.map((b) => b.id);
      this.setPageBoxes(this.selPage, []);
      this.activeBoxIds = this.activeBoxIds.filter((x) => ids.indexOf(x) < 0);
    },

    clearAllBoxes() {
      this.pending = this.pending.map((p) => Object.assign({}, p, { boxes: [] }));
      this.activeBoxIds = [];
      this.drag = null;
      util.toast('已清空全部裁剪框');
    },

    removeActive() {
      if (!this.activeBoxIds.length) { util.toast('请先点选要删除的框'); return; }
      const ids = this.activeBoxIds;
      this.pending = this.pending.map((p) =>
        Object.assign({}, p, { boxes: (p.boxes || []).filter((b) => ids.indexOf(b.id) < 0) }));
      this.activeBoxIds = [];
    },

    /** 把选中的框（含它们原本所属合并组）合成一道题，可跨页 */
    mergeActive() {
      if (this.activeBoxIds.length < 2) { util.toast('请先点选至少 2 个框再合并'); return; }
      const ids = this.activeBoxIds;
      const groups = {};
      this.pending.forEach((p) => (p.boxes || []).forEach((b) => {
        if (ids.indexOf(b.id) >= 0 && b.group > 0) groups[b.group] = 1;
      }));
      const hit = (b) => ids.indexOf(b.id) >= 0 || (b.group > 0 && groups[b.group]);
      const g = this.nextGroup++;
      this.pending = this.pending.map((p) => Object.assign({}, p, {
        boxes: (p.boxes || []).map((b) => (hit(b) ? Object.assign({}, b, { group: g }) : b)),
      }));
      this.activeBoxIds = [];
      util.toast('已合并为 1 道题，多张裁剪图会拼成一张');
    },

    goSelPage(e) {
      const step = Number(ds(e, 'step'));
      const i = this.selPage + step;
      if (i < 0 || i >= this.pending.length) return;
      this.selPage = i;
      this.drag = null;
      const self = this;
      this.$nextTick(function () { self.loadSelImage(); });
    },

    /**
     * 裁剪模式协议：image_urls 就是裁出的小图列表，整页原图根本不上传。
     * 所以 page_index 表示「第几张裁剪图」，bbox 用全幅（图本身已是题目），
     * group>0 的多张小图由服务端拼成一道题。
     */
    buildCropSelections(crops) {
      return crops.map(function (c, k) {
        return { page_index: k + 1, bbox: [0, 0, 1000, 1000], group: c.group || 0 };
      });
    },

    /** 唯一上传入口：队列确认后才调，按 pending 顺序即页序 */
    startRecognize() {
      if (this.uploading) return;
      if (!this.pending.length) { util.toast('请先拍照或导入试卷图片'); return; }
      if (this.selectShow) { util.toast('请先点「完成」结束裁剪'); return; }
      this.submit(this.pending);
    },

    /**
     * 唯一上传入口，两条路径：
     *   有裁剪框 → 前端先把每框裁成真实小图，**只上传这些小图**，整页原图不传，
     *              服务端一图一题；同 group 的多张小图由服务端拼成一道题；
     *   无裁剪框 → 仍按页上传整卷图，服务端自动切题（含跨页合并）。
     */
    submit(list) {
      const pages = (list || []).slice(0, MAX_PAGES);
      if (!pages.length) { util.toast('未获取到图片'); return; }
      if (this.uploading) return;
      const boxCount = this.selBoxCount;
      if (boxCount > MAX_CROPS) { util.toast('一次最多裁 12 道题，请删掉多余的框'); return; }
      const self = this;
      const hasCrop = boxCount > 0;
      this.uploading = true;
      uni.showLoading({
        title: hasCrop ? '正在裁出 ' + boxCount + ' 张题图…' : '正在上传整卷…',
        mask: true,
      });

      // hasCrop 时 files 是裁剪后的 File / 临时文件，长度 = 框数（不是页数）
      const prepare = hasCrop
        ? cropAll(pages, this, MAX_CROPS).then(function (crops) {
            if (!crops.length) throw new Error('裁剪失败，请重新框选题目');
            return {
              files: crops.map(function (c) { return { path: c.path, name: c.name }; }),
              selections: self.buildCropSelections(crops),
              cropOnly: true,
            };
          })
        : Promise.resolve({ files: pages, selections: [], cropOnly: false });

      prepare.then(function (prep) {
        if (hasCrop) {
          uni.showLoading({ title: '正在上传 ' + prep.files.length + ' 张裁剪图…', mask: true });
        }
        return Promise.all(prep.files.map(function (f) {
          return api.uploadImage(f.path).then(function (up) { return up.url; });
        })).then(function (urls) {
          return api.post('/papers/upload', {
            user_id: 1,
            name: '试卷_' + Date.now() + '_' + self.modes[self.modeIndex]
                  + (prep.cropOnly ? '_裁剪' + urls.length + '题' : '_' + urls.length + '页'),
            exam_type: '月考',
            image_urls: urls,
            selections: prep.selections,
            crop_only: prep.cropOnly,
          }).then(function (p) {
            // 把首图地址带到识别页，AI 等待期间也能点开看原图
            return { paperId: p.paper_id, urls: urls, cropOnly: prep.cropOnly };
          });
        });
      }).then(function (res) {
        uni.hideLoading();
        self.uploading = false;
        pages.forEach(revokePreview);
        self.pending = [];
        self.activeBoxIds = [];
        const first = (res.urls || [])[0] || '';
        uni.navigateTo({ url: '/pages/recognize/recognize?paperId=' + res.paperId
          + (first ? '&img=' + encodeURIComponent(first) : '')
          + (res.cropOnly ? '&crop=1' : '') });
      }).catch(function (e) {
        uni.hideLoading();
        self.uploading = false;
        util.toast((e && e.message) || '上传失败，请检查网络');
      });
    },
  },
};
</script>

<style>
.cam-page { position: relative; width: 100%; min-height: 100vh; background: #0E1016; color: #fff;
            display: flex; flex-direction: column;
            /* 相机页用自定义导航（裁剪浮层要全屏），小程序端给状态栏留位 */
            padding-top: env(safe-area-inset-top); box-sizing: border-box; }
.cam-layer { position: absolute; left: 0; top: 0; width: 100%; height: 100%; }
.cam-placeholder { position: absolute; left: 0; top: 0; width: 100%; height: 100%;
                   background: linear-gradient(160deg, #1B2030, #0E1016);
                   display: flex; flex-direction: column; align-items: center; justify-content: center;
                   gap: 20rpx; color: rgba(255,255,255,.5); font-size: 24rpx; text-align: center; padding: 0 80rpx; }
.cam-placeholder .ic { opacity: .5; }
/* #ifdef H5 */
/* H5 无实时取景：用等高的引导区替换模拟试卷框，保持与 MP 一致的布局节奏 */
.h5-stage { position: relative; margin: 32rpx 40rpx; height: 700rpx; border-radius: 16rpx;
            z-index: 2; display: flex; align-items: center; justify-content: center; }
.h5-stage.compact { height: 380rpx; margin: 20rpx 40rpx; }
.h5-box { display: flex; flex-direction: column; align-items: center; gap: 20rpx;
          width: 100%; padding: 80rpx 30rpx; border: 4rpx dashed rgba(255,208,138,.45);
          border-radius: 28rpx; cursor: pointer; }
.h5-title { font-size: 28rpx; color: #fff; font-weight: 600; }
.h5-sub { font-size: 24rpx; color: rgba(255,255,255,.45); }
/* #endif */

.cam-top { height: 96rpx; display: flex; align-items: center; justify-content: space-between;
           padding: 0 32rpx; position: relative; z-index: 2; }
.ct-l { display: flex; align-items: center; gap: 10rpx; min-width: 140rpx; }
.ct-txt { font-size: 24rpx; opacity: .8; }
.ct-title { font-size: 26rpx; font-weight: 600; }
.cam-tip { text-align: center; color: rgba(255,255,255,.7); font-size: 24rpx; position: relative; z-index: 2; }

.cam-frame { position: relative; margin: 32rpx 40rpx; height: 700rpx; border-radius: 16rpx; z-index: 2; }
.cam-frame.compact { height: 380rpx; margin: 20rpx 40rpx; }
.corner { position: absolute; width: 52rpx; height: 52rpx; border: 5rpx solid #FFD08A; }
.c1 { top: 0; left: 0; border-right: 0; border-bottom: 0; border-radius: 12rpx 0 0 0; }
.c2 { top: 0; right: 0; border-left: 0; border-bottom: 0; border-radius: 0 12rpx 0 0; }
.c3 { bottom: 0; left: 0; border-right: 0; border-top: 0; border-radius: 0 0 0 12rpx; }
.c4 { bottom: 0; right: 0; border-left: 0; border-top: 0; border-radius: 0 0 12rpx 0; }
.paper { position: absolute; inset: 32rpx 24rpx; background: #F7F7F4; border-radius: 6rpx;
         transform: rotate(-1.5deg); padding: 32rpx 28rpx; box-shadow: 0 16rpx 56rpx rgba(0,0,0,.4);
         color: #3A3A3A; overflow: hidden; }
.pt { font-size: 24rpx; text-align: center; font-weight: 700; margin-bottom: 18rpx; letter-spacing: 2rpx; }
.pl { height: 10rpx; background: #D9D9D5; border-radius: 6rpx; margin-bottom: 14rpx; }
.pl.s { width: 72%; } .pl.m { width: 88%; } .pl.xs { width: 45%; }
.pq { margin: 22rpx 0 12rpx; font-size: 24rpx; font-weight: 700; }
.paper-block { background: rgba(214,86,31,.13); border: 3rpx dashed rgba(120,150,255,.9);
               border-radius: 8rpx; padding: 16rpx; margin-top: 16rpx; position: relative; }
.paper-block .badge { position: absolute; top: -18rpx; left: 12rpx; background: #D6561F;
                      color: #fff; font-size: 22rpx; padding: 2rpx 10rpx; border-radius: 6rpx; }
.bl { height: 8rpx; background: #C9CCD6; border-radius: 4rpx; margin-bottom: 10rpx; }
.bl.short { width: 80%; } .bl.xshort { width: 55%; }

/* 已拍摄待识别队列 */
.pending-bar { margin: 4rpx 32rpx 8rpx; padding: 16rpx 18rpx 18rpx; border-radius: 18rpx;
               background: rgba(255,255,255,.08); border: 2rpx solid rgba(255,208,138,.28);
               position: relative; z-index: 3; }
.pb-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14rpx; }
.pb-title { font-size: 24rpx; color: rgba(255,255,255,.85); }
.pb-clear { font-size: 24rpx; color: #FFB4A8; padding: 4rpx 8rpx; }
.pb-scroll { width: 100%; white-space: nowrap; }
.pb-row { display: inline-flex; align-items: center; gap: 16rpx; }
.pb-item { position: relative; width: 116rpx; height: 146rpx; flex: 0 0 116rpx; }
.pb-thumb { width: 116rpx; height: 146rpx; border-radius: 10rpx; background: #2A2F3E;
            border: 2rpx solid rgba(255,255,255,.18); }
.pb-no { position: absolute; left: 6rpx; top: 6rpx; min-width: 30rpx; height: 30rpx;
         border-radius: 15rpx; background: #D6561F; color: #fff; font-size: 24rpx;
         text-align: center; line-height: 30rpx; }
.pb-del { position: absolute; right: -6rpx; top: -8rpx; width: 36rpx; height: 36rpx;
          border-radius: 18rpx; background: rgba(0,0,0,.75); color: #fff; font-size: 26rpx;
          text-align: center; line-height: 34rpx; }
.pb-badge { position: absolute; left: 6rpx; top: 34rpx; padding: 2rpx 8rpx; border-radius: 8rpx;
            background: #FFD08A; color: #241A08; font-size: 22rpx; font-weight: 700; }
.pb-ops { position: absolute; left: 4rpx; right: 4rpx; bottom: 4rpx; display: flex; gap: 4rpx; }
.pb-op { flex: 1; text-align: center; padding: 5rpx 0; border-radius: 8rpx;
         background: rgba(0,0,0,.78); color: #E9ECF5; font-size: 22rpx; line-height: 1.2; }
.pb-op.main { background: #FFD08A; color: #241A08; font-weight: 700; }
.pb-add { width: 116rpx; height: 146rpx; flex: 0 0 116rpx; border-radius: 10rpx;
          border: 3rpx dashed rgba(255,208,138,.55); display: flex; flex-direction: column;
          align-items: center; justify-content: center; gap: 8rpx; color: #FFD08A; }
.pa-plus { font-size: 44rpx; line-height: 44rpx; }
.pa-txt { font-size: 24rpx; }

.cam-modes { display: flex; align-items: center; justify-content: center; gap: 40rpx;
             color: rgba(255,255,255,.6); font-size: 24rpx; padding: 8rpx 0 24rpx;
             position: relative; z-index: 2; }
.cam-modes .mode-tab.on { color: #fff; font-weight: 600; border-bottom: 4rpx solid #FFD08A;
                          padding-bottom: 8rpx; }
/* 唯一拍照入口：白圆快门 + 文字标签，不再放无标签的小图标 */
.cam-bottom { height: 190rpx; display: flex; flex-direction: column; align-items: center;
              justify-content: center; gap: 14rpx; position: relative; z-index: 2; }
.shutter { width: 140rpx; height: 140rpx; border-radius: 50%; background: #fff;
           box-shadow: 0 0 0 10rpx rgba(255,255,255,.22);
           display: flex; align-items: center; justify-content: center; }
.shutter-inner { width: 116rpx; height: 116rpx; border-radius: 50%; background: #fff; }
.shutter-label { font-size: 24rpx; color: rgba(255,255,255,.75); letter-spacing: 2rpx; }
/* 小程序端：相册 + 快门左右对称，相册是唯一选图入口 */
.cam-bottom.mp { flex-direction: row; justify-content: space-between; gap: 0;
                 padding: 0 68rpx; height: 180rpx; }
.cam-album { width: 96rpx; height: 96rpx; border-radius: 50%; background: rgba(255,255,255,.12);
             display: flex; flex-direction: column; align-items: center; justify-content: center;
             gap: 2rpx; font-size: 22rpx; color: rgba(255,255,255,.85); }
.cam-album.ghost { background: transparent; }

.cam-actions { padding: 0 40rpx calc(28rpx + env(safe-area-inset-bottom)); position: relative; z-index: 2; }
.start-btn { height: 96rpx; border-radius: 48rpx; background: #FFD08A; color: #241A08;
             font-size: 30rpx; font-weight: 700; display: flex; align-items: center;
             justify-content: center; }
.start-btn.busy { opacity: .7; }
/* 无图时只给一句占位说明，绝不做成可点按钮（避免第二个相册入口） */
.start-tip { height: 88rpx; display: flex; align-items: center; justify-content: center;
             font-size: 24rpx; color: rgba(255,255,255,.42); }
.select-cta { display: flex; align-items: center; gap: 10rpx; margin-bottom: 14rpx;
              padding: 16rpx 20rpx; border-radius: 16rpx;
              background: rgba(255,208,138,.14); border: 2rpx solid rgba(255,208,138,.45); }
.sc-ic { color: #FFD08A; font-size: 24rpx; }
.sc-txt { flex: 1; color: #FFE6BF; font-size: 24rpx; line-height: 1.4; }
.sc-go { color: #FFD08A; font-size: 24rpx; font-weight: 700; }
.cam-hint { text-align: center; color: rgba(255,255,255,.45); font-size: 24rpx; margin-top: 14rpx; }

/* 裁剪浮层 */
.sel-mask { position: fixed; left: 0; top: 0; right: 0; bottom: 0; z-index: 9999;
            background: #0E1016; color: #fff; }
.sel-panel { display: flex; flex-direction: column; height: 100%; box-sizing: border-box; }
.sel-top { height: 96rpx; flex: 0 0 96rpx; display: flex; align-items: center;
           justify-content: space-between; padding: 0 28rpx; }
.st-side { font-size: 24rpx; color: rgba(255,255,255,.75); min-width: 140rpx; }
.st-done { font-size: 25rpx; font-weight: 700; color: #FFD08A; min-width: 140rpx; text-align: right; }
.st-title { font-size: 26rpx; font-weight: 600; }
.sel-tip { font-size: 24rpx; color: rgba(255,255,255,.62); padding: 0 28rpx 12rpx; line-height: 1.5; }
.sel-stage { position: relative; width: 100%; height: 56vh; flex: 0 0 56vh; background: #171B28; }
.sel-img { position: absolute; left: 0; top: 0; width: 100%; height: 100%; }
.sel-overlay { position: absolute; border: 2rpx solid rgba(255,255,255,.22); box-sizing: border-box;
               touch-action: none; -webkit-user-select: none; user-select: none; cursor: crosshair; }
.sel-box { position: absolute; border: 4rpx solid #FFD08A; border-radius: 8rpx;
           background: rgba(255,208,138,.14); box-sizing: border-box; }
.sel-box.active { border-color: #6E86FF; background: rgba(214,86,31,.25); }
.sel-box.drawing { border-style: dashed; background: rgba(255,208,138,.08); }
.sb-no { position: absolute; left: -4rpx; top: -34rpx; min-width: 34rpx; height: 34rpx;
         border-radius: 17rpx; background: #FFD08A; color: #241A08; font-size: 24rpx;
         font-weight: 700; text-align: center; line-height: 34rpx; }
.sel-box.active .sb-no { background: #6E86FF; color: #fff; }
.sb-del { position: absolute; right: -16rpx; top: -18rpx; width: 36rpx; height: 36rpx;
          border-radius: 18rpx; background: rgba(0,0,0,.8); color: #fff; font-size: 26rpx;
          text-align: center; line-height: 34rpx; }
.sel-pager { display: flex; align-items: center; justify-content: space-between;
             padding: 20rpx 28rpx 8rpx; font-size: 24rpx; }
.sp-btn { color: #FFD08A; min-width: 130rpx; }
.sp-btn.off { color: rgba(255,255,255,.25); }
.sp-info { color: rgba(255,255,255,.75); }
.sel-tools { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 10rpx; padding: 12rpx 28rpx 8rpx; }
.sel-tools text { flex: 1; text-align: center; font-size: 24rpx; padding: 16rpx 0;
                  border-radius: 12rpx; background: rgba(255,255,255,.1); color: #fff; }
.sel-tools text.off { color: rgba(255,255,255,.32); background: rgba(255,255,255,.05); }
.sel-foot { text-align: center; font-size: 24rpx; color: rgba(255,255,255,.4);
            padding: 8rpx 28rpx calc(16rpx + env(safe-area-inset-bottom)); }
.crop-canvas { position: fixed; left: -9999px; top: -9999px; z-index: -1; }
</style>
