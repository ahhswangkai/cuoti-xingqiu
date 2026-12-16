/**
 * 组卷导出：把 /api/export/paper 返回的结构化试卷渲染成可直接打印的 HTML 文件。
 *
 *  H5        : Blob 生成 .html 并触发下载；打开后浏览器「打印 → 另存为 PDF」即可
 *  微信小程序 : 无文件系统下载能力，返回 false，由调用方给出降级提示
 *
 * 图片使用绝对地址 + sharecode，保证下载到本地后单独打开仍能加载题目原图。
 */

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function absUrl(p) {
  if (!p) return '';
  if (/^(https?:\/\/|data:|blob:)/i.test(p)) return p;
  let origin = '';
  let share = '';
  try {
    if (typeof window !== 'undefined' && window.location) {
      origin = window.location.origin || '';
      const m = window.location.search.match(/[?&]sharecode=([^&]+)/);
      if (m) share = 'sharecode=' + encodeURIComponent(m[1]);
    }
  } catch (e) { /* 非浏览器环境 */ }
  let u = origin + (p.charAt(0) === '/' ? p : '/' + p);
  if (share) u += (u.indexOf('?') >= 0 ? '&' : '?') + share;
  return u;
}

function stars(n) {
  const k = Math.max(1, Math.min(5, Number(n) || 3));
  return '★'.repeat(k) + '☆'.repeat(5 - k);
}

export function renderPaperHtml(d) {
  const items = (d && d.items) || [];
  const withAnswer = !!(d && d.include_answer);
  const blocks = items.map(function (it) {
    const imgs = [];
    const main = it.image_url || it.paper_image_url || '';
    if (main) imgs.push(main);
    (it.paper_image_urls || []).forEach(function (u) {
      if (u && imgs.indexOf(u) < 0) imgs.push(u);
    });
    const imageHtml = imgs.map(function (u) {
      return '<img class="qimg" src="' + esc(absUrl(u)) + '" alt="题目原图" />';
    }).join('');
    const lines = new Array(Math.max(1, it.answer_space || 1)).fill('<div class="line"></div>').join('');
    const ans = withAnswer
      ? '<div class="ans"><b>正确答案：</b>' + esc(it.right_answer || '—') +
        (it.my_answer ? '　<b>我的答案：</b>' + esc(it.my_answer) : '') + '</div>'
      : '';
    return '<section class="q">' +
      '<div class="qh"><span class="no">' + esc(it.no) + '</span>' +
      '<span>' + esc(it.question_type || '题目') + '</span>' +
      '<span>' + stars(it.difficulty) + '</span>' +
      '<span class="kp">' + esc((it.kp_ids || []).join(' / ')) + '</span></div>' +
      '<div class="stem">' + esc(it.stem) + '</div>' + imageHtml +
      '<div class="space">' + lines + '</div>' + ans + '</section>';
  }).join('');

  return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<title>' + esc((d && d.title) || '错题重做卷') + '</title>' +
    '<style>' +
    '*{box-sizing:border-box}body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;' +
    'color:#8B6CFF;max-width:820px;margin:0 auto;padding:32px 28px;line-height:1.7}' +
    'h1{font-size:26px;margin:0 0 6px}.meta{color:#93A9D0;font-size:13px;margin-bottom:26px}' +
    '.q{page-break-inside:avoid;border:1px solid #101A33;border-radius:12px;padding:18px 20px;margin-bottom:18px}' +
    '.qh{display:flex;align-items:center;gap:12px;font-size:13px;color:#93A9D0;margin-bottom:10px}' +
    '.qh .no{background:#8B6CFF;color:#fff;width:26px;height:26px;border-radius:50%;' +
    'display:flex;align-items:center;justify-content:center;font-weight:700}' +
    '.qh .kp{margin-left:auto}.stem{font-size:16px;white-space:pre-wrap}' +
    '.qimg{max-width:100%;max-height:320px;display:block;margin:12px 0;border:1px solid #101A33}' +
    '.space{margin-top:14px}.line{border-bottom:1px dashed #101A33;height:30px}' +
    '.ans{margin-top:12px;background:#101A33;border-radius:8px;padding:10px 12px;font-size:14px}' +
    '@media print{body{padding:0}.q{border:none;border-bottom:1px solid #ddd;border-radius:0;margin-bottom:12px}' +
    'h1{font-size:22px}}' +
    '</style></head><body>' +
    '<h1>' + esc((d && d.title) || '错题重做卷') + '</h1>' +
    '<div class="meta">生成日期 ' + esc((d && d.generated_at) || '') + ' · 共 ' + items.length +
    ' 题 · ' + (withAnswer ? '含答案' : '隐藏答案') + ' · 打开本文件后可用浏览器打印为 PDF</div>' +
    (blocks || '<p>暂无符合条件的错题</p>') +
    '</body></html>';
}

/**
 * 服务端直出的可打印页 URL（P0 主路径）。
 * 微信内置浏览器 / iOS 不触发 <a download>，打开链接即可用系统打印或另存为 PDF。
 * 显式带上 sharecode，保证发布平台的访问凭据在图片请求里也不丢。
 */
export function printPageUrl(d) {
  const p = (d && d.print_url) || '';
  if (!p) return '';
  let share = '';
  try {
    if (typeof window !== 'undefined' && window.location) {
      const m = window.location.search.match(/[?&]sharecode=([^&]+)/);
      if (m) share = m[1];
    }
  } catch (e) { /* 非浏览器环境忽略 */ }
  if (!share || p.indexOf('sharecode=') >= 0) return p;
  return p + (p.indexOf('?') >= 0 ? '&' : '?') + 'sharecode=' + encodeURIComponent(share);
}

/** H5 触发下载（桌面兜底）；成功返回 true，不支持的环境返回 false */
export function exportPaperFile(d) {
  if (typeof document === 'undefined' || typeof Blob === 'undefined' ||
      typeof URL === 'undefined' || !URL.createObjectURL) return false;
  try {
    const blob = new Blob([renderPaperHtml(d)], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = ((d && d.title) || '错题重做卷') + '.html';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 5000);
    return true;
  } catch (e) {
    return false;
  }
}

export default { renderPaperHtml, exportPaperFile, printPageUrl };
