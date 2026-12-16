<template>
<view class="uni-root">
  <view class="page-wrap has-floatbar">
    <view v-if="loading" class="loading">加载中…</view>
  
    <template v-if="!loading">
      <view class="breadcrumb">{{d.subject}} › {{d.kpText}}</view>
  
      <view class="card">
        <view class="row between" style="margin-bottom:20rpx">
          <view class="row gap8">
            <text class="tag blue">{{d.question_type}}</text>
            <text class="tag gray">{{d.stars}}</text>
          </view>
          <text class="tiny muted">第{{d.q_no}}题</text>
        </view>
        <view class="qtitle">{{d.stem}}</view>
        <question-image :src="d.image_url" :paper-src="d.paper_image_url"
                        :paper-srcs="d.paper_image_urls" :has-figure="d.has_figure"
                        :scope="d.image_scope" :cross-page="d.cross_page"
                        :page-count="d.page_count" :regions="d.image_regions" />
        <view class="ansbox">
          <view class="ab w"><view class="lab"><view class="ic ic-close ic-sm"></view>我的答案</view>{{d.my_answer || '未作答'}}</view>
          <view class="ab r"><view class="lab"><view class="ic ic-check-on ic-sm"></view>正确答案</view>{{d.right_answer || '待补充'}}</view>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head">
          <view class="card-title"><view class="bar"></view>AI 分步解析</view>
          <text class="tag purple">智能生成</text>
        </view>
        <view class="analyse">
          <view v-for="(item, index) in d.steps" :key="item.step" class="step">
            <view class="sn">{{item.step}}</view>
            <view class="grow">{{item.text}}</view>
          </view>
        </view>
      </view>
  
      <view class="card">
        <view class="card-head">
          <view class="card-title"><view class="bar"></view>错因与笔记</view>
          <view class="card-more" @click="openSheet" data-type="tag">修改 <view class="ic ic-right ic-sm"></view></view>
        </view>
        <view class="tagline" style="margin-bottom:20rpx">
          <text class="tag red">{{d.cause}}</text>
          <text class="tag amber">错 {{d.error_count}} 次</text>
          <text :class="['tag', (d.masteryTag)]">{{d.mastery}}</text>
        </view>
        <view class="note-box" @click="openSheet" data-type="note">{{d.noteText || '记一笔：写下这次的易错点，复习时会一并展示…'}}</view>
      </view>
  
      <view class="card">
        <view class="card-head">
          <view class="card-title"><view class="bar"></view>复习记录</view>
          <text :class="['tag', (d.masteryTag)]">下次 {{d.nextText}}</text>
        </view>
        <view class="timeline">
          <view v-for="(item, index) in d.timeline" :key="item.created_at" class="tl-item">
            <view class="bold">{{item.event}}</view>
            <view class="tiny muted">{{item.detail}} · {{item.date}}</view>
          </view>
        </view>
      </view>
  
      <view class="similar" @click="goPractice">
        <view class="si"><view class="ic ic-sparkle-on"></view></view>
        <view class="grow">
          <view class="small bold">为你找到 {{d.similar_questions || 0}} 道同类题</view>
          <view class="tiny muted">和这道题很像，练一练</view>
        </view>
        <view class="ic ic-right ic-sm"></view>
      </view>
    </template>
  </view>
  
  <view v-if="!loading" class="floatbar">
    <view class="btn gray" style="flex:0 0 42%" @click="openSheet" data-type="plan"><view class="ic ic-calendar-on ic-sm"></view>复习打卡</view>
    <view class="btn" @click="goPractice"><view class="ic ic-target-on ic-sm"></view>举一反三</view>
  </view>
  
  <view v-if="sheetShow" class="sheet-mask" @click="closeSheet"></view>
  <view v-if="sheetShow" class="sheet">
    <view class="sheet-title">{{sheetTitle}}</view>
    <view class="sheet-sub">{{sheetType === 'note' ? '仅自己可见，复习时一并展示' : '选择后立即生效'}}</view>
    <template v-if="sheetType === 'note'">
      <textarea class="edit-area" :value="editText" @input="onEditInput" maxlength="300" auto-height="" placeholder="写下这次的易错点…"></textarea>
      <view class="btn" style="margin-top:24rpx" @click="saveNote">保存笔记</view>
    </template>
    <template v-else>
      <view v-for="(item, index) in sheetOptions" :key="item" class="sheet-opt" @click="onOptionTap" :data-value="item">{{item}}</view>
    </template>
    <view class="btn gray" style="margin-top:20rpx" @click="closeSheet">取消</view>
  </view>
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';
const CAUSES = ['概念不清', '计算失误', '审题偏差', '思路卡壳',
                '知识遗忘', '表达不规范', '时间不够', '完全不会'];

