#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
migrate.py —— 原生微信小程序工程 → uni-app (Vue3) SFC 可复现迁移

输入：/workspace/miniprogram/pages/<p>/<p>.{wxml,wxss,js}
输出：/workspace/uniapp/src/pages/<p>/index.vue

设计要点
  1. WXML → Vue template：wx:for/if/else、bind*/catch*、data-*、
     混合插值的 class / style、<block> → <template> 全量转换
  2. JS → Options API：require 转 ESM、Page() 转 createPage()、
     wx.* 转 uni.*、this.data.x 转 this.x、dataset 转 ds() 兼容函数
  3. WXSS 原样保留（rpx 在 uni-app 两端通用）
  4. 4 个主页面自动挂载 easycom 组件 <tab-bar>

页面业务逻辑零改写：this.setData() / 平级 methods / data 对象
由 src/utils/page.js 的 createPage() 在运行时适配。
"""
import os
import re
import sys

SRC = '/workspace/miniprogram/pages'
DST = '/workspace/uniapp/src/pages'
TAB_PAGES = {'index': 0, 'mistakes': 1, 'practice': 2, 'mine': 3}
# camera 页因两端 UI 差异最大（MP 实时取景 vs H5 系统相机），单独手工维护，
# 见 src/pages/camera/index.vue；其余 8 页由本脚本全量生成。
PAGES = ['index', 'mistakes', 'practice', 'mine',
         'recognize', 'detail', 'quiz', 'report']
MANUAL_PAGES = ['camera']

INTERP = re.compile(r'\{\{(.*?)\}\}', re.S)
WARN = []

EVENT_MAP = {
    'tap': 'click', 'longtap': 'longpress', 'longpress': 'longpress',
    'input': 'input', 'confirm': 'confirm', 'change': 'change',
    'blur': 'blur', 'focus': 'focus', 'submit': 'submit',
    'touchstart': 'touchstart', 'touchmove': 'touchmove', 'touchend': 'touchend',
    'scroll': 'scroll', 'scrolltolower': 'scrolltolower', 'scrolltoupper': 'scrolltoupper',
    'load': 'load', 'error': 'error',
}


# ----------------------------------------------------------------- 值转换
def split_interp(v):
    """'a{{x}}b' -> [('lit','a'), ('expr','x'), ('lit','b')]"""
    parts, pos = [], 0
    for m in INTERP.finditer(v):
        if m.start() > pos:
            parts.append(('lit', v[pos:m.start()]))
        parts.append(('expr', m.group(1).strip()))
        pos = m.end()
    if pos < len(v):
        parts.append(('lit', v[pos:]))
    return parts


def js_str(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n') + "'"


def bind_value(v, kind='attr'):
    """返回 (表达式, 是否绑定)。纯静态返回 (None, False)"""
    parts = split_interp(v)
    if not parts or all(t == 'lit' for t, _ in parts):
        return None, False      # 纯静态属性保持原样，不生成冗余绑定
    if len(parts) == 1 and parts[0][0] == 'expr':
        return parts[0][1], True
    if kind == 'class':
        arr = []
        for t, s in parts:
            if t == 'lit':
                arr.extend(js_str(c) for c in s.split() if c)
            else:
                arr.append('(' + s + ')')
        return '[' + ', '.join(arr) + ']', True
    seg = []
    for t, s in parts:
        if t == 'lit':
            if s:
                seg.append(js_str(s))
        else:
            seg.append('(' + s + ')')
    return ' + '.join(seg), True


# ----------------------------------------------------------------- 标签解析
def parse_tag(s, i):
    """从 s[i]=='<' 解析一个开始标签，返回 (name, attrs_str, end_index_of_'>')"""
    j = i + 1
    while j < len(s) and s[j] not in ' \t\n\r/>':
        j += 1
    name = s[i + 1:j]
    attrs, quote = '', None
    while j < len(s):
        ch = s[j]
        if quote:
            attrs += ch
            if ch == quote:
                quote = None
        else:
            if ch in '"\'':
                quote = ch
                attrs += ch
            elif ch == '>':
                break
            else:
                attrs += ch
        j += 1
    return name, attrs, j


def parse_attrs(s):
    res, i = [], 0
    while i < len(s):
        while i < len(s) and s[i].isspace():
            i += 1
        if i >= len(s):
            break
        if s[i] == '/':
            i += 1
            continue
        st = i
        while i < len(s) and not s[i].isspace() and s[i] != '=':
            i += 1
        name = s[st:i]
        while i < len(s) and s[i].isspace():
            i += 1
        val = None
        if i < len(s) and s[i] == '=':
            i += 1
            while i < len(s) and s[i].isspace():
                i += 1
            if i < len(s) and s[i] in '"\'':
                q = s[i]
                i += 1
                st = i
                while i < len(s) and s[i] != q:
                    i += 1
                val = s[st:i]
                i += 1
            else:
                st = i
                while i < len(s) and not s[i].isspace():
                    i += 1
                val = s[st:i]
        if name:
            res.append((name, val))
    return res


def esc(v):
    return str(v).replace('"', '&quot;')


def emit(name, val):
    return name if val is None else '%s="%s"' % (name, esc(val))


def convert_tag(name, attrs_str):
    """返回 (新标签名, 属性字符串)"""
    attrs = parse_attrs(attrs_str)
    out = []
    wxfor = wxkey = wxfor_item = wxfor_index = None
    wxif = wxelif = wxelse = False
    others = []

    for k, v in attrs:
        v = v if v is not None else ''
        if k == 'wx:for':
            wxfor = v
        elif k == 'wx:key':
            wxkey = v
        elif k == 'wx:for-item':
            wxfor_item = v
        elif k == 'wx:for-index':
            wxfor_index = v
        elif k == 'wx:if':
            wxif = v
        elif k == 'wx:elif':
            wxelif = v
        elif k == 'wx:else':
            wxelse = True
        else:
            others.append((k, v))

    # 条件指令
    if wxfor is not None:
        expr, _ = bind_value(wxfor)
        iv = wxfor_item or 'item'
        xv = wxfor_index or 'index'
        out.append(emit('v-for', '(%s, %s) in %s' % (iv, xv, expr)))
        if wxkey:
            if wxkey == '*this':
                key = iv
            elif wxkey in ('index', xv):
                key = xv
            elif wxkey.startswith('{{'):
                key, _ = bind_value(wxkey)
            else:
                key = '%s.%s' % (iv, wxkey)
            out.append(emit(':key', key))
        else:
            out.append(emit(':key', xv))
        if wxif is not False or wxelse or wxelif is not False:
            WARN.append('%s: v-for 与 v-if/v-else 同元素，Vue3 下 v-if 无法访问循环变量' % name)

    if wxif is not False:
        expr, _ = bind_value(wxif)
        out.append(emit('v-if', expr))
    elif wxelif is not False:
        expr, _ = bind_value(wxelif)
        out.append(emit('v-else-if', expr))
    elif wxelse:
        out.append('v-else')

    # 其余属性
    for k, v in others:
        # 事件绑定
        m = re.match(r'^(bind|catch|capture-bind|capture-catch)([A-Za-z]+)$', k)
        if m:
            ev = EVENT_MAP.get(m.group(2), m.group(2))
            suffix = '.stop' if 'catch' in m.group(1) else ''
            out.append(emit('@' + ev + suffix, v))
            continue
        if k.startswith('data-') or k.startswith('aria-'):
            expr, bound = bind_value(v)
            out.append(emit(':' + k if bound else k, expr if bound else v))
            continue
        if k in ('class', 'style') or '{{' in v:
            kind = 'class' if k == 'class' else 'style' if k == 'style' else 'attr'
            expr, bound = bind_value(v, kind)
            if bound:
                out.append(emit(':' + k, expr))
            else:
                out.append(emit(k, v))
            continue
        out.append(emit(k, v))

    new_name = 'template' if name == 'block' else name
    return new_name, ' '.join(x for x in out if x)


def convert_wxml(src):
    out, i, n = [], 0, len(src)
    while i < n:
        if src[i] != '<':
            j = src.find('<', i)
            if j == -1:
                out.append(src[i:])
                break
            out.append(src[i:j])
            i = j
            continue
        if src.startswith('</', i):
            j = src.find('>', i)
            if j == -1:
                out.append(src[i:])
                break
            seg = src[i:j + 1]
            out.append(seg.replace('</block>', '</template>'))
            i = j + 1
            continue
        if src.startswith('<!--', i) or src.startswith('<!', i):
            j = src.find('>', i)
            if j == -1:
                out.append(src[i:])
                break
            out.append(src[i:j + 1])
            i = j + 1
            continue
        name, attrs, end = parse_tag(src, i)
        if end >= n:
            out.append(src[i:])
            break
        self_close = src[i:end].rstrip().endswith('/')
        new_name, new_attrs = convert_tag(name, attrs)
        txt = '<' + new_name
        if new_attrs:
            txt += ' ' + new_attrs
        txt += ' />' if self_close else '>'
        out.append(txt)
        i = end + 1
    return ''.join(out)


# ----------------------------------------------------------------- JS 转换
def map_require(p):
    if 'utils/' in p:
        return '@/utils/' + p.split('utils/')[1] + '.js'
    if 'config/' in p:
        return '@/config/' + p.split('config/')[1] + '.js'
    if 'components/' in p:
        return '@/components/' + p.split('components/')[1] + '.js'
    return p + '.js'


def convert_js(src):
    s = src
    s = re.sub(r"const\s+(\w+)\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)\s*;",
               lambda m: "import %s from '%s';" % (m.group(1), map_require(m.group(2))), s)
    s = re.sub(r"var\s+(\w+)\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)\s*;",
               lambda m: "import %s from '%s';" % (m.group(1), map_require(m.group(2))), s)
    s = re.sub(r'\bPage\s*\(', 'createPage(', s)
    s = s.replace('wx.', 'uni.')
    # 本工程用自定义 TabBar（不用原生 tabBar），switchTab 在两端都会失败 -> reLaunch
    s = s.replace('uni.switchTab', 'uni.reLaunch')
    s = re.sub(r'\bthis\.data\.', 'this.', s)
    s = re.sub(r'([A-Za-z_$][\w$]*)\.currentTarget\.dataset\.([A-Za-z_$][\w$]*)',
               lambda m: "ds(%s, '%s')" % (m.group(1), m.group(2)), s)
    s = re.sub(r'([A-Za-z_$][\w$]*)\.target\.dataset\.([A-Za-z_$][\w$]*)',
               lambda m: "ds(%s, '%s')" % (m.group(1), m.group(2)), s)
    header = ("// 由 scripts/migrate.py 从原生小程序页面迁移生成，请勿手改；改源文件后重跑脚本\n"
              "import { createPage, ds, goTab } from '@/utils/page.js';\n")
    s = header + s
    s = s.replace('createPage({', 'export default createPage({', 1)
    return s


# ----------------------------------------------------------------- utils 转换
def convert_utils():
    """把纯 JS 工具模块 CommonJS -> ESM（request/media/auth 为手写双端版，跳过）"""
    pairs = [('util.js', 'util.js'), ('mock.js', 'mock.js')]
    for src_name, out_name in pairs:
        p = '/workspace/miniprogram/utils/' + src_name
        s = open(p, encoding='utf-8').read()
        s = s.replace('wx.', 'uni.')
        s = re.sub(r'\bmodule\.exports\s*=', 'export default', s)
        s = re.sub(r"const\s+(\w+)\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\)\s*;",
                   lambda m: "import %s from '%s';" % (m.group(1), map_require(m.group(2))), s)
        head = '// 由 scripts/migrate.py 从原生小程序 utils 迁移生成\n'
        open('/workspace/uniapp/src/utils/' + out_name, 'w', encoding='utf-8').write(head + s)
        print('  utils/%-10s %5d 字符' % (out_name, len(s)))


# ----------------------------------------------------------------- 主流程
def build(page):
    base = os.path.join(SRC, page)
    wxml = open(os.path.join(base, page + '.wxml'), encoding='utf-8').read()
    js = open(os.path.join(base, page + '.js'), encoding='utf-8').read()
    wxss_path = os.path.join(base, page + '.wxss')
    wxss = open(wxss_path, encoding='utf-8').read() if os.path.exists(wxss_path) else ''

    # 底部避让要在转换前做（转换后 class 已变成 :class 绑定）
    if page in TAB_PAGES:
        wxml = wxml.replace('class="page-wrap"', 'class="page-wrap has-tabbar"')
    tpl = convert_wxml(wxml).strip()
    if page in TAB_PAGES:
        tpl += '\n  <tab-bar :current="%d" />' % TAB_PAGES[page]

    # 统一单根，规避小程序端多根节点差异；fixed 元素不受影响
    tpl = '\n'.join('  ' + ln for ln in tpl.split('\n'))
    tpl = '<view class="uni-root">\n' + tpl + '\n</view>'

    style = wxss.strip()
    if style:
        style = style.replace('/* #ifdef', '/* #ifdef')  # 保留条件编译注释

    vue = ("<template>\n" + tpl + "\n</template>\n\n"
           "<script>\n" + convert_js(js).strip() + "\n</script>\n\n"
           "<style>\n" + style + "\n</style>\n")

    outdir = os.path.join(DST, page)
    os.makedirs(outdir, exist_ok=True)
    # uni-app 约定：pages.json 里 "pages/x/x" 对应 src/pages/x/x.vue
    with open(os.path.join(outdir, page + '.vue'), 'w', encoding='utf-8') as f:
        f.write(vue)
    return len(wxml), len(js), len(wxss), len(vue)


def main():
    print('%-12s %8s %8s %8s %8s' % ('页面', 'wxml', 'js', 'wxss', 'vue'))
    total = 0
    for p in PAGES:
        a, b, c, d = build(p)
        total += d
        print('%-12s %8d %8d %8d %8d' % (p, a, b, c, d))
    print('-' * 50)
    print('工具层:')
    convert_utils()
    print('生成 %d 个 .vue，合计 %d 字符' % (len(PAGES), total))
    print('手工维护页: ' + ', '.join(MANUAL_PAGES) + '（双端 UI 差异，见对应 .vue 内条件编译）')
    if WARN:
        print('\n警告 (%d):' % len(WARN))
        for w in WARN[:20]:
            print('  -', w)
    else:
        print('无 v-for/v-if 同元素冲突')


if __name__ == '__main__':
    main()
