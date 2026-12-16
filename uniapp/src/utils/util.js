// 由 scripts/migrate.py 从原生小程序 utils 迁移生成
const SUBJECT_COLORS = {
  1: '#00E5FF', 2: '#B6A2FF', 3: '#00E5FF', 4: '#FF7A45', 5: '#FFC861',
  6: '#3DFFB0', 7: '#FFC861', 8: '#00E5FF', 9: '#FF3D9A',
};
const SUBJECT_NAMES = {
  1: '数学', 2: '物理', 3: '化学', 4: '语文', 5: '英语',
  6: '生物', 7: '历史', 8: '地理', 9: '政治',
};
const MASTERY_COLORS = { '未掌握': '#FF5C7A', '巩固中': '#FFC861', '已掌握': '#3DFFB0' };
const MASTERY_TAGS = { '未掌握': 'red', '巩固中': 'amber', '已掌握': 'green' };

function toast(title, icon) {
  uni.showToast({ title: title, icon: icon || 'none', duration: 1800 });
}
function cut(s, n) {
  s = String(s || '');
  return s.length > n ? s.slice(0, n) + '…' : s;
}
function formatDate(s) {
  if (!s) return '';
  return String(s).slice(5, 10).replace('-', '/');
}
function stars(n) {
  n = Math.max(1, Math.min(5, n || 3));
  return '★★★★★'.slice(0, n) + '☆☆☆☆☆'.slice(0, 5 - n);
}
// 知识点名称以服务端 /api/knowledge-points 为准，这里只放离线兜底
const KP_MAP = {
  3: '二次函数·图像与性质', 4: '解析式求法', 5: '最值与范围', 6: '一元二次不等式',
  9: '直线与圆', 10: '圆锥曲线', 13: '牛顿第二定律应用', 14: '受力分析',
  20: '氧化还原·方程式配平', 21: '电子转移计算', 25: '完形填空·上下文逻辑',
};
function setKPMap(list) {
  (list || []).forEach(function (x) {
    const seg = String(x.path || x.name || '').split('/').filter(Boolean);
    const label = seg.length > 1 ? seg.slice(-2).join('·') : (seg[0] || '');
    if (label) KP_MAP[Number(x.id)] = label;
  });
}
function kpName(id) { return KP_MAP[id] || '未分类知识点'; }
function subjectName(id) { return SUBJECT_NAMES[id] || '未分类'; }
function subjectColor(id) { return SUBJECT_COLORS[id] || '#7C8FB5'; }
function masteryColor(m) { return MASTERY_COLORS[m] || '#7C8FB5'; }
function masteryTag(m) { return MASTERY_TAGS[m] || 'gray'; }
function safeBottom() {
  try {
    const info = uni.getSystemInfoSync();
    return info.safeArea ? (info.screenHeight - info.safeArea.bottom) : 0;
  } catch (e) { return 0; }
}

export default {
  SUBJECT_COLORS, SUBJECT_NAMES, MASTERY_COLORS,
  toast, cut, formatDate, stars, subjectName, subjectColor, kpName, setKPMap,
  masteryColor, masteryTag, safeBottom,
};
