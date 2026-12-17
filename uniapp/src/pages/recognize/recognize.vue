<template>
<view class="uni-root">
  <view class="page-wrap has-floatbar">
    <view :class="['ocr-head', (loading ? 'pending' : '')]">
      <view :class="['ic', (loading ? 'ic-sparkle-on' : (failed ? 'ic-image' : 'ic-check-on'))]"></view>
      <view class="grow">
        <view class="t">{{loading ? 'AI 正在识别，请稍候' : (failed ? '识别没完成，可以重试' : '识别完成，共切分出 ' + cards.length + ' 道错题')}}</view>
        <view class="s">{{loading ? '视觉切题 + 归类打标，通常需 1~2 分钟，请勿关闭页面' : (failed ? (hint || 'AI 通道超时，点「重新识别」再试一次') : (elapsed + ' · ' + (cropOnly ? '按裁剪图录入 ' + selectionCount + ' 道题' : (selectionMode ? '按圈选录入 ' + selectionCount + ' 道题' : '已过滤手写笔迹')) + (crossPageCount && !cropOnly ? ' · 含 ' + crossPageCount + ' 道跨页题' : '') + '，请核对后入库'))}}</view>
      </view>
    </view>
  
    <view class="paper-thumb" @click="previewPaper">
      <image v-if="paperImage" class="ph-img" :src="paperImage" mode="aspectFill" />
      <view v-else class="ph"><view class="ic ic-image"></view></view>
      <view class="grow">
        <view class="small bold">{{paperName}}.jpg</view>
        <view class="tiny muted">{{loading ? '已上传图片 · 点击可查看' : (failed ? '识别未完成，点下方重新识别' : (cropOnly ? '只上传了 ' + (selectionBoxCount || cards.length) + ' 张裁剪图 · 无整卷原图' : (pageCount > 1 ? '共 ' + pageCount + ' 页 · ' : '') + '整卷原图已保留 · 点击逐页查看'))}}</view>
      </view>
      <view class="ic ic-right ic-sm"></view>
    </view>
  
    <view v-if="loading" class="loading">
      <view class="loading-dot"></view>
      <view>{{progressText}} · 已等待 {{waitSec}} 秒</view>
      <view class="pbar wait-bar"><view class="fill" :style="'width:' + progress + '%;background:#00E5FF'"></view></view>
      <view class="loading-sub">第 {{progressStep}}/{{progressTotal}} 步：图片上传 → AI 视觉切题 → 原图整理 → 知识点归类 → 生成卡片</view>
      <view class="loading-sub">通常需 1~2 分钟，完成后这里会列出待确认的题目卡片</view>
    </view>

    <view v-if="!loading && cards.length === 0" class="empty-tip">
      <view class="ic ic-image"></view>
      <view class="et-t">{{failed ? '识别没完成' : '没有识别到错题'}}</view>
      <view class="tiny muted">{{hint || '请确认拍摄的是试卷，且错题处有叉号或红笔批改'}}</view>
      <view class="btn" style="margin-top:28rpx" @click="recognize">重新识别</view>
      <view class="btn ghost" style="margin-top:16rpx" @click="goCamera">返回相机重拍</view>
    </view>
  
    <view v-for="(item, index) in cards" :key="item.ocr_id" :class="['qcard', (item.selected ? 'sel' : ''), (item.needs_review ? 'warn' : '')]">
      <view class="qh" @click="toggleCard" :data-id="item.ocr_id">
        <view class="qno">
          <view :class="['qcheck', (item.selected ? 'on' : '')]"><view v-if="item.selected" class="ic ic-check-on ic-sm"></view></view>
          <text>第 {{item.q_no}} 题</text>
        </view>
        <text :class="['tag', (item.levelTag)]">置信度 {{item.confidence}}</text>
      </view>
  
      <view class="qstem">{{item.stem}}</view>
      <view v-if="item.selection" class="sel-tip-line">{{cropOnly ? '仅上传了你裁出的题目小图 · 一图一题' : '按你圈选的区域裁出题目原图 · 一框一题'}}</view>
      <question-image :src="item.image_url" :paper-src="item.paper_image_url"
                      :paper-srcs="item.paper_image_urls" :has-figure="item.has_figure"
                      :scope="item.image_scope" :cross-page="item.cross_page"
                      :page-count="item.page_count" :regions="item.image_regions" />
      <view class="qans">
        <view class="ab wrong"><view class="lab">我的答案</view>{{item.my_answer || '未作答'}}</view>
        <view class="ab right"><view class="lab">正确答案</view>{{item.right_answer || '待补充'}}</view>
      </view>
  
      <view class="ai-line"><view class="ic ic-sparkle-on ic-sm"></view>AI 自动归类（可修改）</view>
      <view class="tagline">
        <template v-for="(tg, index) in item.tagList" :key="tg.text">
          <text :class="['tag', (tg.cls)]">{{tg.text}}</text>
        </template>
      </view>
      <view v-if="item.needs_review" class="warn-tip">
        <text>置信度偏低或缺正确答案，建议核对后勾选</text>
        <view v-if="!item.right_answer" class="warn-ai" @click="suggestAnswer" :data-id="item.ocr_id">AI 推荐答案</view>
      </view>
  
      <view class="qfoot">
        <view class="qf-b" @click="openSheet" data-type="tag" :data-id="item.ocr_id"><view class="ic ic-edit ic-sm"></view>改标签</view>
        <view class="qf-b" @click="openSheet" data-type="stem" :data-id="item.ocr_id"><view class="ic ic-edit ic-sm"></view>编辑题干</view>
        <view class="qf-b" @click="reshoot" :data-id="item.ocr_id"><view class="ic ic-camera-on ic-sm"></view>补拍/换图</view>
      </view>
    </view>
  </view>
  
  <view v-if="cards.length" class="floatbar">
    <view class="small muted" style="white-space:nowrap">已选 <text style="color:#5BF0FF;font-weight:700">{{selectedCount}}</text> 题</view>
    <view class="btn" @click="confirmIn"><view class="ic ic-check-on ic-sm"></view>确认入库</view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">{{sheetType === 'tag' ? '标签会影响后续推题与复习计划' : 'OCR 有误可手动修正'}}</view>
    <template v-if="sheetType === 'tag'">
      <view v-for="(opt, index) in sheetOptions" :key="opt" :class="['sheet-opt', (editText === opt ? 'on' : '')]" @click="onOptionTap" :data-value="opt">{{opt}}</view>
    </template>
    <template v-else>
      <view class="sheet-label">题干</view>
      <textarea class="edit-area" :value="editText" @input="onEditInput" maxlength="500" auto-height=""></textarea>
      <view class="sheet-label">正确答案（红笔未写答案时在这里补）</view>
      <view v-if="aiSuggested" class="ai-suggest-tip">
        <view class="ic ic-sparkle-on ic-sm"></view>AI 推荐答案 · 建议核对后再保存
        <view class="tiny muted">{{aiReason}}</view>
      </view>
      <textarea class="edit-area edit-area-sm" :value="editAnswer" @input="onEditAnswer" maxlength="200" auto-height="" placeholder="例如 0.46 / ≈0.5"></textarea>
      <view class="btn" style="margin-top:24rpx" @click="confirmEdit">保存并重新归类</view>
    </template>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">取消</view>
  </view>
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api, { fileUrl } from '@/utils/request.js';
import { chooseImages } from '@/utils/media.js';
import util from '@/utils/util.js';

