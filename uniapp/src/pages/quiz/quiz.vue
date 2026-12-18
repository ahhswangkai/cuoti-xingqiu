<template>
<view class="uni-root">
  <view class="page-wrap has-floatbar">
    <view v-if="loading" class="loading">加载题目…</view>
  
    <template v-if="!loading && !finished">
      <view class="quiz-top">
        <text class="small bold">{{idx + 1}} / {{total}}</text>
        <view class="pbar qp"><view class="fill" :style="'width:' + (progress) + '%;background:#5BF0FF'"></view></view>
        <text class="small muted" @click="goBack">退出</text>
      </view>
      <view class="row gap8" style="flex-wrap:wrap;margin-bottom:24rpx">
        <text class="tag blue">{{current.kpText || '数学'}}</text>
        <text class="tag gray">{{current.stars}}</text>
        <text class="tag amber">同类题</text>
      </view>
  
      <view class="card">
        <view class="qtitle">{{current.stem}}</view>
  
        <template v-if="current.isChoice">
          <view v-for="(item, index) in current.options" :key="item.key" :class="['opt', (picked === item.key ? 'pick' : ''), ((answered && item.key === feedback.answer) ? 'ok' : ''), ((answered && picked === item.key && !feedback.ok) ? 'no' : '')]" @click="pick" :data-key="item.key">
            <view class="ol">{{item.key}}</view>
            <text class="grow">{{item.text}}</text>
          </view>
        </template>
        <template v-else>
          <input class="answer-input" placeholder="请输入答案" :value="textAnswer" @input="onTextInput" :disabled="answered" />
        </template>
  
        <view v-if="feedback" :class="['feedback', (feedback.cls)]">
          <view class="bold">{{feedback.title}}</view>
          <view v-if="feedback.points.length" class="kp-list">
            <view v-for="(p, pi) in feedback.points" :key="pi" :class="['kp-item', (p.hit ? 'hit' : 'miss')]">
              {{p.hit ? '✓' : '○'}} {{p.text}}
            </view>
          </view>
          <view v-if="feedback.reason">{{feedback.reason}}</view>
          <view v-else>{{feedback.analysis}}</view>
          <view class="tiny" style="opacity:.8;margin-top:8rpx">关联错题知识点 · 判题方式 {{feedback.mode}}</view>
          <view v-if="feedback.correct === null" class="grade-actions">
            <view class="btn gray" @click="selfGrade" data-v="1">会了</view>
            <view class="btn" @click="selfGrade" data-v="0">还不会</view>
          </view>
          <view v-else-if="feedback.mode === 'llm'" class="grade-actions">
            <view class="btn gray" @click="appeal">判错了</view>
          </view>
        </view>
      </view>
  
      <view class="quiz-actions">
        <view class="qa" @click="fav"><view class="ic ic-bookmark-on ic-sm"></view>收藏</view>
        <view class="qa" @click="addMistake"><view class="ic ic-plus-on ic-sm"></view>加入错题本</view>
        <view class="qa" @click="hint"><view class="ic ic-bulb-on ic-sm"></view>查看提示</view>
      </view>
    </template>
  
    <template v-if="finished">
      <view class="finish">
        <view class="finish-icon"><view class="ic ic-check-on ic-lg"></view></view>
        <view class="finish-t">练习完成</view>
        <view class="finish-s">共 {{total}} 题，答对 {{correctCount}} 题，正确率 {{total ? correctCount * 100 / total : 0}}%</view>
        <view class="finish-tip">答完会自动记进错题本和复习提醒</view>
        <view class="btn" style="margin-top:40rpx" @click="goReport">看看学得怎么样</view>
        <view class="btn gray" style="margin-top:20rpx" @click="goBack">返回</view>
      </view>
    </template>
  </view>
  
  <view v-if="!loading && !finished" class="floatbar">
    <view class="btn gray" style="flex:0 0 30%" @click="goBack">上一题</view>
    <view class="btn" @click="submit">{{answered ? '下一题' : '提交答案'}}</view>
  </view>
</view>
</template>

<script>
// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本
import { createPage, ds, goTab } from '@/utils/page.js';
import api from '@/utils/request.js';
import util from '@/utils/util.js';

function decorate(q) {
  const opts = (q.options || []).map(function (o, i) {
    const m = String(o).match(/^([A-Da-d])[\.、．]?\s*(.*)$/);
    return { key: m ? m[1].toUpperCase() : String.fromCharCode(65 + i),
             text: m ? m[2] : String(o) };
  });
  return Object.assign({}, q, {
    options: opts,
    isChoice: opts.length > 0,
    stars: util.stars(q.difficulty),
    kpText: (q.kp_ids || []).map(util.kpName).join(' / '),
  });
}

