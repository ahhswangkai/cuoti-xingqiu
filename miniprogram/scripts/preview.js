/**
 * 生成预览二维码（可用微信扫码在真机上体验，无需打开开发者工具）
 *
 * 前置条件与 upload.js 相同：WX_APPID + private.key
 * 用法： WX_APPID=wx1234567890abcdef npm run preview
 */
const path = require('path');
const fs = require('fs');
const ci = require('miniprogram-ci');

const ROOT = path.resolve(__dirname, '..');
const APPID = process.env.WX_APPID || '';
const KEY = process.env.WX_UPLOAD_KEY || path.resolve(ROOT, 'private.key');
const QR = path.resolve(ROOT, 'preview-qrcode.jpg');
const desc = process.argv[2] || '错题星球 预览';

function die(msg) {
  console.error('\n[无法预览] ' + msg + '\n详见 DEPLOY.md\n');
  process.exit(1);
}

async function main() {
  if (!/^wx[0-9a-f]{16}$/.test(APPID)) die('未设置合法的 WX_APPID');
  if (!fs.existsSync(KEY)) die('未找到上传密钥 private.key：' + KEY);
  const project = new ci.Project({
    appid: APPID, projectPath: ROOT, privateKeyPath: KEY, type: 'miniProgram',
    ignores: ['node_modules/**/*', 'scripts/**/*', '*.md', 'preview-qrcode.jpg'],
  });
  console.log('正在生成预览二维码…');
  await ci.preview({
    project,
    desc,
    robot: Number(process.env.WX_ROBOT || 1),
    setting: { es6: true, enhance: true, minify: false, urlCheck: false },
    qrcodeFormat: 'image',
    qrcodeOutputDest: QR,
    onProgressUpdate: (t) => { if (t && t.status) console.log('  ' + t.status); },
  });
  console.log('\n二维码已生成：' + QR + '\n用微信扫码即可真机预览。');
}

main().catch((e) => {
  console.error('\n[预览失败]', (e && e.message) || e);
  process.exit(1);
});