const CAUSES = ['概念不清', '计算失误', '审题偏差', '思路卡壳',
                '知识遗忘', '表达不规范', '时间不够', '完全不会'];

function buildTags(c) {
  const t = c.tags || {};
  const kpNames = (t.kp_paths || []).map(function (k) { return k.name; });
  if (!kpNames.length && t.kp_ids && t.kp_ids.length) kpNames.push('知识点 ' + t.kp_ids[0]);
  const list = [{ text: t.subject_name || '未分类', cls: 'blue' }];
  kpNames.forEach(function (n) { list.push({ text: n, cls: 'purple' }); });
  list.push({ text: t.cause || '待确认', cls: 'red' });
  list.push({ text: t.question_type || '解答', cls: 'amber' });
  list.push({ text: util.stars(t.difficulty), cls: 'gray' });
  return list;
}

function decorate(c) {
  const card = Object.assign({}, c, {
    selected: !!c.default_selected,
    tagList: buildTags(c),
    levelTag: c.level === 'high' ? 'green' : c.level === 'mid' ? 'amber' : 'red',
    kpText: (c.tags && c.tags.kp_paths || []).map(function (k) { return k.name; }).join(' / '),
  });
  return card;
}

export default createPage({
  data: {
    loading: true,
    paperId: 0,
    paperName: '',
    paperImage: '',
    paperUrls: [],
    pageCount: 0,
    crossPageCount: 0,
    selectionMode: false,
    selectionCount: 0,
    selectionBoxCount: 0,
    cropOnly: false,
    elapsed: '识别中',
    hint: '',
    cards: [],
    selectedCount: 0,
    sheetShow: false,
    sheetType: '',
    sheetTitle: '',
    sheetOptions: [],
    activeOcrId: 0,
    editText: '',
    editAnswer: '',
    aiSuggested: false, aiReason: '',
    waitSec: 0,
    progress: 0, progressStep: 0, progressTotal: 5, progressText: '准备中…', failed: false,
  },

  onLoad: function (options) {
    // 上传页把首图地址带过来，AI 等待期间缩略图就能显示真图并可点开
    let img = options.img || '';
    try { img = img ? decodeURIComponent(img) : ''; } catch (e) { img = ''; }
    this.setData({
      paperId: Number(options.paperId || 2),
      paperImage: img ? fileUrl(img) : '',
      paperUrls: img ? [fileUrl(img)] : [],
      cropOnly: options.crop === '1',
    });
    this.recognize();
  },

  onUnload: function () { this.stopWait(); },

  startWait: function () {
    const that = this;
    this.stopWait();
    this._waitTimer = setInterval(function () {
      that.setData({ waitSec: (that.waitSec || 0) + 1 });
    }, 1000);
    // 轮询服务端真实阶段（不是定时动画）：step 由 recognize() 各阶段埋点写入
    this._pollTimer = setInterval(function () { that.pollStatus(); }, 1500);
    this.pollStatus();
  },

  stopWait: function () {
    if (this._waitTimer) { clearInterval(this._waitTimer); this._waitTimer = null; }
    if (this._pollTimer) { clearInterval(this._pollTimer); this._pollTimer = null; }
  },

  pollStatus: function () {
    const that = this;
    api.get('/recognize/status', { paper_id: this.paperId }, { silent: true }).then(function (s) {
      const total = s.total || 5;
      that.setData({
        progress: Math.round((s.step || 0) / total * 100),
        progressStep: s.step || 0, progressTotal: total,
        progressText: s.stage || 'AI 正在识别',
      });
      if (s.failed) {
        that.stopWait();
        that.setData({ loading: false, failed: true,
                       hint: 'AI 通道超时，点「重新识别」再试一次，或返回相机重拍。' });
      }
    }).catch(function () {});
  },

  recognize: function () {
    const that = this;
    this.setData({ loading: true, waitSec: 0, failed: false, progress: 0,
                   progressText: '准备中…', hint: '' });
    this.startWait();
    api.post('/papers/' + this.paperId + '/recognize', { user_id: 1, mode: '整卷扫描' })
      .then(function (d) {
        that.stopWait();
        const cards = (d.cards || []).map(decorate);
        const paperRaw = d.paper_image_url || (cards[0] && cards[0].paper_image_url) || '';
        const urls = (d.paper_image_urls || []).map(fileUrl).filter(Boolean);
        that.setData({
          loading: false, failed: false, progress: 100,
          paperName: d.paper_name || '试卷', cards: cards,
          paperImage: fileUrl(paperRaw),
          paperUrls: urls.length ? urls : (paperRaw ? [fileUrl(paperRaw)] : []),
          pageCount: d.page_count || (d.paper_image_urls || []).length || 1,
          crossPageCount: d.cross_page_count || 0,
          selectionMode: !!d.selection_mode,
          selectionCount: d.selection_count || 0,
          selectionBoxCount: d.selection_box_count || 0,
          cropOnly: !!d.crop_only,
          elapsed: '耗时 ' + (d.elapsed || '—'),
          hint: d.hint || '',
          selectedCount: cards.filter(function (c) { return c.selected; }).length,
        });
      }).catch(function () {
        that.stopWait();
        that.setData({ loading: false, failed: true,
                       hint: '识别失败，点「重新识别」再试一次，或返回相机重拍。' });
        util.toast('识别失败，可点重新识别');
      });
  },

  toggleCard: function (e) {
    const id = Number(ds(e, 'id'));
    const cards = this.cards.map(function (c) {
      return c.ocr_id === id ? Object.assign({}, c, { selected: !c.selected }) : c;
    });
    this.setData({ cards: cards, selectedCount: cards.filter(function (c) { return c.selected; }).length });
  },

  openSheet: function (e) {
    const ds = e.currentTarget.dataset;
    const type = ds.type;
    const id = Number(ds.id);
    const card = this.cards.find(function (c) { return c.ocr_id === id; }) || {};
    if (type === 'tag') {
      this.setData({ sheetShow: true, sheetType: type, activeOcrId: id,
                     sheetTitle: '修改错因标签', sheetOptions: CAUSES,
                     editText: (card.tags && card.tags.cause) || '' });
    } else if (type === 'stem') {
      this.setData({ sheetShow: true, sheetType: type, activeOcrId: id,
                     sheetTitle: '编辑题干 / 补正确答案', sheetOptions: [],
                     editText: card.stem || '', editAnswer: card.right_answer || '',
                     aiSuggested: false, aiReason: '' });
    } else {
      this.reshoot(e);
    }
  },

  closeSheet: function () { this.setData({ sheetShow: false }); },

  previewPaper: function () {
    const urls = this.paperUrls && this.paperUrls.length
      ? this.paperUrls : (this.paperImage ? [this.paperImage] : []);
    if (!urls.length) { util.toast('图片地址尚未就绪，请稍候或重新上传'); return; }
    uni.previewImage({
      urls: urls, current: urls[0],
      fail: function () { util.toast('图片预览失败，请检查网络后重试'); },
    });
  },

  goCamera: function () { uni.reLaunch({ url: '/pages/camera/camera' }); },

  /** AI 裁剪不准或题目图形被切掉时，手动补拍一张单题图替换 */
  reshoot: function (e) {
    const id = Number(ds(e, 'id'));
    const that = this;
    chooseImages(1, 'camera').then(function (files) {
      const f = (files || [])[0];
      if (!f) return Promise.reject(new Error('未选择图片'));
      uni.showLoading({ title: '正在保存题图…', mask: true });
      return api.uploadImage(f.path).then(function (up) {
        return api.patch('/ocr-questions/' + id,
          { image_url: up.url, image_scope: 'manual', has_figure: true, cross_page: false })
          .then(function () { return up.url; });
      });
    }).then(function (url) {
      uni.hideLoading();
      const cards = that.cards.map(function (c) {
        return c.ocr_id === id ? Object.assign({}, c, {
          image_url: url, has_figure: true, image_scope: 'manual', cross_page: false }) : c;
      });
      that.setData({ cards: cards });
      util.toast('题图已更新，整卷原图一并保留');
    }).catch(function () {
      uni.hideLoading();
      util.toast('上传失败，请重试');
    });
  },

  onOptionTap: function (e) {
    const cause = ds(e, 'value');
    const id = this.activeOcrId;
    const that = this;
    api.patch('/ocr-questions/' + id, { cause: cause }).then(function () {}).catch(function () {});
    const cards = this.cards.map(function (c) {
      if (c.ocr_id !== id) return c;
      const tags = Object.assign({}, c.tags, { cause: cause });
      const nc = Object.assign({}, c, { tags: tags });
      nc.tagList = buildTags(nc);
      return nc;
    });
    that.setData({ cards: cards, sheetShow: false, editText: cause });
    util.toast('错因已改为「' + cause + '」');
  },

  onEditInput: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ editText: v });
  },

  onEditAnswer: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ editAnswer: v });
  },

  /** 缺标准答案时让 AI 给一个参考答案：只填进弹层，用户核对/修改并保存后才落库 */
  suggestAnswer: function (e) {
    const id = Number(ds(e, 'id'));
    const card = this.cards.find(function (c) { return c.ocr_id === id; }) || {};
    const that = this;
    uni.showLoading({ title: 'AI 正在想答案…', mask: true });
    api.post('/suggest-answer', { ocr_id: id }).then(function (d) {
      uni.hideLoading();
      if (!d || !d.answer) { util.toast((d && d.reason) || '这题 AI 没把握，建议手动补答案'); return; }
      that.setData({
        sheetShow: true, sheetType: 'stem', activeOcrId: id,
        sheetTitle: '确认 AI 推荐答案', sheetOptions: [],
        editText: card.stem || '', editAnswer: d.answer,
        aiSuggested: true, aiReason: d.reason || 'AI 根据题干给出的参考答案',
      });
      util.toast('AI 给了个参考答案，核对后保存');
    }).catch(function () {
      uni.hideLoading();
      util.toast('AI 暂时没连上，可手动补答案');
    });
  },

  confirmEdit: function () {
    const id = this.activeOcrId;
    const text = this.editText;
    const answer = this.editAnswer || '';
    const that = this;
    // 服务端 patch 同时支持 stem / right_answer，保存后会重新归类
    api.patch('/ocr-questions/' + id, { stem: text, right_answer: answer })
      .then(function () {}).catch(function () {});
    const cards = this.cards.map(function (c) {
      if (c.ocr_id !== id) return c;
      const nc = Object.assign({}, c, { stem: text, right_answer: answer });
      // 补齐正确答案后去掉「缺正确答案」黄条，置信度仍偏低时保留
      if (answer.trim() && c.confidence >= 0.70) nc.needs_review = false;
      return nc;
    });
    that.setData({ cards: cards, sheetShow: false, aiSuggested: false, aiReason: '' });
    util.toast(answer.trim() ? '题干与正确答案已保存，已重新归类' : '题干已修正并重新归类');
  },

  confirmIn: function () {
    const items = this.cards.map(function (c) {
      return { ocr_id: c.ocr_id, selected: c.selected,
               stem: c.stem, my_answer: c.my_answer, right_answer: c.right_answer,
               subject_id: c.tags.subject_id, kp_ids: c.tags.kp_ids,
               cause: c.tags.cause, question_type: c.tags.question_type,
               difficulty: c.tags.difficulty };
    });
    if (!items.some(function (i) { return i.selected; })) { util.toast('请至少勾选一道错题'); return; }
    const that = this;
    uni.showLoading({ title: '正在入库…', mask: true });
    api.post('/mistakes/confirm', { user_id: 1, paper_id: this.paperId, items: items })
      .then(function (d) {
        uni.hideLoading();
        const s = d.summary || {};
        uni.showModal({
          title: '入库完成',
          content: '新建 ' + (s.new || 0) + ' 题，同题合并 ' + (s.deduplicated || 0) +
                   ' 题，跳过 ' + (s.skipped || 0) + ' 题。复习计划已生成。',
          showCancel: false,
          success: function () { uni.reLaunch({ url: '/pages/mistakes/mistakes' }); },
        });
        that.setData({});
      }).catch(function () {
        uni.hideLoading();
        util.toast('入库失败，请重试');
      });
  },
});
</script>