function buildFeedback(r, overrideCorrect) {
  const c = overrideCorrect === undefined ? r.correct : overrideCorrect;
  const kps = r.key_points || [];
  const hits = r.hits || [];
  return Object.assign({}, r, {
    ok: c, correct: c,
    title: c === null ? '这题先自己核对' : (c ? '回答正确' : '答错了，正确答案：' + r.answer),
    cls: c === null ? 'pending' : (c ? 'ok' : 'no'),
    points: kps.map(function (p, i) { return { text: p, hit: !!hits[i] }; }),
  });
}

export default createPage({
  data: {
    practiceId: 0, mistakeId: 0,
    loading: true, questions: [], idx: 0, current: {}, total: 0,
    picked: '', textAnswer: '', answered: false, feedback: null,
    progress: 0, correctCount: 0, finished: false, favorited: false,
  },

  onLoad: function (options) {
    this.setData({ practiceId: Number(options.practiceId || 1),
                   mistakeId: Number(options.mistakeId || 0) });
    this.load();
  },

  load: function () {
    const that = this;
    api.get('/practice/' + this.practiceId).then(function (d) {
      const qs = (d.questions || []).map(decorate);
      that.setData({
        loading: false, questions: qs, total: qs.length,
        current: qs[0] || {}, progress: qs.length ? Math.round(100 / qs.length) : 0,
      });
    }).catch(function () {
      that.setData({ loading: false });
      util.toast('加载练习失败');
    });
  },

  pick: function (e) {
    if (this.answered) return;
    this.setData({ picked: ds(e, 'key') });
  },
  onTextInput: function (e) {
    const v = (e && e.detail && e.detail.value !== undefined) ? e.detail.value
            : (e && e.target && e.target.value !== undefined) ? e.target.value : '';
    this.setData({ textAnswer: v });
  },

  submit: function () {
    if (this.answered) { this.next(); return; }
    const q = this.current;
    const answer = q.isChoice ? this.picked : this.textAnswer;
    if (!answer) { util.toast(q.isChoice ? '请先选择一个答案' : '请先填写答案'); return; }
    const that = this;
    uni.showLoading({ title: '判定中…', mask: true });
    api.post('/practice/submit', {
      user_id: 1, practice_id: this.practiceId, question_id: q.question_id,
      answer: answer, duration: 95,
      mistake_id: this.mistakeId || undefined,
    }).then(function (r) {
      uni.hideLoading();
      that.setData({
        answered: true,
        correctCount: that.correctCount + (r.correct ? 1 : 0),
        feedback: buildFeedback(r),
      });
      util.toast(r.correct ? '又熟练了一点'
                 : (r.correct === null ? '请自己核对答案' : '已记入错题本'));
    }).catch(function () { uni.hideLoading(); util.toast('提交失败'); });
  },

  /** 自评 / 申诉回填：唯一可信结果落库并补一次复习回写 */
  finalize: function (correct, reason) {
    const that = this;
    const q = this.current;
    const before = this.feedback ? this.feedback.correct : null;
    uni.showLoading({ title: '提交中…', mask: true });
    api.post('/practice/grade', {
      user_id: 1, practice_id: this.practiceId, question_id: q.question_id,
      correct: correct, reason: reason, duration: 95,
      mistake_id: this.mistakeId || undefined,
    }).then(function () {
      uni.hideLoading();
      const delta = (correct ? 1 : 0) - (before ? 1 : 0);
      that.setData({
        correctCount: that.correctCount + delta,
        feedback: buildFeedback(Object.assign({}, that.feedback, { correct: correct }), correct),
      });
      util.toast(reason === 'appeal' ? '已按你的判断修正' : '已记录');
    }).catch(function () { uni.hideLoading(); util.toast('提交失败'); });
  },
  appeal: function () { this.finalize(!this.feedback.correct, 'appeal'); },
  selfGrade: function (e) { this.finalize(ds(e, 'v') === '1', 'self_eval'); },

  next: function () {
    const idx = this.idx + 1;
    if (idx >= this.total) {
      this.setData({ finished: true, progress: 100 });
      return;
    }
    this.setData({
      idx: idx, current: this.questions[idx], picked: '', textAnswer: '',
      answered: false, feedback: null, favorited: false,
      progress: Math.round((idx + 1) / this.total * 100),
    });
  },

  fav: function () {
    const that = this;
    const qid = this.current.question_id;
    if (!qid) { util.toast('题目信息缺失'); return; }
    api.post('/questions/' + qid + '/favorite',
             { user_id: 1, cancel: !!this.favorited }).then(function (d) {
      that.setData({ favorited: !!d.favorited });
      util.toast(d.favorited ? '已收藏该题' : '已取消收藏');
    }).catch(function () { util.toast('收藏失败，请稍后重试'); });
  },
  addMistake: function () {
    const qid = this.current.question_id;
    if (!qid) { util.toast('题目信息缺失'); return; }
    api.post('/questions/' + qid + '/to-mistake', { user_id: 1 }).then(function (d) {
      util.toast(d.created ? '已加入错题本并生成复习计划' : '该题已在错题本');
    }).catch(function () { util.toast('加入失败，请稍后重试'); });
  },
  hint: function () {
    const qid = this.current.question_id;
    if (!qid) return;
    api.get('/questions/' + qid + '/hint').then(function (d) {
      uni.showModal({ title: '解题提示', content: d.hint || '暂无提示', showCancel: false });
    }).catch(function () { util.toast('提示获取失败'); });
  },
  goReport: function () { uni.navigateTo({ url: '/pages/report/report' }); },
  goBack: function () { uni.navigateBack(); },
});
</script>

