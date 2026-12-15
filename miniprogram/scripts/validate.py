"""小程序工程静态校验：JSON / JS 语法 / WXML 标签 / 页面与 TabBar 配置一致性。

运行： python3 scripts/validate.py
"""
import os
import re
import json
import subprocess
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors, warnings, checked = [], [], []


def p(*parts):
    return os.path.join(ROOT, *parts)


def check_json():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if 'node_modules' in dirpath or 'scripts' in dirpath:
            continue
        for fn in filenames:
            if fn.endswith('.json'):
                fp = os.path.join(dirpath, fn)
                try:
                    json.load(open(fp, encoding='utf-8'))
                    checked.append('JSON ' + os.path.relpath(fp, ROOT))
                except Exception as e:
                    errors.append(f'{os.path.relpath(fp, ROOT)} JSON 非法: {e}')


def check_pages():
    app = json.load(open(p('app.json'), encoding='utf-8'))
    pages = app.get('pages', [])
    for pg in pages:
        for ext in ('.js', '.json', '.wxml', '.wxss'):
            fp = p(pg + ext)
            if not os.path.exists(fp):
                errors.append(f'页面 {pg} 缺少 {ext}')
            else:
                checked.append('PAGE ' + pg + ext)
    tb = app.get('tabBar', {})
    if tb.get('custom') and not os.path.exists(p('custom-tab-bar', 'index.wxml')):
        errors.append('app.json 声明 custom tabBar，但缺少 custom-tab-bar/index.wxml')
    for item in tb.get('list', []):
        if item['pagePath'] not in pages:
            errors.append(f'tabBar.list 中的 {item["pagePath"]} 不在 pages 中')
    # 自定义 TabBar 组件四件套
    for ext in ('.js', '.json', '.wxml', '.wxss'):
        if not os.path.exists(p('custom-tab-bar', 'index' + ext)):
            errors.append('custom-tab-bar/index' + ext + ' 缺失')
    checked.append('TABBAR custom-tab-bar')


def check_js():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if 'node_modules' in dirpath:
            continue
        for fn in filenames:
            if not fn.endswith('.js'):
                continue
            fp = os.path.join(dirpath, fn)
            r = subprocess.run(['node', '--check', fp], capture_output=True, text=True)
            if r.returncode != 0:
                errors.append(f'{os.path.relpath(fp, ROOT)} JS 语法错误: {r.stderr.strip()[:200]}')
            else:
                checked.append('JS ' + os.path.relpath(fp, ROOT))


VOID = {'input', 'image', 'icon', 'camera', 'import', 'include', 'wxs', 'br', 'hr'}


class WXMLParser(HTMLParser):
    def __init__(self, fp):
        super().__init__()
        self.fp = fp
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            errors.append(f'{self.fp} 标签错配: </{tag}>，栈顶 {self.stack[-3:]}')

    def finish(self):
        if self.stack:
            errors.append(f'{self.fp} 标签未闭合: {self.stack[:8]}')


def check_wxml():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if 'node_modules' in dirpath:
            continue
        for fn in filenames:
            if not fn.endswith('.wxml'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, ROOT)
            parser = WXMLParser(rel)
            try:
                parser.feed(open(fp, encoding='utf-8').read())
                parser.finish()
                checked.append('WXML ' + rel)
            except Exception as e:
                errors.append(f'{rel} WXML 解析异常: {e}')
            # WXML 表达式里不允许方法调用（常见误用）
            txt = open(fp, encoding='utf-8').read()
            for m in re.findall(r'\{\{([^}]*)\}\}', txt):
                if re.search(r'\.(slice|substring|toFixed|map|filter|join|split)\s*\(', m):
                    warnings.append(f'{rel} 表达式含方法调用，WXML 不支持: {m.strip()[:60]}')


def check_styles():
    app_css = open(p('app.wxss'), encoding='utf-8').read()
    for imp in re.findall(r'@import\s+["\']([^"\']+)["\']', app_css):
        if not os.path.exists(p(imp)):
            errors.append('app.wxss @import 文件不存在: ' + imp)
        else:
            checked.append('WXSS @import ' + imp)
    icons = open(p('styles', 'icons.wxss'), encoding='utf-8').read()
    used = set()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if 'node_modules' in dirpath:
            continue
        for fn in filenames:
            if fn.endswith('.wxml') or fn.endswith('.js'):
                used.update(re.findall(r'\bic-[a-z]+(?:-on|-white)?\b',
                                       open(os.path.join(dirpath, fn), encoding='utf-8').read()))
    defined = set(re.findall(r'\.(ic-[a-z]+(?:-on|-white)?)', icons))
    missing = sorted(x for x in used if x not in defined and x not in ('ic', 'ic-sm', 'ic-lg'))
    if missing:
        errors.append('使用了未生成的图标类: ' + ', '.join(missing))
    else:
        checked.append(f'ICONS 全部 {len(used)} 个图标类已定义')


def main():
    check_json()
    check_pages()
    check_js()
    check_wxml()
    check_styles()
    print(f'校验完成：通过 {len(checked)} 项，警告 {len(warnings)} 条，错误 {len(errors)} 条')
    for w in warnings:
        print('  [警告]', w)
    for e in errors:
        print('  [错误]', e)
    if errors:
        sys.exit(1)
    print('✓ 小程序工程静态校验通过，可导入微信开发者工具')


if __name__ == '__main__':
    main()
