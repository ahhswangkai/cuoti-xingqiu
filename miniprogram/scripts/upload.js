/**
 * 上传体验版（无需打开微信开发者工具，可在 Linux/CI 环境运行）
 *
 * 前置条件：
 *   1) 微信公众平台 → 开发管理 → 开发设置 → 生成「小程序代码上传密钥」，下载 private.key
 *   2) 若开启了 IP 白名单，需把本机公网 IP 加入白名单
 *   3) 设置环境变量 WX_APPID，并把 private.key 放到项目根目录（或 WX_UPLOAD_KEY 指定路径）
 *
 * 用法： WX_APPID=wx1234567890abcdef npm run upload -- 1.0.0 "首次提审"
 */
const path = require('path');
const fs = require('fs');
const ci = require('miniprogram-ci');

const ROOT = path.resolve(__dirname, '..');
const APPID = process.env.WX_APPID || '';
const KEY = process.env.WX_UPLOAD_KEY || path.resolve(ROOT, 'private.key');
const version = process.argv[2] || require('../package.json').version;
const desc = process.argv[3] || '错题星球 ' + version;
const robot = Number(process.env.WX_ROBOT || 1);

function die(msg) {
  console.error('\n[无法上传] ' + msg + '\n');
  console.error('详见 DEPLOY.md「第 9 步：上传体验版」\n');
  process.exit(1);
}

async function main() {
  if (!/^wx[0-9a-f]{16}$/.test(APPID)) {
    die('未设置合法的 WX_APPID（应为 wx + 16 位小写十六进制）');
  }
  if (!fs.existsSync(KEY)) {
    die('未找到上传密钥 private.key：' + KEY);
  }
  const project = new ci.Project({
    appid: APPID,
    projectPath: ROOT,
    privateKeyPath: KEY,
    type: 'miniProgram',
    ignores: ['node_modules/**/*', 'scripts/**/*', '*.md', 'preview-qrcode.jpg'],
  });
  console.log('正在编译并上传代码包… appid=' + APPID + ' version=' + version);
  const result = await ci.upload({
    project,
    version,
    desc,
    robot,
    threads: 4,
    setting: {
      es6: true,
      enhance: true,
      minify: true,
      urlCheck: true,          // 上线前务必 true，确保只请求已配置的合法域名
      autoPrefixWXSS: true,
      minifyWXSS: true,
      minifyWXML: true,
    },
    onProgressUpdate: (t) => {
      if (t && t.status) console.log('  ' + t.status);
    },
  });
  console.log('\n上传成功，请到微信公众平台「版本管理」设为体验版并提交审核。');
  console.log(JSON.stringify(result || {}, null, 2));
}

main().catch((e) => {
  console.error('\n[上传失败]', (e && e.message) || e);
  console.error('常见原因：IP 不在白名单、密钥与 AppID 不匹配、代码包编译报错、网络不通。');
  process.exit(1);
});