<style>
.ocr-head { display: flex; align-items: center; gap: 16rpx; background: #101A33;
            border: 2rpx solid #101A33; border-radius: 22rpx; padding: 18rpx 22rpx; margin-bottom: 24rpx; }
.ocr-head .t { font-size: 24rpx; font-weight: 600; color: #3DFFB0; }
.ocr-head .s { font-size: 24rpx; color: #3DFFB0; }
.ocr-head.pending { background: #101A33; border-color: #2A1028; }
.ocr-head.pending .t { color: #8B6CFF; }
.ocr-head.pending .s { color: #8B6CFF; }
.loading { text-align: center; padding: 80rpx 24rpx; font-size: 26rpx; color: #5BF0FF; font-weight: 600; }
.loading-dot { width: 32rpx; height: 32rpx; border-radius: 50%; margin: 0 auto 24rpx;
                border: 5rpx solid #2A1028; border-top-color: #5BF0FF; animation: ocrspin .9s linear infinite; }
.loading-sub { font-size: 24rpx; color: #93A9D0; font-weight: 400; margin-top: 14rpx; line-height: 1.6; }
.wait-bar { width: 76%; margin: 22rpx auto 6rpx; height: 12rpx; }
@keyframes ocrspin { to { transform: rotate(360deg); } }
.paper-thumb { display: flex; gap: 18rpx; align-items: center; background: #101A33;
               border-radius: 24rpx; padding: 16rpx; margin-bottom: 24rpx; box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); }
.paper-thumb .ph { width: 88rpx; height: 112rpx; background: #101A33; border-radius: 10rpx;
                   display: flex; align-items: center; justify-content: center; flex: 0 0 88rpx; }
.paper-thumb .ph-img { width: 88rpx; height: 112rpx; border-radius: 10rpx;
                       flex: 0 0 88rpx; background: #101A33; }

.qcard { background: #101A33; border-radius: 28rpx; padding: 24rpx; margin-bottom: 20rpx;
         box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); border: 3rpx solid transparent; }
.qcard.sel { border-color: #1E1740; }
.qcard.warn { border-color: #2A1028; }
.qh { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16rpx; }
.qno { display: flex; align-items: center; gap: 14rpx; font-size: 24rpx; font-weight: 700; }
.qcheck { width: 34rpx; height: 34rpx; border-radius: 10rpx; border: 3rpx solid #101A33;
          display: flex; align-items: center; justify-content: center; }
.qcheck.on { background: #5BF0FF; border-color: #5BF0FF; }
.qcheck .ic { width: 22rpx; height: 22rpx; flex-basis: 22rpx; }
.qstem { font-size: 24rpx; line-height: 1.65; color: #EAF4FF; background: #101A33;
         border-radius: 16rpx; padding: 18rpx; margin-bottom: 16rpx; }
.sel-tip-line { font-size: 24rpx; color: #B6A2FF; background: #101A33; border-radius: 12rpx;
                padding: 8rpx 14rpx; margin: -6rpx 0 16rpx; }
.empty-tip { background: #101A33; border-radius: 28rpx; padding: 60rpx 32rpx; margin-bottom: 24rpx;
             text-align: center; box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); }
.empty-tip .ic { width: 64rpx; height: 64rpx; margin: 0 auto 20rpx; }
.empty-tip .et-t { font-size: 28rpx; font-weight: 700; color: #EAF4FF; margin-bottom: 12rpx; }
.empty-tip .tiny { line-height: 1.6; }
.qans { display: flex; gap: 16rpx; margin-bottom: 18rpx; }
.qans .ab { flex: 1; border-radius: 16rpx; padding: 12rpx 16rpx; font-size: 24rpx; }
.qans .lab { font-size: 24rpx; font-weight: 700; margin-bottom: 4rpx; }
.qans .wrong { background: #101A33; color: #FF5C7A; }
.qans .right { background: #101A33; color: #3DFFB0; }
.ai-line { display: flex; align-items: center; gap: 8rpx; font-size: 24rpx; color: #B6A2FF;
           background: #101A33; border-radius: 12rpx; padding: 8rpx 14rpx; margin-bottom: 18rpx; }
.warn-tip { font-size: 24rpx; color: #FF7A45; background: #101A33; padding: 10rpx 14rpx;
            border-radius: 12rpx; margin-top: 14rpx;
            display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.warn-ai { color: #5BF0FF; font-weight: 700; white-space: nowrap; padding: 4rpx 10rpx;
           border: 2rpx solid rgba(0,229,255,.45); border-radius: 10rpx; }
.ai-suggest-tip { font-size: 24rpx; color: #5BF0FF; background: rgba(0,229,255,.08);
                  border: 2rpx solid rgba(0,229,255,.25); border-radius: 14rpx;
                  padding: 14rpx 16rpx; margin-bottom: 12rpx;
                  display: flex; align-items: center; gap: 10rpx; flex-wrap: wrap; }
.ai-suggest-tip .tiny { flex: 0 0 100%; }
.qfoot { display: flex; justify-content: space-between; align-items: center;
         border-top: 2rpx solid #101A33; padding-top: 16rpx; margin-top: 18rpx; }
.qf-b { font-size: 24rpx; color: #93A9D0; display: flex; align-items: center; gap: 6rpx; }
.edit-area { width: 100%; min-height: 180rpx; background: #101A33; border-radius: 18rpx;
             padding: 20rpx; font-size: 24rpx; line-height: 1.6; box-sizing: border-box; }
.edit-area-sm { min-height: 96rpx; margin-bottom: 8rpx; }
.sheet-label { font-size: 24rpx; font-weight: 700; color: #EAF4FF; margin: 16rpx 0 8rpx; }
</style>