export default createPage({
  data: {
    id: 0, loading: true, d: {},
    sheetShow: false, sheetType: '', sheetTitle: '', sheetOptions: [], editText: '',
  },

  onLoad: function (options) {
    this.setData({ id: Number(options.id || 1) });
    this.load();
  },

  load: function () {
    const that = this;
    api.get('/mistakes/' + this.id, { user_id: 1 }).then(function (d) {
      const kpText = (d.kp_paths || []).map(function (k) { return k.name; }).join(' › ');
      const timeline = (d.timeline || []).map(function (t) {
        // 历史数据里带「艾宾浩斯」等成人术语，展示时统一白话化
        const detail = String(t.detail || '').replace('艾宾浩斯第', '第');
        return Object.assign({}, t, { date: util.formatDate(t.created_at), detail: detail });
      });
      that.setData({
        loading: false,
        d: Object.assign({}, d, {
          kpText: kpText || '未标注知识点',
          stars: util.stars(d.difficulty),
          masteryTag: util.masteryTag(d.mastery),
          subject: util.subjectName(d.subject_id),
          timeline: timeline,
          steps: (d.analysis && d.analysis.steps) || [],
          noteText: d.note || '',
          nextText: (d.review_plan && d.review_plan.length) ?
            util.formatDate(d.review_plan[d.review_plan.length - 1].due_date) : '已归档',
        }),
      });
    }).catch(function () {
      that.setData({ loading: false });
      util.toast('加载失败');
    });
  },

  openSheet: function (e) {
    const type = ds(e, 'type');
    if (type === 'tag') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '修改错因', sheetOptions: CAUSES,
                     editText: this.d.cause || '' });
    } else if (type === 'note') {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '我的笔记', sheetOptions: [],
                     editText: this.d.noteText || '' });
    } else {
      this.setData({ sheetShow: true, sheetType: type, sheetTitle: '调整复习计划',
                     sheetOptions: ['这次复习答对了', '又做错了，重新安排'], editText: '' });
    }
  },
  closeSheet: function () { this.setData({ sheetShow: false }); },
  onEditInput: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ editText: v });
  },

  onOptionTap: function (e) {
    const v = ds(e, 'value');
    const that = this;
    if (this.sheetType === 'tag') {
      api.patch('/mistakes/' + this.id + '/tags', { cause: v }).then(function () {
        that.setData({ sheetShow: false });
        that.load();
        util.toast('错因已更新，后续推题将采用新标签');
      }).catch(function () { util.toast('修改失败'); });
    } else {
      const correct = v.indexOf('答对') >= 0;
      api.post('/review/submit', { user_id: 1, mistake_id: this.id, correct: correct, duration: 90 })
        .then(function (r) {
          that.setData({ sheetShow: false });
          that.load();
          uni.showModal({ title: '复习已记录', content: r.detail || '已记下这次复习', showCancel: false });
        }).catch(function () { util.toast('提交失败'); });
    }
  },

  saveNote: function () {
    const that = this;
    api.patch('/mistakes/' + this.id + '/tags', { note: this.editText }).then(function () {
      that.setData({ sheetShow: false });
      that.load();
      util.toast('笔记已保存');
    }).catch(function () { util.toast('保存失败'); });
  },

  goPractice: function () {
    const that = this;
    uni.showLoading({ title: '正在匹配同类题…', mask: true });
    api.post('/practice/generate', { user_id: 1, mistake_ids: [this.id], size: 5 })
      .then(function (p) {
        uni.hideLoading();
        uni.navigateTo({ url: '/pages/quiz/quiz?practiceId=' + p.practice_id + '&mistakeId=' + that.id });
      }).catch(function () {
        uni.hideLoading();
        util.toast('暂无匹配的同类题');
      });
  },
});
</script>

<style>
.breadcrumb { font-size: 24rpx; color: #93A9D0; margin-bottom: 20rpx; }
.qtitle { font-size: 27rpx; line-height: 1.8; color: #101A33; }
.ansbox { display: flex; gap: 18rpx; margin-top: 24rpx; }
.ansbox .ab { flex: 1; border-radius: 20rpx; padding: 18rpx 20rpx; font-size: 24rpx; min-width: 0; }
.ansbox .lab { font-size: 24rpx; font-weight: 700; margin-bottom: 8rpx;
              display: flex; align-items: center; gap: 6rpx; }
.ansbox .w { background: #101A33; border: 2rpx solid #2A1028; color: #FF3D9A; }
.ansbox .r { background: #101A33; border: 2rpx solid #101A33; color: #3DFFB0; }
.analyse { background: #101A33; border-radius: 20rpx; padding: 22rpx; }
.step { display: flex; gap: 14rpx; margin-bottom: 16rpx; font-size: 24rpx;
        line-height: 1.75; color: #93A9D0; }
.step:last-child { margin-bottom: 0; }
.sn { width: 34rpx; height: 34rpx; border-radius: 50%; background: #101A33; color: #5BF0FF;
      font-size: 24rpx; display: flex; align-items: center; justify-content: center;
      flex: 0 0 34rpx; font-weight: 700; }
.note-box { border: 2rpx dashed #101A33; border-radius: 20rpx; padding: 20rpx;
            font-size: 24rpx; color: #00E5FF; background: #101A33; min-height: 80rpx; }
.timeline { position: relative; padding-left: 36rpx; }
.timeline::before { content: ""; position: absolute; left: 10rpx; top: 10rpx; bottom: 10rpx;
                    width: 3rpx; background: #101A33; }
.tl-item { position: relative; margin-bottom: 22rpx; font-size: 24rpx; }
.tl-item:last-child { margin-bottom: 0; }
.tl-item::before { content: ""; position: absolute; left: -33rpx; top: 10rpx;
                   width: 16rpx; height: 16rpx; border-radius: 50%; background: #101A33;
                   border: 4rpx solid #5BF0FF; }
.similar { display: flex; align-items: center; gap: 18rpx;
           background: linear-gradient(120deg, rgba(0,229,255,.10), rgba(139,108,255,.10));
           border: 2rpx solid #101A33; border-radius: 24rpx; padding: 24rpx; }
.similar .si { width: 68rpx; height: 68rpx; border-radius: 20rpx; background: #101A33;
               display: flex; align-items: center; justify-content: center; flex: 0 0 68rpx; }
.edit-area { width: 100%; min-height: 160rpx; background: #101A33; border-radius: 18rpx;
             padding: 20rpx; font-size: 24rpx; line-height: 1.6; box-sizing: border-box; }
</style>
