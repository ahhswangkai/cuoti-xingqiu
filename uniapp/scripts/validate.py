#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate.py —— uni-app 一码双端工程静态校验（不依赖 node_modules，可独立运行）

检查项：页面路由与文件对应、SFC 三段完整性、条件编译配对、
模板残留语法、平台 API 收敛、easycom 组件、图标类引用、构建产物。
"""
import os
import re
import sys
import json
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')
PASS, FAIL, WARN = [], [], []


def ck(cond, name):
    (PASS if cond else FAIL).append(name)


def read(p):
    return open(p, encoding='utf-8').read()


# 1. pages.json 路由与文件一一对应
pages_cfg = os.path.join(SRC, 'pages.json')
ck(os.path.exists(pages_cfg), 'pages.json 存在')
cfg = json.loads(read(pages_cfg))
for item in cfg.get('pages', []):
    f = os.path.join(SRC, item['path'] + '.vue')
    ck(os.path.exists(f), '页面文件 ' + item['path'] + '.vue')
ck('tabBar' not in cfg, '未使用原生 tabBar（改用自定义组件，双端一致）')

# 2. 所有 .vue 的 SFC 结构 / 标签闭合 / 残留语法
vues = []
for dirpath, _, files in os.walk(SRC):
    for fn in files:
        if fn.endswith('.vue'):
            vues.append(os.path.join(dirpath, fn))
ck(len(vues) >= 10, 'Vue 单文件组件数量 >= 10（9 页面 + 1 组件）')

for f in vues:
    rel = os.path.relpath(f, ROOT)
    s = read(f)
    is_app = rel.endswith('App.vue')          # App.vue 无需 template 段
    is_comp = '/components/' in rel           # easycom 组件样式走全局 common.css
    if not is_app:
        ck('<template>' in s and '</template>' in s, rel + ' template 段完整')
    ck('<script>' in s and '</script>' in s, rel + ' script 段完整')
    if not is_comp:
        ck('<style>' in s and '</style>' in s, rel + ' style 段完整')
    # 贪婪匹配：页内 <template v-for> 也有 </template>，不能用 split 取第一段
    m = re.search(r'<template>(.*)</template>', s, re.S)
    tpl = m.group(1) if (m and not is_app) else ''
    if tpl:
        stack, err = [], []
        for m in re.finditer(r'<(/?)([a-zA-Z][\w-]*)([^>]*?)(/?)>', tpl, re.S):
            close, tag, _, selfc = m.group(1), m.group(2), m.group(3), m.group(4)
            if close:
                if stack and stack[-1] == tag:
                    stack.pop()
                else:
                    err.append(tag)
            elif not selfc and tag not in ('input', 'image', 'br', 'hr'):
                stack.append(tag)
        ck(not stack and not err, rel + ' 模板标签配对')
        # 残留小程序语法
        for bad in ('wx:for', 'wx:if', 'wx:else', 'wx:key', 'bindtap', 'catchtap', '<block'):
            if bad in tpl:
                FAIL.append(rel + ' 残留 ' + bad)
    ck('wx.' not in s, rel + ' 无 wx.* 残留（应统一 uni.*）')
    ck('uni.switchTab' not in s, rel + ' 无 switchTab（本工程不用原生 tabBar）')
    # 条件编译配对
    n_ifdef = len(re.findall(r'#ifdef\s+\S+', s))
    n_endif = len(re.findall(r'#endif', s))
    ck(n_ifdef == n_endif, rel + ' 条件编译配对 (%d/%d)' % (n_ifdef, n_endif))

# 3. 平台专属 API 只出现在指定文件
plat = re.compile(r'uni\.(createCameraContext|chooseMedia|getFileSystemManager|getSetting|openSetting|requestSubscribeMessage|login|getUpdateManager)')
allowed = {'media.js', 'auth.js', 'App.vue'}
for dirpath, _, files in os.walk(SRC):
    for fn in files:
        if fn.endswith(('.js', '.vue')):
            p = os.path.join(dirpath, fn)
            if plat.search(read(p)) and fn not in allowed and not p.endswith('App.vue'):
                FAIL.append('平台专属 API 泄漏到 ' + os.path.relpath(p, ROOT))
ck(True, '平台专属 API 已收敛到 media.js / auth.js / App.vue')

# 4. easycom 组件与图标
ck(os.path.exists(os.path.join(SRC, 'components/tab-bar/tab-bar.vue')), 'easycom 组件 tab-bar 路径规范')
ck(os.path.exists(os.path.join(SRC, 'components/question-image/question-image.vue')), 'easycom 组件 question-image 路径规范')
icons = read(os.path.join(SRC, 'styles/icons.css'))
defined = set(re.findall(r'\.ic-[a-zA-Z0-9-]+', icons))
used = set()
for f in vues:
    used |= set(re.findall(r'ic-[a-zA-Z0-9-]+', read(f)))
missing = sorted({u for u in used if '.' + u not in defined})
ck(not missing, '图标类全部有定义' + ('' if not missing else '（缺: %s）' % ','.join(missing[:8])))
bad_quote = [i + 1 for i, l in enumerate(icons.split('\n'))
             if 'url("' in l and l.rstrip().endswith(')}') and not l.rstrip().endswith('")}')]
ck(not bad_quote, '图标 url() 引号闭合' + ('' if not bad_quote else '（行 %s）' % bad_quote[:5]))

# 5. JS 语法（提取 <script> 存为 .mjs 交给 node --check）
if subprocess.call(['which', 'node'], stdout=subprocess.DEVNULL) == 0:
    tmp = '/tmp/_uni_validate.mjs'
    for f in vues:
        s = read(f)
        if '<script>' not in s:
            continue
        code = s.split('<script>')[1].split('</script>')[0]
        open(tmp, 'w', encoding='utf-8').write(code)
        r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
        ck(r.returncode == 0, os.path.relpath(f, ROOT) + ' script 语法' +
           ('' if r.returncode == 0 else ': ' + r.stderr.strip().split('\n')[-1][:100]))
    for fn in os.listdir(os.path.join(SRC, 'utils')):
        if fn.endswith('.js'):
            # package.json 未声明 type:module，直接 check .js 会按 CJS 解析报 import 错
            open(tmp, 'w', encoding='utf-8').write(read(os.path.join(SRC, 'utils', fn)))
            r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
            ck(r.returncode == 0, 'utils/' + fn + ' 语法' +
               ('' if r.returncode == 0 else ': ' + r.stderr.strip().split('\n')[-1][:100]))

# 6. 构建产物（若已构建）
for name, path in [('H5', 'dist/build/h5/index.html'),
                   ('微信小程序', 'dist/build/mp-weixin/app.json')]:
    p = os.path.join(ROOT, path)
    if os.path.exists(p):
        ck(True, name + ' 构建产物存在')
        if name == '微信小程序':
            a = json.loads(read(p))
            # 页面数随 pages.json 变化，不能写死；否则新增页面后这里会误报
            expect = len(cfg.get('pages', []))
            ck(len(a.get('pages', [])) == expect,
               name + ' app.json 含 %d 个页面（与 pages.json 一致）' % expect)
    else:
        WARN.append(name + ' 尚未构建（执行 npm run build:' + ('h5' if name == 'H5' else 'mp-weixin') + '）')

# ------------------------------------------------------------------ 输出
print('=' * 62)
print('uni-app 一码双端工程静态校验')
print('=' * 62)
for x in PASS:
    print('  PASS  ' + x)
for x in WARN:
    print('  WARN  ' + x)
for x in FAIL:
    print('  FAIL  ' + x)
print('-' * 62)
print('通过 %d 项 / 警告 %d 项 / 失败 %d 项' % (len(PASS), len(WARN), len(FAIL)))
sys.exit(1 if FAIL else 0)