<style>
.quiz-top { display: flex; align-items: center; gap: 20rpx; margin-bottom: 28rpx; }
.quiz-top .qp { flex: 1; }
.qtitle { font-size: 32rpx; line-height: 1.75; color: var(--text); font-weight: 600;
         letter-spacing: .5rpx; margin-bottom: 28rpx; }
.opt { display: flex; align-items: center; gap: 20rpx; background: #101A33;
       border: 3rpx solid #101A33; border-radius: 24rpx; padding: 24rpx; margin-bottom: 18rpx; }
.opt .ol { width: 52rpx; height: 52rpx; border-radius: 16rpx; background: #101A33;
           color: #93A9D0; font-size: 24rpx; font-weight: 700; flex: 0 0 52rpx;
           display: flex; align-items: center; justify-content: center; }
.opt .grow { font-size: 25rpx; }
.opt.pick { border-color: #5BF0FF; background: #101A33; }
.opt.pick .ol { background: #5BF0FF; color: #07101F; }
.opt.ok { border-color: #3DFFB0; background: #101A33; }
.opt.ok .ol { background: #3DFFB0; color: #07101F; }
.opt.no { border-color: #FF5C7A; background: #101A33; }
.opt.no .ol { background: #FF5C7A; color: #07101F; }
.answer-input { background: #101A33; border-radius: 20rpx; padding: 24rpx;
                font-size: 26rpx; min-height: 88rpx; }
.feedback { border-radius: 20rpx; padding: 22rpx; margin-top: 24rpx;
            font-size: 24rpx; line-height: 1.7; }
.feedback.ok { background: #101A33; color: #3DFFB0; border: 2rpx solid #101A33; }
.feedback.no { background: #101A33; color: #FF3D9A; border: 2rpx solid #2A1028; }
.feedback.pending { background: #101A33; color: #FFE6BF; border: 2rpx solid rgba(255,208,138,.45); }
.kp-list { display: flex; flex-direction: column; gap: 8rpx; margin: 14rpx 0; }
.kp-item { font-size: 24rpx; padding: 8rpx 14rpx; border-radius: 12rpx; background: rgba(0,0,0,.25); }
.kp-item.hit { color: #3DFFB0; }
.kp-item.miss { color: #FFB0C4; }
.grade-actions { display: flex; gap: 16rpx; margin-top: 18rpx; }
.grade-actions .btn { flex: 1; margin: 0; }
.quiz-actions { display: flex; gap: 16rpx; margin-top: 28rpx; }
.qa { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8rpx;
      font-size: 24rpx; color: #93A9D0; background: #101A33; border-radius: 20rpx;
      padding: 20rpx 0; box-shadow: 0 6rpx 20rpx rgba(0,150,255,.06); }
.finish { padding: 100rpx 20rpx; text-align: center; }
.finish-icon { width: 140rpx; height: 140rpx; border-radius: 50%; background: #101A33;
               display: flex; align-items: center; justify-content: center; margin: 0 auto 32rpx; }
.finish-t { font-size: 38rpx; font-weight: 700; }
.finish-s { font-size: 26rpx; color: #93A9D0; margin-top: 12rpx; }
.finish-tip { font-size: 24rpx; color: #93A9D0; margin-top: 20rpx; }
</style>
