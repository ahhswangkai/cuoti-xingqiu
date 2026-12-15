const api = require('../../utils/request');
const util = require('../../utils/util');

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

Page({
  data: {
    loading: true,
    paperId: 0,
    paperName: '',
    cards: [],
    selectedCount: 0,
    sheetShow: false,
    sheetType: '',
    sheetTitle: '',
    sheetOptions: [],
    activeOcrId: 0,
    editText: '',
  },

  onLoad: function (options) {
    this.setData({ paperId: Number(options.paperId || 2) });
    this.recognize();
  },

  recognize: function () {
    const that = this;
    this.setData({ loading: true });
    api.post('/papers/' + this.data.paperId + '/recognize', { user_id: 1, mode: '整卷扫描' })
      .then(function (d) {
        const cards = (d.cards || []).map(decorate);
        that.setData({
          loading: false, paperName: d.paper_name || '试卷', cards: cards,
          selectedCount: cards.filter(function (c) { return c.selected; }).length,
        });
      }).catch(function () {
        that.setData({ loading: false });
        util.toast('识别失败，请返回重试');
      });
  },

  toggleCard: function (e) {
    const id = Number(e.currentTarget.dataset.id);
    const cards = this.data.cards.map(function (c) {
      return c.ocr_id === id ? Object.assign({}, c, { selected: !c.selected }) : c;
    });
    this.setData({ cards: cards, selectedCount: cards.filter(function (c) { return c.selected; }).length });
  },

  openSheet: function (e) {
    const ds = e.currentTarget.dataset;
    const type = ds.type;
    const id = Number(ds.id);
    const card = this.data.cards.find(function (c) { return c.ocr_id === id; }) || {};
    if (type === 'tag') {
      this.setData({ sheetShow: true, sheetType: type, activeOcrId: id,
                     sheetTitle: '修改错因标签', sheetOptions: CAUSES,
                     editText: (card.tags && card.tags.cause) || '' });
    } else if (type === 'stem') {
      this.setData({ sheetShow: true, sheetType: type, activeOcrId: id,
                     sheetTitle: '编辑题干 / 补正确答案', sheetOptions: [],
                     editText: card.stem || '' });
    } else {
      util.toast('真机可补拍图形，演示模式已跳过');
    }
  },

  closeSheet: function () { this.setData({ sheetShow: false }); },

  onOptionTap: function (e) {
    const cause = e.currentTarget.dataset.value;
    const id = this.data.activeOcrId;
    const that = this;
    api.patch('/ocr-questions/' + id, { cause: cause }).then(function () {}).catch(function () {});
    const cards = this.data.cards.map(function (c) {
      if (c.ocr_id !== id) return c;
      const tags = Object.assign({}, c.tags, { cause: cause });
      const nc = Object.assign({}, c, { tags: tags });
      nc.tagList = buildTags(nc);
      return nc;
    });
    that.setData({ cards: cards, sheetShow: false, editText: cause });
    util.toast('错因已改为「' + cause + '」');
  },

  onEditInput: function (e) { this.setData({ editText: e.detail.value }); },

  confirmEdit: function () {
    const id = this.data.activeOcrId;
    const text = this.data.editText;
    const that = this;
    api.patch('/ocr-questions/' + id, { stem: text }).then(function () {}).catch(function () {});
    const cards = this.data.cards.map(function (c) {
      return c.ocr_id === id ? Object.assign({}, c, { stem: text }) : c;
    });
    that.setData({ cards: cards, sheetShow: false });
    util.toast('题干已修正并重新归类');
  },

  confirmIn: function () {
    const items = this.data.cards.map(function (c) {
      return { ocr_id: c.ocr_id, selected: c.selected,
               stem: c.stem, my_answer: c.my_answer, right_answer: c.right_answer,
               subject_id: c.tags.subject_id, kp_ids: c.tags.kp_ids,
               cause: c.tags.cause, question_type: c.tags.question_type,
               difficulty: c.tags.difficulty };
    });
    if (!items.some(function (i) { return i.selected; })) { util.toast('请至少勾选一道错题'); return; }
    const that = this;
    wx.showLoading({ title: '正在入库…', mask: true });
    api.post('/mistakes/confirm', { user_id: 1, paper_id: this.data.paperId, items: items })
      .then(function (d) {
        wx.hideLoading();
        const s = d.summary || {};
        wx.showModal({
          title: '入库完成',
          content: '新建 ' + (s.new || 0) + ' 题，同题合并 ' + (s.deduplicated || 0) +
                   ' 题，跳过 ' + (s.skipped || 0) + ' 题。复习计划已生成。',
          showCancel: false,
          success: function () { wx.switchTab({ url: '/pages/mistakes/mistakes' }); },
        });
        that.setData({});
      }).catch(function () {
        wx.hideLoading();
        util.toast('入库失败，请重试');
      });
  },
});
